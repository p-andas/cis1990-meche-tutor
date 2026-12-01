"""PDF export (opt-in --pdf):  markdown → HTML → PDF, all pip-installable on Windows.

- `markdown` (pinned) converts the revision-guide markdown (tables, code blocks) to HTML.
- Equations ($...$, $$...$$) are lifted out before conversion so markdown can't mangle them, then rendered by
  KaTeX in the browser (loaded from cdn.jsdelivr.net; without internet they stay as readable LaTeX).
- Playwright (pinned) prints the page with the Edge browser that ships with Windows (`channel="msedge"`), so
  no separate browser download is needed; it falls back to Playwright's own Chromium if installed.
If rendering fails, the HTML file is kept and a clear message is returned — never a crash.
"""
import base64
import datetime
import html
import mimetypes
import re
from pathlib import Path

from agent import config, faults


def readable(text: str) -> str:
    """'teach me the Rankine cycle' -> 'Rankine cycle' (safe as a Windows folder/file name)."""
    text = re.sub(r"(?i)^\s*(teach me|explain|tell me about|what is|what are)\s+(about\s+|how\s+)?(the\s+)?", "", text)
    text = re.sub(r'[<>:"/\\|?*\n]+', " ", text).strip(" .")[:60].strip() or "untitled"   # Windows-safe
    return text[0].upper() + text[1:]


def output_file(kind: str, topic: str, label: str | None = None, ext: str = ".md") -> Path:
    """output/<kind>/<Topic>/<Label> (YYYY-MM-DD HH-MM)<ext> — one folder per mode and topic, readable names."""
    folder = config.ROOT / "output" / kind / readable(topic)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H-%M")
    return folder / f"{label or readable(topic)} ({stamp}){ext}"

KATEX = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist"
PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>{title}</title>
<link rel="stylesheet" href="{katex}/katex.min.css">
<script defer src="{katex}/katex.min.js"></script>
<script defer src="{katex}/contrib/auto-render.min.js"
  onload="renderMathInElement(document.body,{{delimiters:[{{left:'$$',right:'$$',display:true}},{{left:'$',right:'$',display:false}}]}});document.body.dataset.done=1"></script>
<style>
 body {{ font-family: Segoe UI, Arial, sans-serif; font-size: 11pt; line-height: 1.45; margin: 0; color: #111; }}
 h1, h2, h3 {{ color: #1b3a5c; }} table {{ border-collapse: collapse; margin: 8px 0; }}
 td, th {{ border: 1px solid #bbb; padding: 4px 8px; }} th {{ background: #eef2f6; }}
 pre {{ background: #f5f5f5; padding: 8px; white-space: pre-wrap; font-size: 9.5pt; }}
 blockquote {{ border-left: 4px solid #e0b000; background: #fff8e0; margin: 8px 0; padding: 4px 10px; }}
 img {{ max-width: 100%; max-height: 380px; }}
</style></head><body>{body}</body></html>"""


def _protect_math(text: str) -> tuple[str, list[str]]:
    """Swap each equation for a placeholder so markdown leaves it alone."""
    found = []
    def keep(m):
        found.append(m.group(0))
        return f"@@MATH{len(found) - 1}@@"
    return re.sub(r"\$\$.+?\$\$|\$[^$\n]+?\$", keep, text, flags=re.DOTALL), found


def _inline_images(text: str) -> str:
    """Replace ![alt](local file) with an <img> holding the image bytes (base64), so the PDF never depends on
    file paths (spaces in "CIS 1990" broke them). Web URLs and missing files are left unchanged."""
    def embed(m):
        alt, src = m.group(1), m.group(2).strip("<>")
        path = Path(src)
        if src.startswith("http") or not path.is_file():
            return m.group(0)
        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        data = base64.b64encode(path.read_bytes()).decode()
        return f'<img alt="{html.escape(alt)}" src="data:{mime};base64,{data}">'
    return re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", embed, text)


def to_html(md_text: str, title: str) -> str:
    import markdown
    protected, maths = _protect_math(_inline_images(md_text))
    body = markdown.markdown(protected, extensions=["tables", "fenced_code"])
    for i, m in enumerate(maths):
        body = body.replace(f"@@MATH{i}@@", html.escape(m))
    return PAGE.format(title=html.escape(title), katex=KATEX, body=body)


def to_pdf(md_text: str, out_path: Path, title: str = "MechE Tutor") -> tuple[Path | None, str]:
    """Write <out>.html and <out>.pdf. Returns (pdf path or None, message)."""
    out_path = Path(out_path).resolve()                 # absolute → valid file:// links
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html_path = out_path.with_suffix(".html")
    html_path.write_text(to_html(md_text, title), encoding="utf-8")
    if "pdf_missing" in faults.ACTIVE:
        return None, f"PDF renderer unavailable (injected fault) — HTML saved: {html_path.as_uri()}"
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(channel="msedge")
            except Exception:
                browser = pw.chromium.launch()                  # Playwright's own Chromium, if installed
            page = browser.new_page()
            page.goto(html_path.as_uri())
            try:
                page.wait_for_selector("body[data-done]", timeout=8000)   # KaTeX finished
            except Exception:
                pass                                            # offline: equations stay as LaTeX text
            pdf_path = out_path.with_suffix(".pdf")
            page.pdf(path=str(pdf_path), format="A4", print_background=True,
                     margin={"top": "16mm", "bottom": "16mm", "left": "14mm", "right": "14mm"})
            browser.close()
        html_path.unlink(missing_ok=True)                    # only kept when PDF rendering fails
        return pdf_path, f"PDF saved (Ctrl+click to open): {pdf_path.as_uri()}"
    except Exception as e:
        return None, f"PDF export failed ({type(e).__name__}: {str(e)[:120]}) — HTML saved: {html_path.as_uri()}"
