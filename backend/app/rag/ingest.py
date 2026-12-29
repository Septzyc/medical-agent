"""离线建库：解析原始文档 → 切块 → 向量化 → 写入向量库。

支持 .md / .txt / .docx / .pdf。
元数据（title / section / page / publish_date）是引用溯源的前提，必须完整。
"""
import hashlib
import re
from pathlib import Path

from .. import config
from . import embedder, splitter, store as store_mod

SUPPORTED = {".md", ".txt", ".pdf", ".docx"}

# 尽量从正文里嗅出发布日期，用于提示材料时效
_DATE_PATTERNS = [
    re.compile(r"(?:发布|印发|修订|更新)(?:日期|时间)?\s*[:：]\s*(\d{4}\s*[-./年]\s*\d{1,2})"),
    re.compile(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*发布"),
]


def _guess_date(text: str) -> str:
    for pat in _DATE_PATTERNS:
        m = pat.search(text)
        if m:
            return re.sub(r"[年月]", "-", m.group(0).replace("发布", "").replace("印发", "")
                          .replace("修订", "").replace("更新", "").replace("日期", "")
                          .replace("时间", "").replace("：", "").replace(":", "")).strip(" -")
    return ""


def _doc_id(path: Path, index: int, text: str) -> str:
    raw = f"{path.name}:{index}:{text[:80]}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:16]


def _load_pdf(path: Path):
    """返回 [(页码, 文本)]"""
    try:
        import pymupdf as fitz          # PyMuPDF 2.x 推荐写法
    except ImportError:                  # 兼容老版本
        import fitz

    pages = []
    with fitz.open(path) as doc:
        for i, page in enumerate(doc):
            pages.append((i + 1, page.get_text("text") or ""))
    return pages


def _load_docx(path: Path) -> str:
    import docx

    d = docx.Document(str(path))
    return "\n\n".join(p.text for p in d.paragraphs if p.text.strip())


def build_records(raw_dir=None):
    """遍历原始文档，返回 [{id, text, metadata}]。"""
    raw_dir = Path(raw_dir) if raw_dir else config.RAW_DIR
    if not raw_dir.exists():
        return []

    records = []
    for path in sorted(raw_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED:
            continue
        title = path.stem
        suffix = path.suffix.lower()

        if suffix == ".pdf":
            publish_date = ""
            for page_no, page_text in _load_pdf(path):
                body = splitter.normalize(page_text)
                if not body:
                    continue
                if not publish_date:
                    publish_date = _guess_date(body)
                for chunk in splitter.split_text(body, config.CHUNK_SIZE, config.CHUNK_OVERLAP):
                    records.append(_make_record(path, title, chunk, "", page_no, publish_date, len(records)))

        else:
            if suffix == ".docx":
                text = _load_docx(path)
            else:
                text = path.read_text(encoding="utf-8", errors="ignore")
            publish_date = _guess_date(text)
            for section_title, body in splitter.parse_sections(text):
                for chunk in splitter.split_text(body, config.CHUNK_SIZE, config.CHUNK_OVERLAP):
                    records.append(_make_record(path, title, chunk, section_title, -1, publish_date, len(records)))

    return records


def _make_record(path: Path, title, chunk, section, page, publish_date, index):
    meta = {
        "title": title,
        "source": str(path.name),
        "section": section or "",
        "page": int(page),
        "publish_date": publish_date or "",
    }
    # 把标题和章节名拼进正文：向量和 BM25 都能命中「阿莫西林」这类只在标题里出现的药名
    header = f"《{title}》" + (f" · {section}" if section else "")
    text = f"{header}\n{chunk}"
    return {"id": _doc_id(path, index, chunk), "text": text, "metadata": meta}


def ingest(rebuild=True, dry_run=False, fake_embed=False, raw_dir=None, verbose=True):
    """执行建库。返回写入的块数。"""
    records = build_records(raw_dir)
    if verbose:
        print(f"[ingest] 解析到 {len(records)} 个文本块")

    if dry_run:
        for i, r in enumerate(records[:5], 1):
            m = r["metadata"]
            print(f"\n--- 第 {i} 块 | {m['title']} | {m['section'] or '-'} | p{m['page']} ---")
            print(r["text"][:220].replace("\n", " "))
        return len(records)

    if not records:
        if verbose:
            print("[ingest] 没有可入库的文档，请把 PDF/md 放进 data/raw/")
        return 0

    st = store_mod.get_store()
    if rebuild:
        st.reset()
        if verbose:
            print("[ingest] 已清空旧索引")

    texts = [r["text"] for r in records]
    if verbose:
        print(f"[ingest] 向量化 {len(texts)} 条（模型：{'fake' if fake_embed else config.EMBED_MODEL}）")
    embeddings = embedder.embed_texts(texts, fake=fake_embed)

    batch = 200
    for i in range(0, len(records), batch):
        part = records[i:i + batch]
        st.add(
            ids=[r["id"] for r in part],
            documents=[r["text"] for r in part],
            embeddings=embeddings[i:i + batch],
            metadatas=[r["metadata"] for r in part],
        )

    if verbose:
        print(f"[ingest] 完成，当前库内共 {st.count()} 块（后端：{store_mod.backend_name()}）")
    return len(records)