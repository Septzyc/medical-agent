"""邮件工具：SMTP 发送 + 待确认草稿暂存。

设计要点：
- 模型只负责“整理成一封邮件”，不直接发送；发送必须由用户在界面上点确认。
- 草稿存在进程内存里，10 分钟过期，避免误点旧卡片重复发信。
- MAIL_DRY_RUN=true 时不连 SMTP，用于演示和联调。
"""
import mimetypes
import re
import smtplib
import time
import uuid
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from .. import config

_ADDR = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PENDING = {}
TTL_SECONDS = 600

SEND_EMAIL_SPEC = {
    "type": "function",
    "function": {
        "name": "send_email",
        "description": "把整理好的邮件发给指定收件人。只有用户明确要求发邮件时才调用。",
        "parameters": {
            "type": "object",
            "properties": {
                "to": {"type": "string", "description": "收件人邮箱。用户用称呼时，按联系人表换成对应邮箱"},
                "subject": {"type": "string", "description": "邮件标题，简洁明确"},
                "body": {"type": "string", "description": "完整正文，含称呼与落款，中文"},
                "attach": {
                    "type": "string",
                    "description": "附件文件名（不要带路径）。用户提到附件、文档、总结时填写，没有就留空",
                },
            },
            "required": ["to", "subject", "body"],
        },
    },
}


GREETING_SPEC = {
    "type": "function",
    "function": {
        "name": "send_greeting_email",
        "description": "发送节日祝福贺卡邮件（带排版的卡片样式）。用户要发祝福、贺卡、冬至/春节问候时用这个。",
        "parameters": {
            "type": "object",
            "properties": {
                "to": {"type": "string", "description": "收件人邮箱，按联系人表换算"},
                "occasion": {"type": "string", "description": "节日名，如 冬至、春节、元旦"},
                "lines": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "2 到 4 句短祝福，每句 8 到 14 字，文雅，不要口号式",
                },
                "quote": {"type": "string", "description": "一句应景的古诗，可为空"},
                "name": {"type": "string", "description": "收件人称呼，如 朱老师"},
            },
            "required": ["to", "occasion", "lines"],
        },
    },
}


def contacts_text():
    if not config.MAIL_CONTACTS:
        return "（未配置联系人表）"
    return "、".join(f"{name} <{addr}>" for name, addr in config.MAIL_CONTACTS.items())


def resolve(address):
    """把称呼或 “姓名 <邮箱>” 解析成真实邮箱；解析不出返回空串。"""
    raw = (address or "").strip()
    if not raw:
        return ""
    if raw in config.MAIL_CONTACTS:
        return config.MAIL_CONTACTS[raw]
    hit = re.search(r"<([^>]+)>", raw)
    candidate = hit.group(1).strip() if hit else raw
    if _ADDR.match(candidate):
        return candidate
    for name, addr in config.MAIL_CONTACTS.items():
        if name and name in raw:
            return addr
    return ""


def resolve_attachment(name):
    """把文件名解析成项目目录内的真实路径；越界、不存在、过大都拒绝。"""
    raw = (name or "").strip()
    if not raw:
        return None
    base = Path(config.MAIL_ATTACH_DIR).resolve()
    candidate = Path(raw)
    path = (candidate if candidate.is_absolute() else base / candidate).resolve()
    if path != base and base not in path.parents:
        raise ValueError("附件必须放在项目目录内")
    if not path.exists():
        raise ValueError(f"没找到附件：{raw}")
    if path.stat().st_size > config.MAIL_MAX_ATTACH_MB * 1024 * 1024:
        raise ValueError(f"附件超过 {config.MAIL_MAX_ATTACH_MB} MB")
    return path


def create_draft(to, subject, body, attach="", html="", kind="plain", to_name=""):
    """校验并暂存草稿，返回 (draft, error)。"""
    addr = resolve(to)
    if not addr:
        return None, "没能确定收件人邮箱，请直接告诉我完整地址。"
    text = (body or "").strip()
    if not text:
        return None, "邮件正文是空的，请说说要写什么。"
    try:
        attach_path = resolve_attachment(attach)
    except ValueError as exc:
        return None, str(exc)
    draft = {
        "id": uuid.uuid4().hex[:12],
        "to": addr,
        "to_name": to_name or next((n for n, a in config.MAIL_CONTACTS.items() if a == addr), ""),
        "subject": (subject or "").strip() or "来自医学知识库问答智能体的邮件",
        "body": text,
        "html": html or "",
        "kind": kind,
        "attach": attach_path.name if attach_path else "",
        "attach_path": str(attach_path) if attach_path else "",
        "created": time.time(),
    }
    _PENDING[draft["id"]] = draft
    return draft, ""


def pop_draft(draft_id):
    draft = _PENDING.pop((draft_id or "").strip(), None)
    if not draft:
        return None
    if time.time() - draft["created"] > TTL_SECONDS:
        return None
    return draft


def send(to, subject, body, attach_path="", html=""):
    if config.MAIL_DRY_RUN:
        tip = f"，含附件 {Path(attach_path).name}" if attach_path else ""
        return f"演练模式：已模拟发送至 {to}{tip}，未真正投递"

    msg = EmailMessage()
    msg["From"] = formataddr((config.MAIL_FROM_NAME, config.SMTP_USER))
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    if html:
        # 纯文本 + HTML 双版本：不支持 HTML 的客户端会退回纯文本，不会被判为垃圾邮件
        msg.add_alternative(html, subtype="html")

    if attach_path:
        path = Path(attach_path)
        ctype, _ = mimetypes.guess_type(path.name)
        maintype, subtype = (ctype.split("/", 1) if ctype else ("application", "octet-stream"))
        msg.add_attachment(path.read_bytes(), maintype=maintype, subtype=subtype, filename=path.name)

    if config.SMTP_PORT == 465:
        server = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=25)
    else:
        server = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=25)
    try:
        if config.SMTP_PORT != 465:
            server.starttls()
        server.login(config.SMTP_USER, config.SMTP_PASS)
        server.send_message(msg)
    finally:
        try:
            server.quit()
        except Exception:
            pass
    return f"已发送至 {to}"