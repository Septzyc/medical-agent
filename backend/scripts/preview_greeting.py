"""渲染冬至贺卡预览：输出 HTML 与 PNG，用于发信前人工检查排版。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.tools import greeting  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent.parent / "preview"
OUT_DIR.mkdir(parents=True, exist_ok=True)

html = greeting.render(
    occasion="冬至",
    lines=["岁末天寒，寒意渐浓，炉火正暖", "人间忽晚，山河已冬", "一碗热汤，足以抵御漫长的冬"],
    quote="天时人事日相催，冬至阳生春又来",
    signature="朱同学",
    to_name="朱老师",
)

html_path = OUT_DIR / "冬至贺卡.html"
html_path.write_text(html, encoding="utf-8")
print(html_path)

print(greeting.plain_text(
    occasion="冬至",
    lines=["岁末天寒，寒意渐浓，炉火正暖", "人间忽晚，山河已冬", "一碗热汤，足以抵御漫长的冬"],
    signature="朱同学",
    to_name="朱老师",
))