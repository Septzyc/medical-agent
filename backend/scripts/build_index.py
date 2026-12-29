"""一键建库。

用法（在 backend 目录下执行）：
    python scripts/build_index.py --dry-run       # 只解析和切块，不调用接口，先检查切块质量
    python scripts/build_index.py                 # 正式建库（需要 EMBED_API_KEY）
    python scripts/build_index.py --fake-embed    # 用伪向量跑通链路（不需要 key，语义无效）
    python scripts/build_index.py --rebuild       # 清空旧索引后重建（默认就是重建）
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rag import ingest  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="医学知识库建库脚本")
    ap.add_argument("--raw", default=None, help="原始文档目录，默认 backend/data/raw")
    ap.add_argument("--dry-run", action="store_true", help="只解析切块，不向量化不入库")
    ap.add_argument("--fake-embed", action="store_true", help="用伪向量自检链路")
    ap.add_argument("--no-rebuild", action="store_true", help="追加写入，不清空旧索引")
    args = ap.parse_args()

    ingest.ingest(
        rebuild=not args.no_rebuild,
        dry_run=args.dry_run,
        fake_embed=args.fake_embed,
        raw_dir=args.raw,
    )


if __name__ == "__main__":
    main()