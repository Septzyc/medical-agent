"""FastAPI 入口。

两种启动方式都支持：
1) 直接运行本文件（PyCharm 里点 Run）：python app/main.py
2) 模块方式：cd backend && uvicorn app.main:app --reload --port 8000
"""
import json
import os
import sys

# 允许"直接运行本文件"：把 backend 目录加进 sys.path，并补上包名
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = "app"

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .api import chat as chat_api
from .api import image as image_api
from .api import mail as mail_api
from .api import vision as vision_api
from .llm import client as llm
from .llm import prompt as prompt_mod
from .rag import store as store_mod
from .schemas import ChatRequest

app = FastAPI(title="医学知识库问答 Agent", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_api.router, prefix="/api")
app.include_router(mail_api.router, prefix="/api")
app.include_router(vision_api.router, prefix="/api")

# 生成的图片落盘在 data/images，通过 /images/xxx.png 直接访问
config.IMAGE_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/images", StaticFiles(directory=str(config.IMAGE_DIR)), name="images")


@app.get("/api/health")
def health():
    try:
        chunks = store_mod.get_store().count()
    except Exception:
        chunks = -1
    return {
        "status": "ok",
        "chunks": chunks,
        "store_backend": store_mod.backend_name(),
        "llm_model": config.LLM_MODEL,
        "llm_configured": bool(config.LLM_API_KEY),
        "embed_model": config.EMBED_MODEL,
        "embed_configured": bool(config.EMBED_API_KEY),
        "vision_enabled": config.VISION_ENABLED,
        "vl_model": config.VL_MODEL,
        "answer_mode": config.ANSWER_MODE,
        "mail_enabled": config.EMAIL_ENABLED,
        "mail_dry_run": config.MAIL_DRY_RUN,
        "mail_contacts": list(config.MAIL_CONTACTS.keys()),
    }


def _parse_history(raw: str):
    """把前端传来的历史对话（JSON 字符串）还原成 messages，格式不对就当没有。"""
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception:  # noqa: BLE001
        return []
    if not isinstance(data, list):
        return []
    msgs = []
    for item in data[-6:]:
        if not isinstance(item, dict):
            continue
        role = "assistant" if item.get("role") == "assistant" else "user"
        content = str(item.get("content") or "").strip()
        if content:
            msgs.append({"role": role, "content": content[:800]})
    return msgs


def _parse_profile(raw: str):
    """个人档案（JSON 字符串），只保留字符串字段，格式不对就当没有。"""
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(data, dict):
        return None
    kept = {k: str(v)[:80] for k, v in data.items() if isinstance(v, (str, int, float)) and str(v).strip()}
    return kept or None


def _stream_answer(question: str, messages=None, audience: str = "", profile=None):
    """把 RAG 问答结果按片吐出来（生成器），供 /chat 直接流式展示。"""
    yield "ai回复生成中。。。\n\n"

    img = image_api.prepare(question)
    if img:
        yield img["text"]
        yield "\n\nai回复结束"
        return

    req = ChatRequest(question=question, messages=messages or [])
    degraded = ""
    try:
        _, q, history, rewritten, hits = chat_api._prepare(req)
    except HTTPException as exc:
        # 检索链路挂掉时不要整条回答失败，降级成通用回答，并在开头说明
        q = (question or "").strip()
        history = [{"role": m.role, "content": m.content} for m in req.messages]
        hits = []
        degraded = f"（知识库检索暂时不可用，以下为通用回答：{exc.detail}）\n\n"

    if hits:
        messages_llm = prompt_mod.build_messages(
            q, prompt_mod.format_context(hits), history, audience=audience, profile=profile)
    else:
        messages_llm = prompt_mod.build_general_messages(
            q, history, audience=audience, profile=profile)

    if degraded:
        yield degraded

    try:
        for piece in llm.chat(messages_llm, stream=True):
            yield piece
    except Exception as exc:  # noqa: BLE001
        yield f"\n\n[生成中断] {exc}"

    if hits:
        yield "\n\n----\n参考来源：\n"
        for i, h in enumerate(hits[:4], 1):
            meta = h.get("metadata") or {}
            yield f"{i}. 《{meta.get('title', '')}》· {meta.get('section', '')}\n"
    yield "\n\nai回复结束"


@app.get("/chat")
def chat_plain(question: str = "高血压平时要注意什么", history: str = "",
               audience: str = "", profile: str = ""):
    """浏览器直接打开就能看到文字一段段冒出来：/chat?question=你的问题

    history 是可选参数（JSON 字符串），对话界面用它把最近几轮上下文带上来。
    audience 是服务对象（adult/child/infant/elder/pregnant），profile 是个人档案（JSON）。
    """
    return StreamingResponse(
        _stream_answer(question, _parse_history(history), audience, _parse_profile(profile)),
        media_type="text/plain; charset=utf-8",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


UI_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui.html")


@app.get("/", include_in_schema=False)
@app.get("/ui", include_in_schema=False)
def ui_page():
    """对话界面：浏览器打开 http://127.0.0.1:8000/ 就能多轮提问。"""
    return FileResponse(UI_FILE, media_type="text/html; charset=utf-8")



@app.post("/api/reindex")
def reindex():
    """往 data/raw 里加了文档后调这个接口重建索引，不用重启服务。"""
    from .rag import ingest

    try:
        total = ingest.ingest(rebuild=True, verbose=False)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"重建失败：{exc}") from exc
    return {"chunks": total, "store_backend": store_mod.backend_name()}
# 配置项目的启动（PyCharm 里直接运行本文件即可）
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app=app,              # FastAPI 对象
        host="0.0.0.0",       # 允许局域网访问；本机访问用 127.0.0.1
        port=8000,            # 项目端口
    )
