"""多轮追问改写（query rewriting / condensation）。

多轮场景下，用户常说「那儿童呢」「这个有什么副作用」，直接拿去检索几乎召回不到东西。
先用模型结合历史补全成独立问题，再检索。
"""
from .. import config
from . import client

_PROMPT = """你是检索查询改写器。根据对话历史，把用户最新的一句话改写成**一个不依赖上下文、可以独立检索的完整问题**。

要求：
1. 只输出改写后的问题，不要解释、不要加引号、不要加序号；
2. 输出必须保持疑问形式，用于检索；禁止给出答案、禁止下结论、禁止补充历史里没出现过的事实；
   正确示例：「阿莫西林的儿童用药剂量是多少」
   错误示例：「儿童可以服用阿莫西林，但需按体重确定剂量」（这是在回答问题，不是检索问句）
3. 补全代词和省略成分，例如「那儿童呢」→「阿莫西林的儿童用药剂量是多少」；
4. 如果原问题本身已经完整，原样输出；
5. 不要改变用户意图，不要自行添加用户没提过的条件。"""


def rewrite(question: str, history=None) -> str:
    """history: [{'role': 'user'/'assistant', 'content': str}]，只取最近 N 轮。"""
    question = (question or "").strip()
    if not question or not history:
        return question

    msgs = [{"role": "system", "content": _PROMPT}]
    for m in history[-config.HISTORY_TURNS * 2:]:
        role = m.get("role")
        content = (m.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            msgs.append({"role": role, "content": content[:800]})
    msgs.append({"role": "user", "content": question})

    try:
        out = client.chat(msgs, temperature=0.0, max_tokens=200)
    except Exception:
        # 改写失败不应阻断主流程，退回原问题
        return question

    first = (out or "").strip().splitlines()[0].strip() if out else ""
    return first or question