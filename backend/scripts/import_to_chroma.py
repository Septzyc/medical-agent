"""把现有 137 段索引导入真实的 Chroma 持久化库。

向量直接复用 local_vectors.npy，不重新调用 embedding 接口（省钱、可复现）。
运行：backend 目录下
    .\.venv\Scripts\python.exe scripts\import_to_chroma.py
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

index = json.loads((SRC / "local_index.json").read_text(encoding="utf-8"))
vectors = np.load(SRC / "local_vectors.npy")

client = chromadb.PersistentClient(path=str(DB_DIR))
try:
    client.delete_collection(COLLECTION)
except Exception:
    pass
col = client.create_collection(
    name=COLLECTION,
    metadata={"hnsw:space": "cosine", "desc": "医学知识库片段，bge-m3 1024 维"},
)

ids, docs, metas = [], [], []
for row in index:
    meta = {k: v for k, v in (row.get("metadata") or {}).items() if isinstance(v, (str, int, float, bool))}
    meta["chars"] = len(row.get("document") or "")
    ids.append(str(row["id"]))
    docs.append(row.get("document") or "")
    metas.append(meta)

col.add(ids=ids, documents=docs, metadatas=metas, embeddings=vectors.tolist())

print(f"集合名: {col.name}")
print(f"写入条数: {col.count()}")
peek = col.peek(limit=2)
for i, cid in enumerate(peek["ids"]):
    print(f"[{cid}] {peek['metadatas'][i].get('title')} | {peek['documents'][i][:40]}...")
print(f"库目录: {DB_DIR}")