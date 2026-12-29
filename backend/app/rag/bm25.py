"""轻量 BM25 关键词检索。

中文不依赖分词器：按「单字 + 字二元」切分，对短问句和专有名词（药名、指标）特别有效，
正好补向量检索在「阿莫西林能吃吗」这类短句上的短板。
"""
import math
import re
from collections import Counter

_SEG = re.compile(r"[\u4e00-\u9fa5A-Za-z0-9]+")
_ALNUM = re.compile(r"[A-Za-z0-9]+")


def tokenize(text):
    """只取「字二元 + 英文数字词」。

    不用单字：单字（能、天、的）几乎每篇都有，会把无关文档全部召回。
    """
    tokens = []
    for seg in _SEG.findall(text or ""):
        if _ALNUM.fullmatch(seg):
            tokens.append(seg.lower())
            continue
        tokens.extend(seg[i:i + 2] for i in range(len(seg) - 1))
    return tokens


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.docs = docs
        self.tfs, self.lens = [], []
        df = Counter()
        for d in docs:
            tf = Counter(tokenize(d["document"]))
            self.tfs.append(tf)
            self.lens.append(sum(tf.values()))
            df.update(tf.keys())
        self.N = len(docs)
        self.avgdl = (sum(self.lens) / self.N) if self.N else 0.0
        self.idf = {
            t: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for t, n in df.items()
        }

    def search(self, query, k):
        if not self.N:
            return []
        q = tokenize(query)
        if not q:
            return []
        scored = []
        for i, tf in enumerate(self.tfs):
            dl = self.lens[i]
            s = 0.0
            for t in q:
                f = tf.get(t)
                if not f:
                    continue
                denom = f + self.k1 * (1 - self.b + self.b * dl / max(1e-6, self.avgdl))
                s += self.idf.get(t, 0.0) * f * (self.k1 + 1) / denom
            if s > 0:
                scored.append((s, i))
        scored.sort(reverse=True)
        return [
            {
                "id": self.docs[i]["id"],
                "document": self.docs[i]["document"],
                "metadata": self.docs[i]["metadata"],
                "score": s,
            }
            for s, i in scored[:max(1, k)]
        ]