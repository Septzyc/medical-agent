"""问答接口：/chat（一次性返回）与 /chat/stream（SSE 流式）。"""
import json
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from .. import config
from ..llm import client as llm
from ..llm import prompt as prompt_mod
from ..llm import rewrite as rewrite_mod
from ..rag import retriever
from ..schemas import ChatRequest, ChatResponse, Source
from . import image as image_api
from . import mail as mail_api

router = APIRouter()

VALID_MODES = ("rag", "hybrid", "direct")


def _mode():
    """读回答模式：rag 只答知识库 / hybrid 无资料时降级通用回答 / direct 纯直连模型。"""
    mode = (config.ANSWER_MODE or "hybrid").lower()
    if mode not in VALID_MODES:
        mode = "hybrid"
    if mode == "hybrid" and not config.ALLOW_GENERAL:
        mode = "rag"
    return mode


def _history(req):
    return [{"role": m.role, "content": m.content} for m in req.messages]


def _mail(question, history):
    """邮件意图先拦截：命中返回 ("action", 草稿) 或 ("text", 回复)。"""
    if not config.EMAIL_ENABLED:
        return None
    return mail_api.prepare(question, history)


def _prepare(req: ChatRequest, retrieve: bool = True):
    """改写问题 → 检索材料。direct 模式跳过这两步，省一次模型调用。"""
    t0 = time.time()
    question = (req.question or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="question 不能为空")

    history = [{"role": m.role, "content": m.content} for m in req.messages]
    if not retrieve:
        return t0, question, history, question, []
    rewritten = rewrite_mod.rewrite(question, history)
    try:
        hits = retriever.retrieve(rewritten, top_n=req.top_n)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"检索失败：{exc}") from exc
    return t0, question, history, rewritten, hits


def _to_sources(hits):
    return [
        Source(
            id=i,
            title=(h["metadata"] or {}).get("title", ""),
            section=(h["metadata"] or {}).get("section", ""),
            page=(h["metadata"] or {}).get("page") or None,
            publish_date=(h["metadata"] or {}).get("publish_date", ""),
            snippet=h["document"][:220],
            score=round(float(h["score"]), 3),
        )
        for i, h in enumerate(hits, 1)
    ]


NO_HIT_ANSWER = "知识库中未收录相关内容，建议咨询专业医生，不要依据本回答自行用药或处置。"


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    question = (req.question or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="question 不能为空")
    history = _history(req)
    t_start = time.time()

    img = image_api.prepare(question)
    if img:
        return ChatResponse(answer=img["text"], rewritten_query=question, sources=[],
                            mode="image", latency_ms=int((time.time() - t_start) * 1000))

    mail = _mail(question, history)
    if mail:
        kind, payload = mail
        answer = "邮件草稿已生成，请在对话里确认后发送。" if kind == "action" else payload
        return ChatResponse(answer=answer, rewritten_query=question, sources=[],
                            mode="mail", latency_ms=int((time.time() - t_start) * 1000))

    mode = _mode()
    t0, question, history, rewritten, hits = _prepare(req, retrieve=(mode != "direct"))

    if hits:
        messages = prompt_mod.build_messages(
            question, prompt_mod.format_context(hits), history,
            audience=req.audience, profile=req.profile)
        answer_mode = "kb"
    elif mode == "rag":
        return ChatResponse(answer=NO_HIT_ANSWER, rewritten_query=rewritten, sources=[],
                            mode="none", latency_ms=int((time.time() - t0) * 1000))
    else:
        messages = prompt_mod.build_general_messages(
            question, history, audience=req.audience, profile=req.profile)
        answer_mode = "general"

    try:
        answer = llm.chat(messages)
    except llm.LLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return ChatResponse(
        answer=answer,
        rewritten_query=rewritten,
        sources=_to_sources(hits),
        mode=answer_mode,
        latency_ms=int((time.time() - t0) * 1000),
    )


def _sse(obj):
    # ensure_ascii=True：中文转成 \uXXXX 转义，避免流式响应在不同编码环境下被重复编码
    return f"data: {json.dumps(obj, ensure_ascii=True)}\n\n"


@router.post("/chat/stream")
def chat_stream(req: ChatRequest):
    def gen():
        t_start = time.time()
        question = (req.question or "").strip()
        if not question:
            yield _sse({"type": "error", "text": "question 不能为空"})
            yield _sse({"type": "done", "latency_ms": 0})
            return
        history = _history(req)

        img = image_api.prepare(question)
        if img:
            yield _sse({"type": "meta", "rewritten_query": question, "mode": "image", "sources": []})
            yield _sse({"type": "delta", "text": img["text"]})
            yield _sse({"type": "done", "latency_ms": int((time.time() - t_start) * 1000)})
            return

        mail = _mail(question, history)
        if mail:
            kind, payload = mail
            yield _sse({"type": "meta", "rewritten_query": question, "mode": "mail", "sources": []})
            if kind == "action":
                yield _sse({"type": "action", **payload})
            else:
                yield _sse({"type": "delta", "text": payload})
            yield _sse({"type": "done", "latency_ms": int((time.time() - t_start) * 1000)})
            return

        mode = _mode()
        try:
            t0, question, history, rewritten, hits = _prepare(req, retrieve=(mode != "direct"))
        except HTTPException as exc:
            yield _sse({"type": "error", "text": str(exc.detail)})
            yield _sse({"type": "done", "latency_ms": 0})
            return

        answer_mode = "kb" if hits else ("none" if mode == "rag" else "general")
        yield _sse({
            "type": "meta",
            "rewritten_query": rewritten,
            "mode": answer_mode,
            "sources": [s.model_dump() for s in _to_sources(hits)],
        })

        if mode == "rag" and not hits:
            yield _sse({"type": "delta", "text": NO_HIT_ANSWER})
        else:
            if hits:
                messages = prompt_mod.build_messages(
                    question, prompt_mod.format_context(hits), history,
                    audience=req.audience, profile=req.profile)
            else:
                messages = prompt_mod.build_general_messages(
                    question, history, audience=req.audience, profile=req.profile)
            try:
                for piece in llm.chat(messages, stream=True):
                    yield _sse({"type": "delta", "text": piece})
            except Exception as exc:
                yield _sse({"type": "error", "text": str(exc)})

        yield _sse({"type": "done", "latency_ms": int((time.time() - t_start) * 1000)})

    return StreamingResponse(
        gen(),
        media_type="text/event-stream; charset=utf-8",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )