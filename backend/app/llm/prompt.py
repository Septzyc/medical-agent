"""提示词模板：系统约束 + 材料拼装。"""
import re


SYSTEM_PROMPT = """你是一名严谨的医学知识库问答助手。你只能依据【参考材料】回答问题。

硬性规则：
1. 回答必须以【参考材料】为依据，不得引入材料之外的知识；
2. 材料不足以回答时，直接说明「知识库中未收录相关内容」，并建议咨询专业医生，禁止猜测和补全；
3. 每条结论后面用 [编号] 标注依据的材料，编号与材料序号一致，可以多条并列如 [1][3]；
4. 涉及用药剂量、禁忌、不良反应、急症处置时，必须补一句「具体用药请遵医嘱」；
5. 你的回答不构成诊断，不得给出确诊结论，不得替代面诊；
6. 用简洁中文回答：先给结论，再给依据，不要整段复述材料原文。"""


# ---------- 服务对象与个人档案 ----------
# 不同人群的用药与风险差异很大，这里把"你面对的是谁"写进系统提示，
# 让模型在最前面就按对应人群的口径回答，而不是等用户自己补充一句"是小孩"。
AUDIENCE = {
    "adult": ("成人（18–64 岁）",
              "按成人常用范围作答；涉及剂量只给常规范围并说明个体差异，具体用药请遵医嘱。"),
    "child": ("儿童（3–12 岁）",
              "儿童不是缩小版成人：剂量必须按年龄/体重折算，禁止直接给成人剂量；"
              "优先讲家庭护理与就医指征，药物只说常见剂型类别，并强调「剂量请儿科医生或说明书按体重计算」。"),
    "infant": ("婴幼儿（0–3 岁）",
               "3 个月以下婴儿出现发热、拒奶、精神差等表现应立即就医；"
               "不得给出任何口服药的具体剂量，只给护理要点与就医指征。"),
    "elder": ("老年人（65 岁以上）",
              "老年人常多病共存、多药同服，肝肾功能下降：剂量宜低起始，提醒药物相互作用、"
              "低血压与跌倒风险，不建议自行加量或叠加同类药。"),
    "pregnant": ("孕期／哺乳期",
                 "孕期哺乳期用药需权衡利弊，不得给出自行用药建议；优先提示产科或专科评估，"
                 "并说明哪些症状需要尽快就医。"),
}

PROFILE_LABELS = (
    ("name", "称呼"),
    ("sex", "性别"),
    ("age", "年龄"),
    ("chronic", "慢性病/既往史"),
    ("meds", "长期用药"),
    ("allergy", "过敏史"),
    ("note", "其他说明"),
)


def audience_info(audience):
    """把前端传来的 audience 键转成 (名称, 约束)，未知键返回 None。"""
    if not audience:
        return None
    return AUDIENCE.get(str(audience).strip().lower())


def persona_block(audience=None, profile=None):
    """生成"本轮服务对象 + 用户档案"提示块；都没有则返回空串。"""
    lines = []
    info = audience_info(audience)
    if info:
        lines.append(f"【服务对象】{info[0]}。{info[1]}")

    if isinstance(profile, dict):
        parts = []
        for key, label in PROFILE_LABELS:
            value = str(profile.get(key) or "").strip()
            if value:
                parts.append(f"{label}：{value[:80]}")
        if parts:
            lines.append(
                "【用户档案】" + "；".join(parts) +
                "。这是用户长期信息，可直接使用：避免推荐与其过敏史冲突的药物，"
                "涉及剂量、禁忌时结合其年龄与长期用药，并提示遵医嘱。"
            )

    if not lines:
        return ""
    return ("\n\n本轮已知信息（属于用户背景，不是参考材料，可直接使用）：\n" + "\n".join(lines))


def format_context(hits):
    """把召回结果拼成带编号的材料块，编号与前端展示的引用角标一一对应。"""
    blocks = []
    for i, h in enumerate(hits, 1):
        m = h.get("metadata") or {}
        head = f"[{i}] 来源：{m.get('title') or '未知文档'}"
        if m.get("section"):
            head += f" | 章节：{m['section']}"
        if m.get("page") and int(m["page"]) > 0:
            head += f" | 第 {m['page']} 页"
        if m.get("publish_date"):
            head += f" | 发布：{m['publish_date']}"
        blocks.append(f"{head}\n{h.get('document', '')}")
    return "\n\n".join(blocks)


def build_messages(question, context, history=None, audience=None, profile=None):
    system = SYSTEM_PROMPT + persona_block(audience, profile)
    msgs = [{"role": "system", "content": system}]
    for m in (history or [])[-6:]:
        role = m.get("role")
        content = (m.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            msgs.append({"role": role, "content": content[:800]})
    msgs.append({
        "role": "user",
        "content": f"【参考材料】\n{context}\n\n【用户问题】\n{question}",
    })
    return msgs


CHITCHAT_SYSTEM_PROMPT = """你是一名医学健康问答助手的对话窗口。这一轮用户只是打招呼、致谢或确认你的身份，不需要检索资料。

规则：
1. 直接自然回应，一到两句话，不要出现「知识库未收录」「未检索到资料」这类说明；
2. 简单说明你能回答哪些医学问题（症状判断、用药常识、检查指标、饮食禁忌、就医指征），引导用户接着说；
3. 不编造医学细节，不给诊断结论，不替代面诊。"""
_GREETING_RE = re.compile(
    r"^(你好|您好|hi|hello|嗨|哈喽|在吗|在么|在不在|早上好|上午好|中午好|下午好|晚上好|"
    r"谢谢|多谢|感谢|辛苦了|好的|好吧|ok|嗯|嗯嗯|收到|你是谁|你叫什么|你叫什么名字|"
    r"你能做什么|你会什么|你能干什么|介绍一下你自己|你是干嘛的|在干嘛)[啊呀呢吧哈哦~～!！。.，,？?]*$"
)


def is_chitchat(text):
    """判断是不是打招呼/致谢这类不需要查资料的话。"""
    q = re.sub(r"\s+", "", (text or "").strip().lower())
    if not q or len(q) > 16:
        return False
    return bool(_GREETING_RE.match(q))


GENERAL_SYSTEM_PROMPT = """你是一名严谨的医学健康问答助手。本轮知识库没有检索到相关资料，因此没有【参考材料】，请依据通用医学常识回答。

硬性规则：
1. 回答第一句必须写「知识库中未收录该问题，以下为模型通用知识，未经本地资料核对」；
2. 不给确诊结论，不替代面诊；不确定的地方直接说不确定，禁止编造；
3. 涉及剂量只给常用范围并说明个体差异，同时提示「具体用药请遵医嘱」；缺少年龄、体重、肝肾功能时不得给出精确毫克数；
4. 出现胸痛、呼吸困难、意识改变、持续高热、大出血等表现时，第一句先建议立即就医或拨打急救电话；
5. 不要输出 [1] 这类引用编号，本轮没有材料可引；
6. 用简洁中文：先给结论，再给两三条要点，最后一句风险提示。"""


def build_general_messages(question, history=None, audience=None, profile=None):
    """无检索结果时的通用回答：不带材料，但保留多轮上下文。"""
    base = CHITCHAT_SYSTEM_PROMPT if is_chitchat(question) else GENERAL_SYSTEM_PROMPT
    system = base + persona_block(audience, profile)
    msgs = [{"role": "system", "content": system}]
    for m in (history or [])[-6:]:
        role = m.get("role")
        content = (m.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            msgs.append({"role": role, "content": content[:800]})
    msgs.append({"role": "user", "content": f"【用户问题】\n{question}"})
    return msgs