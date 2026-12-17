"""Point matplotlib SVG text at the blog's font stack.

With svg.fonttype = "none" matplotlib keeps text as <text> but names only the
font it rendered with (DejaVu Sans), so any viewer without it falls back to a
serif. Rewrite that to the site's --font-sans stack (spelled out, since an SVG
loaded via <img> can't see the page's CSS variables).
"""

import re
from pathlib import Path

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, Roboto, sans-serif"


def fix_fonts(path):
    p = Path(path)
    s = p.read_text()
    s = re.sub(r"font-family:\s*'?DejaVu Sans'?", f"font-family:{FONT_SANS}", s)
    s = re.sub(r"font:([^;\"]*?)'?DejaVu Sans'?", rf"font:\1{FONT_SANS}", s)
    p.write_text(s)
