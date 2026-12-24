"""Generate lightweight, original SVG preview cards for NUMBER ONE templates.

These are locally generated illustrations, not stock photographs or editable designs.
"""
import base64
import hashlib
import html


_PALETTES = [
    ("#14213d", "#fca311", "#e5e5e5"),
    ("#1b263b", "#e0aaff", "#f8f9fa"),
    ("#283618", "#dda15e", "#fefae0"),
    ("#3c1642", "#f7b2bd", "#fff0f3"),
    ("#003049", "#fcbf49", "#eae2b7"),
    ("#22223b", "#c9ada7", "#f2e9e4"),
]


def render_template_preview(item):
    """Return a compact HTML img element containing a unique local SVG preview."""
    template_id = str(item.get("id", "NO"))
    title = html.escape(str(item.get("title", "قالب NUMBER ONE"))[:52])
    category = html.escape(str(item.get("category", "تصميم"))[:32])
    fmt = html.escape(str(item.get("format", "تصميم"))[:18])
    digest = hashlib.sha256(template_id.encode("utf-8")).digest()
    bg, accent, foreground = _PALETTES[digest[0] % len(_PALETTES)]
    shape = digest[1] % 3
    if shape == 0:
        artwork = '<circle cx="300" cy="150" r="82" fill="' + accent + '" opacity=".92"/>'
    elif shape == 1:
        artwork = '<rect x="220" y="72" width="160" height="160" rx="28" fill="' + accent + '" transform="rotate(12 300 152)"/>'
    else:
        artwork = '<path d="M210 225 L300 65 L390 225 Z" fill="' + accent + '"/>'
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="360" viewBox="0 0 600 360">'
        f'<rect width="600" height="360" rx="26" fill="{bg}"/>'
        f'<path d="M0 285 Q160 230 310 300 T600 270 V360 H0Z" fill="{accent}" opacity=".16"/>'
        f'{artwork}'
        f'<rect x="28" y="26" width="544" height="308" rx="20" fill="none" stroke="{foreground}" stroke-opacity=".22"/>'
        f'<text x="44" y="48" fill="{foreground}" font-size="13" font-family="Arial,sans-serif" opacity=".8">NUMBER ONE · {category}</text>'
        f'<text x="44" y="292" fill="{foreground}" font-size="23" font-weight="700" font-family="Arial,sans-serif">{title}</text>'
        f'<text x="44" y="320" fill="{accent}" font-size="14" font-family="Arial,sans-serif">{template_id} · {fmt}</text>'
        '</svg>'
    )
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return (
        '<img alt="معاينة أصلية للقالب ' + html.escape(template_id) + '" '
        'style="width:100%;height:auto;display:block;border-radius:12px" '
        'src="data:image/svg+xml;base64,' + encoded + '"/>'
    )
