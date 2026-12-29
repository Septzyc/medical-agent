# -*- coding: utf-8 -*-
"""上传图片提问：先读图，再走原来的 RAG 回答。

流程：base64 图片 → 视觉模型抄出图上的内容 → 拿这段内容 + 用户问题去检索
      → 用原来的系统提示词生成回答（引用编号、拒答规则都不变）。
"""
import time
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import config
from ..llm import client as llm
from ..llm import prompt as prompt_mod
from ..rag import retriever
from ..tools import vision_tool
from . import chat as chat_api

router = APIRouter()

MAX_B64_CHARS = 12 * 1024 * 1024   # 约 9MB 原始图片，够手机拍一张


class VisionRequest(BaseModel):
    image: str = Field(description="data URL 或 base64")
    question: str = Field(default="", description="用户随图提出的问题，可空")
    history: list = Field(default_factory=list)
    audience: str = Field(default="")
    profile: Optional[dict] = Field(default=None)


class VisionResponse(BaseModel):
    answer: str
    extracted: str
    kind: str
    sources: list = Field(default_factory=list)
    mode: str = "vision"
    latency_ms: int = 0


DISCLAIMER = "以上识别结果以实物说明书或医生面诊为准；图片拍摄不完整或模糊时，请重新拍一张清晰的。"


@router.post("/vision", response_model=VisionResponse)
def vision(req: VisionRequest):
    if not config.VISION_ENABLED:
        raise HTTPException(status_code=503, detail="读图功能未启用")
    image = (req.image or "").strip()
    if not image:
        raise HTTPException(status_code=400, detail="没有收到图片")
    if len(image) > MAX_B64_CHARS:
        raise HTTPException(status_code=413, detail="图片太大，请压缩后再上传（建议 1200px 以内）")

    t0 = time.time()
    question = (req.question or "").strip()

    # 1) 读图
    try:
        extracted = vision_tool.read_image(image, question)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"图片识别失败：{exc}") from exc
    if not extracted:
        raise HTTPException(status_code=502, detail="没有识别出内容，请换一张清晰的照片")

    kind = vision_tool.guess_kind(extracted)
    ask = question or "这张图里的药物或检查结果，需要注意什么？"

    # 2) 检索：优先用"读图结果里的药名/项目名"去查（比空泛的问题准得多），
    #    没命中再退回用户原问题
    hits = []
    try:
        probe = vision_tool.search_text(extracted, ask)
        hits = retriever.retrieve(probe) if probe else []
        if not hits:
            hits = retriever.retrieve(ask)
    except Exception:  # noqa: BLE001  检索挂了也要把识别结果给用户
        hits = []

    # 3) 组织材料：图片识别内容作为第 0 号材料，知识库段落跟在其后
    img_block = (
        "[图片] 用户上传的图片，经视觉模型识别如下（属于原始材料，可直接引用为 [图片]）：\n"
        + extracted
    )
    if hits:
        context = img_block + "\n\n" + prompt_mod.format_context(hits)
    else:
        context = img_block

    messages = prompt_mod.build_messages(
        ask, context, req.history, audience=req.audience, profile=req.profile)

    try:
        answer = llm.chat(messages)
    except llm.LLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    text = (answer or "").strip()
    if DISCLAIMER not in text:
        text += "\n\n" + DISCLAIMER

    return VisionResponse(
        answer=text,
        extracted=extracted,
        kind=kind,
        sources=[s.model_dump() for s in chat_api._to_sources(hits)],
        latency_ms=int((time.time() - t0) * 1000),
    )
