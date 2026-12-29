"""文本切块。

策略：优先按标题/段落边界切，超长段落再按字数硬切；
每个块携带上一块尾部 overlap 个字符，保证跨块语义连续。
"""
import re

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


def normalize(text: str) -> str:
    """统一换行、去掉多余空行和行尾空白。"""
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_sections(text: str):
    """把 markdown 按标题切成 [(章节标题, 正文)]；没有标题就整篇当一节。"""
    lines = normalize(text).split("\n")
    sections, buf, cur_title = [], [], ""
    for line in lines:
        m = _HEADING.match(line.strip())
        if m:
            body = "\n".join(buf).strip()
            if body:
                sections.append((cur_title, body))
            cur_title = m.group(2).strip()
            buf = []
        else:
            buf.append(line)
    body = "\n".join(buf).strip()
    if body:
        sections.append((cur_title, body))
    if not sections:
        sections = [("", normalize(text))]
    return sections


def split_text(text: str, chunk_size: int, overlap: int):
    """按段落聚合切块，块与块之间保留 overlap 字符的重叠。"""
    text = normalize(text)
    if not text:
        return []
    chunk_size = max(80, int(chunk_size))
    overlap = max(0, min(int(overlap), chunk_size // 2))

    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, buf = [], ""

    def flush():
        nonlocal buf
        if buf.strip():
            chunks.append(buf.strip())
        buf = ""

    for p in paras:
        # 超长段落：先冲掉缓存，再按窗口硬切
        if len(p) > chunk_size:
            flush()
            step = max(1, chunk_size - overlap)
            for i in range(0, len(p), step):
                piece = p[i:i + chunk_size].strip()
                if len(piece) >= 20:
                    chunks.append(piece)
                if i + chunk_size >= len(p):
                    break
            continue

        if len(buf) + len(p) + 1 <= chunk_size:
            buf = f"{buf}\n{p}".strip()
        else:
            tail = buf[-overlap:] if overlap else ""
            flush()
            buf = f"{tail}\n{p}".strip()
    flush()

    return [c for c in chunks if len(c) >= 20]