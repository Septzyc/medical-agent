# -*- coding: utf-8 -*-
"""读图工具：把药盒 / 化验单 / 处方的照片转成结构化文字。

设计原则：
1. 视觉模型只负责"看清楚、抄准"，不做诊断，也不负责组织回答；
2. 抄出来的文字交给原来的 RAG 链路当材料用，回答口径和纯文字问答保持一致；
3. 图片里看不清、被遮挡、畸变的地方必须显式写"无法识别"，不允许猜。
"""
import re

from .. import config
from ..llm import client as llm

KINDS = ("drug_box", "lab_report", "prescription", "other")

READ_PROMPT = """你是医学知识库的"读图录入员"。你的唯一任务是看清楚图片里的文字，把它整理成给下游问答系统使用的结构化文本，不做诊断、不给建议。

请按下面的格式输出（没有的项写"无"，看不清的写"无法识别"，绝不猜测）：

【图片类型】药盒 / 化验单 / 处方 / 其他
【药品名称】
【商品名或厂家】
【规格】每片或每粒多少毫克，一盒多少
【主要成分】
【适应症】
【用法用量】原文怎么写就怎么抄，包括每日几次、每次几片、饭前饭后
【注意事项】孕妇、儿童、肝肾功能、与其他药物的冲突等，只抄图上有的
【批准文号】国药准字等
【其他文字】

如果是化验单或检查报告，改用这个格式：
【图片类型】化验单
【检查项目】逐行列出：项目名｜结果数值｜单位｜参考范围｜是否异常
【采样时间】
【其他文字】

如果是处方：
【图片类型】处方
【诊断】
【药品】逐行列出：药名｜规格｜用法｜数量
【医师与日期】

要求：
1. 只抄写图片上真实存在的文字，不要补充医学常识，不要解释；
2. 数字、单位、剂量必须逐字核对，容易混淆的 0.5 与 5、mg 与 ml 要格外小心；
3. 图片模糊或只拍到一部分时，注明"图片不完整，仅供参考"；
4. 最后单独一行写：识别置信度：高/中/低。
"""


def _strip_code_fence(text):
    text = (text or "").strip()
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def read_image(data_url, question=""):
    """把 data URL 或纯 base64 的图片交给视觉模型，返回结构化文本。

    data_url：形如 data:image/jpeg;base64,xxxx 或直接是 base64 串
    question：用户附带的问题，只用于提示模型重点看什么，不影响"只抄不猜"的约束
    """
    if not config.VISION_ENABLED:
        raise RuntimeError("读图功能未启用")

    url = data_url.strip()
    if not url.startswith("data:"):
        url = "data:image/jpeg;base64," + url

    hint = ""
    if question:
        hint = f"\n\n用户这轮想知道的是：{question}\n（仍然只抄图上的内容，不要因为这个问题去推测图片以外的信息。）"

    messages = [{
        "role": "user",
        "content": [
            {"type": "image_url", "image_url": {"url": url}},
            {"type": "text", "text": READ_PROMPT + hint},
        ],
    }]
    raw = llm.chat_vision(messages)
    return _strip_code_fence(raw)


def guess_kind(extracted):
    """从读图结果里粗略判断类型，用于前端提示与后续检索策略。"""
    text = extracted or ""
    if "化验单" in text or "检查项目" in text:
        return "lab_report"
    if "处方" in text:
        return "prescription"
    if "药品名称" in text:
        return "drug_box"
    return "other"


def search_text(extracted, question=""):
    """把读图结果压成一段适合做检索的短文本。"""
    lines = [l.strip() for l in (extracted or "").split("\n") if l.strip()]
    keep = []
    for line in lines:
        if line.startswith("【") or "：" in line:
            keep.append(line)
        if len(" ".join(keep)) > 220:
            break
    return (" ".join(keep) or question or "")[:300]
