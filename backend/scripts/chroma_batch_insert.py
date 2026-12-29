# -*- coding: utf-8 -*-
r"""Chroma 向量库 · 分批入库过程（可截图版）。

把知识库 137 段文本按批写入本地 Chroma 持久化集合，每批结束后打印
"当前集合的元素个数为：N"，最后打印汇总，便于像示例那样截取整个过程。

向量复用 data/chroma/local_vectors.npy（bge-m3，1024 维），不重复调用接口。
运行：backend 目录下
    .\.venv\Scripts\python.exe scripts\chroma_batch_insert.py
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chromadb  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / "data" / "chroma"
DB_DIR = BASE / "data" / "chroma_db"
COLLECTION = "medical_kb"
BATCH = 10

index = json.loads((SRC / "local_index.json").read_text(encoding="utf-8"))
vectors = np.load(SRC / "local_vectors.npy")

print("=" * 66)
print("医学知识库 · Chroma 向量数据库分批入库")
print("=" * 66)
print(f"持久化目录: {DB_DIR}")
print(f"集合名称  : {COLLECTION}")
print(f"待入库片段: {len(index)} 条   |   向量维度: {vectors.shape[1]}   |   距离度量: cosine")
print(f"批大小    : {BATCH} 条/批")
print("-" * 66)

client = chromadb.PersistentClient(path=str(DB_DIR))
try:
    client.delete_collection(COLLECTION)
    print(f"已清空旧集合 {COLLECTION}，开始重新写入...")
except Exception:
    print(f"集合 {COLLECTION} 不存在，新建...")

col = client.create_collection(
    name=COLLECTION,
    metadata={"hnsw:space": "cosine", "desc": "医学知识库片段，bge-m3 1024 维"},
)

for start in range(0, len(index), BATCH):
    part = index[start:start + BATCH]
    ids, docs, metas = [], [], []
    for row in part:
        meta = {k: v for k, v in (row.get("metadata") or {}).items()
                if isinstance(v, (str, int, float, bool))}
        meta["chars"] = len(row.get("document") or "")
        ids.append(str(row["id"]))
        docs.append(row.get("document") or "")
        metas.append(meta)
    col.add(
        ids=ids,
        documents=docs,
        metadatas=metas,
        embeddings=vectors[start:start + len(part)].tolist(),
    )
    print(f"当前集合的元素个数为：{col.count()}")

print("-" * 66)
print(f"医学知识库片段入库完成，集合 {col.name} 元素个数：{col.count()}")

metas = col.get(include=["metadatas"])["metadatas"]
titles = sorted({m["title"] for m in metas})
print(f"来源文档数：{len(titles)} 篇")
print(f"向量维度  ：{len(col.get(limit=1, include=['embeddings'])['embeddings'][0])} 维")
print("=" * 66)

# 入库后做一次相似度检索，验证数据真的可用
res = col.query(query_embeddings=[vectors[0].tolist()], n_results=3)
print("检索验证（用库内第 1 段做查询向量，Top3）：")
for i, (cid, dist, meta) in enumerate(
        zip(res["ids"][0], res["distances"][0], res["metadatas"][0]), 1):
    print(f"  {i}. {meta['title']} · {meta['section']}  相似度={1 - dist:.3f}  id={cid}")
print("=" * 66)