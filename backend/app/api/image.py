"""图片工具入口：意图门控 → 调图片接口 → 拼成可直接展示的 markdown。

和邮件工具一样只做门控不抢主链路：没命中"画图"意图时直接返回 None，
不影响原来的检索问答。
"""
from .. import config
from ..tools import image_tool


def prepare(question):
    """返回 None（不归本工具管）或 {ok, text, url?, model?}。"""
    if not config.IMAGE_ENABLED or not image_tool.gate(question):
        return None

    try:
        info = image_tool.generate(question)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "text": f"图片生成失败：{exc}"}

    text = (
        "已按你的描述生成图片：\n\n"
        f"![{info.get('label', '生成的图片')}]({info['url']})\n\n"
        f"模型：{info['model']} · 用时 {info['elapsed']} 秒\n\n"
        "AI 生成的示意图只用于帮助理解概念，不构成诊断或治疗依据。"
    )
    return {"ok": True, "text": text, "url": info["url"], "model": info["model"]}
