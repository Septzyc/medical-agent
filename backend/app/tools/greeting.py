"""节日贺卡邮件模板。

邮件客户端兼容性差，所以全部用 table 布局 + 内联样式，不用 flex/grid，
图片也用字符代替，避免 QQ 邮箱默认不加载外部图片导致卡片空白。
"""
import html as html_lib

DEFAULT_LINES = [
    "岁末天寒，炉火正暖",
    "一碗热汤，足以抵御漫长的冬",
]

DEFAULT_QUOTE = "天时人事日相催，冬至阳生春又来"

FOOTER = "小小的祝福，愿你有暖可依"


def _spaced(text, gap="10px"):
    """把“冬至安康”排成“冬 至 安 康”，用字间距做呼吸感。"""
    return "".join(
        f'<span style="margin-right:{gap};">{html_lib.escape(ch)}</span>'
        for ch in text
    )


def _salutation(to_name):
    """称呼已经带“老师/教授”时不再重复拼接。"""
    name = (to_name or "").strip()
    if not name:
        return ""
    if name.endswith(("老师", "教授", "先生", "女士", "同学", "主任")):
        return name + "："
    return name + "老师："


def render(occasion="冬至", lines=None, quote="", signature="", to_name=""):
    """返回完整 HTML。lines 为祝福短句，最多取 4 句。"""
    lines = [str(x).strip() for x in (lines or []) if str(x).strip()][:4] or DEFAULT_LINES
    quote = (quote or "").strip() or DEFAULT_QUOTE
    title = _spaced((occasion or "冬至") + "安康")

    line_html = "".join(
        f'<div style="font-size:14px;line-height:2.1;color:#8a6f55;">{html_lib.escape(t)}</div>'
        for t in lines
    )
    greeting = html_lib.escape(_salutation(to_name))
    sign = html_lib.escape(signature) if signature else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html_lib.escape(occasion)}安康</title></head>
<body style="margin:0;padding:0;background:#efe7d9;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
       style="background:#efe7d9;padding:26px 12px;">
  <tr><td align="center">
    <table role="presentation" width="560" cellpadding="0" cellspacing="0" border="0"
           style="width:560px;max-width:100%;background:#fdf8f0;border:1px solid #e6d3b3;">
      <tr><td align="center" style="padding:34px 30px 0;">
        <div style="font-size:26px;line-height:1;color:#9dc0d8;">&#10052;</div>
      </td></tr>

      <tr><td align="center" style="padding:18px 30px 0;">
        <div style="font-family:'Songti SC',STSong,SimSun,serif;font-size:25px;
                    color:#6d4b2e;letter-spacing:2px;">{title}</div>
      </td></tr>

      <tr><td align="center" style="padding:16px 30px 0;">
        <div style="width:36px;height:1px;background:#d8bfa0;font-size:0;line-height:0;">&nbsp;</div>
      </td></tr>

      <tr><td align="center" style="padding:16px 30px 0;">
        <div style="font-size:12px;color:#a98e6f;letter-spacing:1px;">{greeting}</div>
      </td></tr>

      <tr><td align="center" style="padding:12px 30px 0;font-family:'Songti SC',STSong,SimSun,serif;">
        {line_html}
      </td></tr>

      <tr><td style="padding:22px 44px 0;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
               style="background:#fbf1e2;border:1px solid #eddcc2;">
          <tr><td align="center" style="padding:18px 16px;">
            <div style="font-family:'Songti SC',STSong,SimSun,serif;font-size:13px;
                        line-height:1.9;color:#7d6046;">“{html_lib.escape(quote)}”</div>
            <div style="height:8px;font-size:0;line-height:0;">&nbsp;</div>
            <div style="font-size:12px;line-height:1.9;color:#9a7f63;">
              愿你三冬暖，愿你春不寒
            </div>
          </td></tr>
        </table>
      </td></tr>

      <tr><td align="center" style="padding:22px 30px 0;">
        <div style="font-size:11.5px;color:#b39a7d;letter-spacing:0.5px;">{FOOTER}</div>
      </td></tr>

      <tr><td align="center" style="padding:20px 30px 30px;">
        <div style="width:30px;height:1px;background:#e6d3b3;font-size:0;line-height:0;">&nbsp;</div>
        <div style="height:12px;font-size:0;line-height:0;">&nbsp;</div>
        <div style="font-family:'Songti SC',STSong,SimSun,serif;font-size:12.5px;color:#8a6f55;">{sign}</div>
      </td></tr>
    </table>
  </td></tr>
</table>
</body></html>"""


def plain_text(occasion="冬至", lines=None, signature="", to_name=""):
    lines = [str(x).strip() for x in (lines or []) if str(x).strip()][:4] or DEFAULT_LINES
    head = _salutation(to_name)
    sign = signature or ""
    return "\n".join([head, "", f"{occasion}安康！", ""] + lines + ["", sign]).strip()