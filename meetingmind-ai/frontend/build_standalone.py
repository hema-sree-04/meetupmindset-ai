"""Bundle Vite production dist/ output into a single self-contained index.html.

Allows opening index.html directly via file:// (talking to FastAPI at
http://127.0.0.1:8000) or serving it from any static host.
"""
from __future__ import annotations

import re
from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parent
DIST_DIR = FRONTEND_DIR / "dist"
PROJECT_ROOT = FRONTEND_DIR.parent
WORKSPACE_ROOT = PROJECT_ROOT.parent


def build_standalone() -> None:
    html_path = DIST_DIR / "index.html"
    if not html_path.is_file():
        raise FileNotFoundError(f"Missing {html_path}. Run `npm run build` first.")

    html = html_path.read_text(encoding="utf-8")

    # Inline stylesheet(s)
    def replace_css(match: re.Match[str]) -> str:
        href = match.group(1).lstrip("/")
        css_file = DIST_DIR / href
        if css_file.is_file():
            css = css_file.read_text(encoding="utf-8")
            return f"<style>\n{css}\n</style>"
        return match.group(0)

    html = re.sub(
        r'<link\s+rel="stylesheet"\s+(?:crossorigin\s+)?href="([^"]+)"\s*/?>',
        replace_css,
        html,
    )

    # Extract and inline JS module script(s) safely after #root
    scripts: list[str] = []

    def strip_js(match: re.Match[str]) -> str:
        src = match.group(1).lstrip("/")
        js_file = DIST_DIR / src
        if js_file.is_file():
            js = js_file.read_text(encoding="utf-8")
            # Prevent premature closing of inline <script> tag
            js = js.replace("</script", "<\\/script")
            scripts.append(f'<script type="module">\n{js}\n</script>')
            return ""
        return match.group(0)

    html = re.sub(
        r'<script\s+type="module"\s+(?:crossorigin\s+)?src="([^"]+)"\s*></script>',
        strip_js,
        html,
    )

    if scripts:
        injection = "\n    ".join(scripts)
        html = html.replace("</body>", f"    {injection}\n  </body>")

    # Write to workspace root index.html (easy to find & double-click!)
    out_root = WORKSPACE_ROOT / "index.html"
    out_root.write_text(html, encoding="utf-8")
    print(f"[OK] Wrote standalone {out_root} ({out_root.stat().st_size:,} bytes)")

    # Also write inside meetingmind-ai/index.html for portability
    out_proj = PROJECT_ROOT / "index.html"
    out_proj.write_text(html, encoding="utf-8")
    print(f"[OK] Wrote standalone {out_proj} ({out_proj.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_standalone()
