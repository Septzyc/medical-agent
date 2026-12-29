"""文本向量化：调用 bge-m3（硅基流动，兼容 OpenAI embeddings 接口）。

fake=True 时用确定性伪向量，只用于验证「切块→入库→检索」链路是否打通，
不产生任何语义，切勿用于真实问答。
"""
import hashlib
import math

import numpy as np
import requests

from .. import config

FAKE_DIM = 1024


class EmbedError(RuntimeError):
    pass


def _fake_vector(text: str):
    seed = int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    v = rng.normal(size=FAKE_DIM)
    return (v / (np.linalg.norm(v) + 1e-8)).tolist()


def embed_texts(texts, batch_size=None, fake=False):
    """把一批文本转成向量，返回 list[list[float]]，顺序与输入一致。"""
    texts = [t if isinstance(t, str) else str(t) for t in texts]
    if not texts:
        return []
    if fake:
        return [_fake_vector(t) for t in texts]

    if not config.EMBED_API_KEY:
        raise EmbedError("未配置 EMBED_API_KEY，请复制 .env.example 为 .env 并填写向量模型 Key")

    batch_size = batch_size or config.EMBED_BATCH
    vectors = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        payload = {"model": config.EMBED_MODEL, "input": batch, "encoding_format": "float"}
        try:
            resp = requests.post(
                f"{config.EMBED_BASE_URL}/embeddings",
                headers={
                    "Authorization": f"Bearer {config.EMBED_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=90,
            )
        except requests.RequestException as exc:
            raise EmbedError(f"向量接口网络错误：{exc}") from exc

        if resp.status_code != 200:
            raise EmbedError(f"向量接口返回 {resp.status_code}：{resp.text[:300]}")

        data = resp.json().get("data", [])
        data.sort(key=lambda x: x.get("index", 0))
        vectors.extend([d["embedding"] for d in data])

    if len(vectors) != len(texts):
        raise EmbedError(f"向量数量不匹配：期望 {len(texts)}，实际 {len(vectors)}")
    return vectors


def cosine(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) + 1e-8
    nb = math.sqrt(sum(y * y for y in b)) + 1e-8
    return dot / (na * nb)