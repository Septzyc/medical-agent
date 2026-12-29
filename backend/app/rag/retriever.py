"""检索：向量召回 + BM25 关键词召回 → 加权融合 → 阈值过滤。

为什么混合：
- 纯向量对短问句不敏感（「阿莫西林能吃吗」和「用法用量」语义距离远）；
- 纯关键词对同义改写不敏感（「不良反应」vs「副作用」）。

融合方式用「加权分数」而不是 RRF：语料只有几十上百块时，两路召回的列表几乎重合，
RRF 的排名差异会被抹平，导致明明向量分最高的段落排到后面。这里以向量分为主，
关键词分归一化后只做小幅加成。
"""
from .. import config
from . import embedder
from . import synonym
from . import store as store_mod

LEX_WEIGHT = 0.15   # 关键词加成权重，相对向量分
LEX_BYPASS_TOP = 3  # BM25 前 3 名可以绕过向量阈值（救短问句用）
# 但绕过也不是无条件的：库外问题（阑尾炎、天气）在 BM25 里同样有高分垃圾命中
# （字二元重合所致），必须再用一个更宽松的向量下限把它们挡掉。
# 实测库内绕过候选 vec 最低 0.504，库外最高 0.452，取 0.48。
LEX_BYPASS_VEC_FLOOR = 0.48
VEC_POOL_FACTOR = 3  # 向量召回池放大倍数，保证关键词命中段也能拿到真实向量分


def _fuse(vec_hits, lex_hits):
    table = {}
    for h in vec_hits:
        table[h["id"]] = {
            "id": h["id"],
            "document": h["document"],
            "metadata": h["metadata"],
            "vec": float(h["score"]),
            "lex": 0.0,
        }
    for h in lex_hits:
        item = table.setdefault(h["id"], {
            "id": h["id"],
            "document": h["document"],
            "metadata": h["metadata"],
            "vec": 0.0,
            "lex": 0.0,
        })
        item["lex"] = float(h["score"])

    max_lex = max((h["score"] for h in lex_hits), default=0.0) or 1.0
    for item in table.values():
        item["combined"] = item["vec"] + LEX_WEIGHT * (item["lex"] / max_lex)
    return list(table.values())


def retrieve(query, top_k=None, top_n=None, threshold=None, fake_embed=False):
    top_k = top_k or config.TOP_K
    top_n = top_n or config.TOP_N
    threshold = config.SCORE_THRESHOLD if threshold is None else threshold

    # 口语 → 规范术语（牙疼→牙痛、发烧→发热），只影响检索，不影响给模型的原问题
    query_norm = synonym.normalize(query)
    vec = embedder.embed_texts([query_norm], fake=fake_embed)[0]
    vec_hits = store_mod.get_store().query(vec, top_k * VEC_POOL_FACTOR)
    lex_hits = store_mod.keyword_search(query_norm, top_k)

    fused = _fuse(vec_hits, lex_hits)

    lex_top_ids = {h["id"] for h in lex_hits[:LEX_BYPASS_TOP]}
    kept = [
        x for x in fused
        if x["vec"] >= threshold
        or (x["id"] in lex_top_ids and x["vec"] >= LEX_BYPASS_VEC_FLOOR)
    ]
    kept.sort(key=lambda x: x["combined"], reverse=True)

    for x in kept:
        x["score"] = round(x["vec"], 3)
        # 向量分不够、靠关键词救回来的段落，前端可以单独标注
        x["keyword_hit"] = x["id"] in lex_top_ids and x["vec"] < threshold
    return kept[:top_n]