r"""邮件工具的演练测试：不连真实 SMTP，只验证「工具调用 → 草稿 → 确认」链路。

用法：backend 目录下运行
    .\.venv\Scripts\python.exe scripts\dev_mail_dryrun.py
然后另开一个窗口用 curl / 浏览器都行，端口 8010，不影响 8000 上跑的正服务。
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("SMTP_HOST", "smtp.example.com")
os.environ.setdefault("SMTP_PORT", "465")
os.environ.setdefault("SMTP_USER", "demo@example.com")
os.environ.setdefault("SMTP_PASS", "dryrun")
os.environ.setdefault("MAIL_DRY_RUN", "true")
os.environ.setdefault("MAIL_SIGNATURE", "朱同学")
os.environ.setdefault("MAIL_CONTACTS", '{"张老师": "teacher@example.edu.cn"}')

import uvicorn  # noqa: E402

from app.main import app  # noqa: E402

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8010, log_level="info")