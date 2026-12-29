"""全局配置：环境变量、路径、切块与检索参数。

所有可调参数都集中在这里，方便做对比实验（改 .env 即可，不用动代码）。
"""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent      # backend/
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
STORE_DIR = DATA_DIR / "chroma"

load_dotenv(BASE_DIR / ".env")

# ---------- 生成模型 ----------
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "120"))

# ---------- 向量模型 ----------
EMBED_API_KEY = os.getenv("EMBED_API_KEY", "")
EMBED_BASE_URL = os.getenv("EMBED_BASE_URL", "https://api.siliconflow.cn/v1").rstrip("/")
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-m3")
EMBED_BATCH = int(os.getenv("EMBED_BATCH", "16"))

# ---------- 视觉模型（读药盒 / 化验单这类图片） ----------
# 与文字模型分开配置：读图用一个单独的多模态模型，文字问答仍走 LLM_MODEL
VL_API_KEY = os.getenv("VL_API_KEY", "").strip() or LLM_API_KEY
VL_BASE_URL = (os.getenv("VL_BASE_URL", "").strip() or EMBED_BASE_URL).rstrip("/")
VL_MODEL = os.getenv("VL_MODEL", "Qwen/Qwen3-VL-32B-Instruct").strip()
VL_TIMEOUT = int(os.getenv("VL_TIMEOUT", "120"))
VISION_ENABLED = os.getenv("VISION_ENABLED", "true").strip().lower() in ("1", "true", "yes")

# ---------- 切块 ----------
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))

# ---------- 检索 ----------
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "medical_kb")
TOP_K = int(os.getenv("TOP_K", "8"))              # 召回条数
TOP_N = int(os.getenv("TOP_N", "4"))              # 交给模型条数
SCORE_THRESHOLD = float(os.getenv("SCORE_THRESHOLD", "0.55"))
HISTORY_TURNS = int(os.getenv("HISTORY_TURNS", "3"))

# ---------- 回答模式 ----------
# rag    ：只依据知识库，查不到就拒答
# hybrid ：有资料就用资料答；没资料用模型通用知识答，并显著标注（默认）
# direct ：完全不检索，直接让模型回答
ANSWER_MODE = os.getenv("ANSWER_MODE", "hybrid").strip().lower()
ALLOW_GENERAL = os.getenv("ALLOW_GENERAL", "true").strip().lower() in ("1", "true", "yes")

# ---------- 邮件工具 ----------
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASS = os.getenv("SMTP_PASS", "").strip()
MAIL_FROM_NAME = os.getenv("MAIL_FROM_NAME", "医学知识库问答助手").strip()
MAIL_SIGNATURE = os.getenv("MAIL_SIGNATURE", "").strip()
# 演练模式：不真正连 SMTP，只返回模拟结果，用于演示与联调
MAIL_DRY_RUN = os.getenv("MAIL_DRY_RUN", "false").strip().lower() in ("1", "true", "yes")
# 附件只允许从项目目录里取，避免被诱导读取系统文件
MAIL_ATTACH_DIR = os.getenv("MAIL_ATTACH_DIR", "").strip() or str(BASE_DIR.parent)
MAIL_MAX_ATTACH_MB = int(os.getenv("MAIL_MAX_ATTACH_MB", "10"))
EMAIL_ENABLED = (
    os.getenv("EMAIL_ENABLED", "true").strip().lower() in ("1", "true", "yes")
    and bool(SMTP_HOST and SMTP_USER and SMTP_PASS)
)


def _load_contacts():
    """MAIL_CONTACTS 形如 {"王老师": "wang@xx.edu.cn"}，用于把人名解析成邮箱。"""
    raw = os.getenv("MAIL_CONTACTS", "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items()}


MAIL_CONTACTS = _load_contacts()

# ---------- 图片生成工具 ----------
# 用同一个网关的图片接口；Kolors 速度快，失败时自动换 Qwen-Image
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "Kwai-Kolors/Kolors").strip()
IMAGE_FALLBACK_MODEL = os.getenv("IMAGE_FALLBACK_MODEL", "Qwen/Qwen-Image").strip()
IMAGE_SIZE = os.getenv("IMAGE_SIZE", "1024x1024").strip()
IMAGE_TIMEOUT = int(os.getenv("IMAGE_TIMEOUT", "120"))
IMAGE_DIR = DATA_DIR / "images"
IMAGE_ENABLED = (
    os.getenv("IMAGE_ENABLED", "true").strip().lower() in ("1", "true", "yes")
    and bool(LLM_API_KEY)
)