"""邮件工具入口：意图门控 → 模型整理草稿 → 用户确认 → SMTP 发送。

刻意做成两段式：模型能起草，但不能自己把邮件发出去。
这样侧信道风险可控，答辩时也是“人在回路”的现成例子。
"""
import json
import re

from fastapi import APIRouter, HTTPException

from .. import config
from ..llm import client as llm
from ..tools import email_tool, greeting

router = APIRouter()

# 门控：只有明显在说发邮件才进工具分支，避免每次问答都多花一次模型调用
_GATE = re.compile(r"邮件|发信|发个信|邮箱|mail|e-?mail|抄送", re.IGNORECASE)

MAIL_SYSTEM = """你负责把用户的口头委托整理成一封正式邮件，并调用工具发送。

可用联系人：{contacts}

两个工具的分工：
- 用户要发**节日祝福、贺卡、问候**（冬至、春节、元旦等）时，用 send_greeting_email，只需要给 2 到 4 句短祝福、一句应景古诗和收件人称呼，排版由系统完成；
- 其余情况（汇报、请教、提交材料）用 send_email，正文自己写完整。

规则：
1. 收件人优先用联系人表里的邮箱；用户只说称呼时按表换算，绝不编造邮箱；
2. 贺卡的祝福句要文雅、具体，避免“工作顺利、身体健康”这类口号式套话；
3. send_email 的正文必须完整：开头有称呼，结尾有落款（落款写 {signature}）；
4. 用户提到附件、文档时，把文件名填进 attach（只写文件名，不写路径）；
5. 收件人无法确定时不要调用工具，直接问用户要邮箱；
6. 只处理这一封邮件，不要附加解释。"""


def _gate(question):
    return bool(_GATE.search(question or ""))


def prepare(question, history):
    """返回 ("action", draft) 或 ("text", 回复)；None 表示不归邮件分支管。"""
    if not config.EMAIL_ENABLED or not _gate(question):
        return None

    system = MAIL_SYSTEM.format(
        contacts=email_tool.contacts_text(),
        signature=config.MAIL_SIGNATURE or "（未配置署名）",
    )
    messages = [{"role": "system", "content": system}]
    for m in (history or [])[-4:]:
        role = m.get("role")
        content = (m.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content[:600]})
    messages.append({"role": "user", "content": question})

    try:
        message = llm.chat_tool(messages, [email_tool.SEND_EMAIL_SPEC, email_tool.GREETING_SPEC])
    except llm.LLMError as exc:
        return ("text", f"邮件工具调用失败：{exc}")

    calls = message.get("tool_calls") or []
    if not calls:
        text = (message.get("content") or "").strip()
        return ("text", text or "请告诉我要发给谁、正文写什么。")

    function = calls[0].get("function") or {}
    name = function.get("name") or "send_email"
    raw_args = function.get("arguments") or "{}"
    try:
        args = json.loads(raw_args)
    except json.JSONDecodeError:
        return ("text", "模型返回的邮件参数无法解析，请再说一次收件人和内容。")

    if name == "send_greeting_email":
        occasion = (args.get("occasion") or "冬至").strip()
        lines = args.get("lines") or []
        who = (args.get("name") or "").strip()
        html = greeting.render(
            occasion=occasion,
            lines=lines,
            quote=args.get("quote", ""),
            signature=config.MAIL_SIGNATURE,
            to_name=who,
        )
        plain = greeting.plain_text(
            occasion=occasion, lines=lines, signature=config.MAIL_SIGNATURE, to_name=who
        )
        draft, error = email_tool.create_draft(
            args.get("to", ""),
            f"{occasion}安康 · 来自医学知识库问答智能体",
            plain,
            html=html,
            kind="greeting",
            to_name=who,
        )
    else:
        draft, error = email_tool.create_draft(
            args.get("to", ""), args.get("subject", ""), args.get("body", ""),
            args.get("attach", ""),
        )

    if error:
        return ("text", error)
    return ("action", draft)


@router.post("/mail/confirm")
def confirm(payload: dict):
    """用户在界面上点“确认发送”后才真正投递。"""
    draft_id = (payload or {}).get("id", "")
    draft = email_tool.pop_draft(draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="草稿不存在或已过期，请重新生成")

    try:
        info = email_tool.send(
            draft["to"], draft["subject"], draft["body"],
            draft.get("attach_path", ""), draft.get("html", ""),
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"发送失败：{exc}") from exc
    return {"ok": True, "to": draft["to"], "subject": draft["subject"],
            "attach": draft.get("attach", ""), "message": info}