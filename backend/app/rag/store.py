"""向量库封装。

默认使用 Chroma（持久化到 data/chroma）；
如果环境里没装 chromadb，自动降级为本地 numpy 实现（同样落盘，适合几千条以内）。
对上层只暴露 add / query / count / reset 四个方法。
"""
import json

import numpy as np

from .. import config
from .bm25 import BM25

_store = None
_backend = "none"
_version = 0          # 每次写入/清空自增，用于让 BM25 索引失效重建
_bm25_cache = {"version": -1, "index": None}


def _bump():
    global _version
    _version += 1


class ChromaStore:
    name = "chroma"

    def __init__(self):
        import chromadb
        from chromadb.config import Settings

        config.STORE_DIR.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(config.STORE_DIR),
            settings=Settings(anonymized_telemetry=False),
        )
        self._col = self._client.get_or_create_collection(
            name=config.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def add(self, ids, documents, embeddings, metadatas):
        self._col.add(ids=ids, documents=documents, embeddings=embeddings, metadatas=metadatas)
        _bump()

    def all_items(self):
        res = self._col.get(include=["documents", "metadatas"])
        return [
            {"id": i, "document": d, "metadata": m or {}}
            for i, d, m in zip(res["ids"], res["documents"], res["metadatas"])
        ]

    def query(self, embedding, k):
        res = self._col.query(
            query_embeddings=[embedding],
            n_results=max(1, k),
            include=["documents", "metadatas", "distances"],
        )
        out = []
        for i in range(len(res["ids"][0])):
            out.append({
                "id": res["ids"][0][i],
                "document": res["documents"][0][i],
                "metadata": res["metadatas"][0][i] or {},
                # cosine 空间下 distance = 1 - 相似度
                "score": 1.0 - float(res["distances"][0][i]),
            })
        return out

    def count(self):
        return self._col.count()

    def reset(self):
        self._client.delete_collection(config.COLLECTION_NAME)
        self._col = self._client.get_or_create_collection(
            name=config.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        _bump()


class LocalStore:
    """零依赖兜底实现：JSON 存文本和元数据，npy 存向量。"""

    name = "local"

    def __init__(self):
        config.STORE_DIR.mkdir(parents=True, exist_ok=True)
        self.meta_path = config.STORE_DIR / "local_index.json"
        self.vec_path = config.STORE_DIR / "local_vectors.npy"
        self.items, self.vectors = [], None
        if self.meta_path.exists() and self.vec_path.exists():
            try:
                self.items = json.loads(self.meta_path.read_text(encoding="utf-8"))
                self.vectors = np.load(self.vec_path)
            except Exception:
                self.items, self.vectors = [], None

    def add(self, ids, documents, embeddings, metadatas):
        for i, d, m in zip(ids, documents, metadatas):
            self.items.append({"id": i, "document": d, "metadata": m})
        vecs = np.asarray(embeddings, dtype="float32")
        self.vectors = vecs if self.vectors is None or len(self.vectors) == 0 else np.vstack([self.vectors, vecs])
        self._save()
        _bump()

    def all_items(self):
        return list(self.items)

    def query(self, embedding, k):
        if self.vectors is None or not self.items:
            return []
        q = np.asarray(embedding, dtype="float32")
        q = q / (np.linalg.norm(q) + 1e-8)
        mat = self.vectors / (np.linalg.norm(self.vectors, axis=1, keepdims=True) + 1e-8)
        sims = mat @ q
        order = np.argsort(-sims)[:max(1, k)]
        return [{
            "id": self.items[i]["id"],
            "document": self.items[i]["document"],
            "metadata": self.items[i]["metadata"],
            "score": float(sims[i]),
        } for i in order]

    def count(self):
        return len(self.items)

    def reset(self):
        self.items, self.vectors = [], None
        for p in (self.meta_path, self.vec_path):
            if p.exists():
                p.unlink()
        _bump()

    def _save(self):
        self.meta_path.write_text(json.dumps(self.items, ensure_ascii=False), encoding="utf-8")
        np.save(self.vec_path, self.vectors)


def get_store():
    global _store, _backend
    if _store is None:
        try:
            _store = ChromaStore()
            _backend = "chroma"
        except Exception as exc:
            print(f"[store] Chroma 不可用（{type(exc).__name__}: {exc}），降级为本地 numpy 存储")
            _store = LocalStore()
            _backend = "local"
    return _store


def backend_name():
    return _backend


def get_bm25():
    """BM25 索引按需构建并缓存，写入/清空索引后自动失效。"""
    global _bm25_cache
    if _bm25_cache["index"] is None or _bm25_cache["version"] != _version:
        items = get_store().all_items()
        _bm25_cache = {"version": _version, "index": BM25(items)}
    return _bm25_cache["index"]


def keyword_search(query, k):
    return get_bm25().search(query, k)