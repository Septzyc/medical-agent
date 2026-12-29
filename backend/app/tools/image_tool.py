"""图片生成工具：把用户的口头描述转成生图提示词，调用图片接口，落盘到 data/images。

设计取舍：
- 不额外调一次大模型去改写提示词（那要多 2~3 秒），直接用规则把口语里的
  "帮我画一张……""来张……"削掉，再补一段固定的医学科普风格约束；
- 生成结果落本地，前端通过 /images/xxx.png 访问，避免依赖服务商的临时链接
  （siliconflow 返回的 URL 带签名、几小时就过期，写进对话里会变裂图）。
"""
import hashlib
import re
import time
from pathlib import Path

import requests

from .. import config

# 门控：只有明显在要图时才进这个分支，省一次接口调用和时间
_GATE = re.compile(
    r"(画一?[张幅个只条朵辆座头]|画个|画张|绘制|作图|生成一?[张幅]|生成图片|生成图像|"
    r"来一?[张幅]图|来一?[张幅]|给我画|帮我画|配图|插图|示意图|简笔画|海报|效果图|"
    r"(画|绘制).{0,12}(图|插画|示意))",
    re.IGNORECASE,
)

# 句首的口语动词，生成提示词前削掉，否则模型会把"帮我画一张"也画进去
_LEAD = re.compile(
    r"^(请|麻烦|你)?(帮我|给我|替我)?(用?[Aa][Ii])?(画|绘制|生成|做|出|来)"
    r"(一?[张幅个份只条朵辆座头])?(图片|图像|图|插画|示意图|简笔画|海报|效果图)?[：:，,\s]*"
)

# 医学题材才加"科普示意图"的约束，别的题材用中性描述，免得画只猫也成了科普图
_MEDICAL_RE = re.compile(
    r"(医|病|症|炎|癌|痛|药|护理|康复|治疗|诊疗|诊断|饮食|营养|手术|体检|"
    r"血糖|血压|血脂|发热|发烧|感冒|咳嗽|过敏|免疫|解剖|器官|穴位|孕|婴|儿童|"
    r"老年|心理|睡眠|运动|戒烟|限盐|健康|卫生|检查|急救)"
)

_STYLE = "，医学科普示意图，简洁扁平化插画风格，柔和配色，主体清晰居中，画面干净，不要文字和水印"
_STYLE_PLAIN = "，简洁插画风格，色彩柔和，画面干净，构图完整，主体清晰居中，不要文字和水印"


def gate(question):
    """判断这句话是不是在要一张图。"""
    return bool(_GATE.search(question or ""))


def core_text(question):
    """削掉"帮我画一张"这类口语，留下真正要画的内容。"""
    text = (question or "").strip()
    text = _LEAD.sub("", text)
    text = re.sub(r"[，。！？~～\s]+$", "", text).strip(" ，、")
    return text or "人体免疫系统示意"


def is_medical(text):
    return bool(_MEDICAL_RE.search(text or ""))


def build_prompt(question):
    """把用户口语整成生图提示词；医学题材走科普风格，其他题材走中性风格。"""
    body = core_text(question)
    style = _STYLE if is_medical(body) or is_medical(question) else _STYLE_PLAIN
    return (body[:400] + style)[:700]


def _download(url, name):
    config.IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    path = Path(config.IMAGE_DIR) / name
    resp = requests.get(url, timeout=config.IMAGE_TIMEOUT)
    resp.raise_for_status()
    path.write_bytes(resp.content)
    return path


def _call(model, prompt, negative_prompt=""):
    payload = {
        "model": model,
        "prompt": prompt,
        "image_size": config.IMAGE_SIZE,
        "batch_size": 1,
        "num_inference_steps": 25,
        "guidance_scale": 7.5,
    }
    if negative_prompt:
        payload["negative_prompt"] = negative_prompt

    resp = requests.post(
        f"{config.LLM_BASE_URL}/images/generations",
        headers={
            "Authorization": f"Bearer {config.LLM_API_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=config.IMAGE_TIMEOUT,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"{model} 返回 {resp.status_code}：{resp.text[:200]}")
    data = resp.json()
    images = data.get("images") or data.get("data") or []
    if not images:
        raise RuntimeError(f"{model} 没有返回图片")
    return images[0].get("url") or ""


def generate(question):
    """生成一张图，返回 {url, path, model, prompt, elapsed}；失败抛 RuntimeError。"""
    if not config.IMAGE_ENABLED:
        raise RuntimeError("图片生成未启用：需要配置 LLM_API_KEY（backend/.env）")

    prompt = build_prompt(question)
    models = [config.IMAGE_MODEL]
    if config.IMAGE_FALLBACK_MODEL and config.IMAGE_FALLBACK_MODEL != config.IMAGE_MODEL:
        models.append(config.IMAGE_FALLBACK_MODEL)

    t0 = time.time()
    errors = []
    for model in models:
        try:
            remote = _call(model, prompt, "文字, 水印, logo, 低清晰度, 畸形手指")
            if not remote:
                raise RuntimeError("图片地址为空")
            digest = hashlib.md5(f"{prompt}{time.time()}".encode()).hexdigest()[:10]
            name = f"{time.strftime('%Y%m%d_%H%M%S')}_{digest}.png"
            path = _download(remote, name)
            return {
                "url": f"/images/{name}",
                "path": str(path),
                "model": model,
                "label": core_text(question)[:24],
                "prompt": prompt,
                "elapsed": round(time.time() - t0, 1),
            }
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{model}: {exc}")

    raise RuntimeError("；".join(errors))
