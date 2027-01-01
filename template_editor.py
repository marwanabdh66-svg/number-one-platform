"""Lightweight editable SVG template projects for NUMBER ONE."""
import base64
import html
import json
import re


_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _color(value, fallback):
    value = str(value or "")
    return value if _COLOR_RE.fullmatch(value) else fallback


def render_editable_svg(template_id, headline, subtitle, background="#14213d", accent="#fca311"):
    """Render user-editable text and colors as a standalone SVG document."""
    bg = _color(background, "#14213d")
    fg = _color(accent, "#fca311")
    safe_id = html.escape(str(template_id)[:40])
    safe_headline = html.escape(str(headline)[:90])
    safe_subtitle = html.escape(str(subtitle)[:140])
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1350" viewBox="0 0 1080 1350">'
        f'<rect width="1080" height="1350" fill="{bg}"/>'
        f'<circle cx="850" cy="250" r="210" fill="{fg}" opacity=".16"/>'
        f'<path d="M0 1030 Q300 900 600 1050 T1080 980 V1350 H0Z" fill="{fg}" opacity=".18"/>'
        f'<rect x="54" y="54" width="972" height="1242" rx="42" fill="none" stroke="{fg}" stroke-width="5" opacity=".8"/>'
        f'<text x="960" y="170" text-anchor="end" direction="rtl" fill="{fg}" font-size="30" font-family="Arial,sans-serif">NUMBER ONE · {safe_id}</text>'
        f'<text x="960" y="690" text-anchor="end" direction="rtl" fill="#ffffff" font-size="76" font-weight="700" font-family="Arial,sans-serif">{safe_headline}</text>'
        f'<text x="960" y="780" text-anchor="end" direction="rtl" fill="#ffffff" opacity=".88" font-size="42" font-family="Arial,sans-serif">{safe_subtitle}</text>'
        f'<rect x="660" y="900" width="300" height="12" rx="6" fill="{fg}"/>'
        '</svg>'
    )


def preview_html(svg):
    """Return a self-contained preview with no remote asset dependency."""
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return '<img alt="معاينة التصميم القابل للتعديل" style="width:100%;height:auto;border-radius:14px;display:block" src="data:image/svg+xml;base64,' + encoded + '"/>'


def build_project(template, project_name, headline, subtitle, background, accent):
    """Build a portable, versioned project document that can be downloaded as JSON."""
    svg = render_editable_svg(template.get("id"), headline, subtitle, background, accent)
    return {
        "schema_version": 1,
        "template_id": str(template.get("id", "")),
        "template_title": str(template.get("title", "")),
        "project_name": str(project_name).strip()[:120],
        "category": str(template.get("category", "")),
        "format": str(template.get("format", "")),
        "design": {
            "headline": str(headline)[:90],
            "subtitle": str(subtitle)[:140],
            "background": _color(background, "#14213d"),
            "accent": _color(accent, "#fca311"),
            "svg": svg,
        },
    }



def upsert_project(projects, project):
    """Replace a same-name project for the same template instead of duplicating it."""
    if not isinstance(projects, list) or not isinstance(project, dict):
        raise ValueError("بيانات قائمة المشاريع غير صالحة.")
    project_key = (
        str(project.get("template_id", "")),
        str(project.get("project_name", "")).strip().casefold(),
    )
    if not all(project_key):
        raise ValueError("اسم المشروع ومعرّف القالب مطلوبان.")
    updated = []
    for existing in projects:
        if not isinstance(existing, dict):
            continue
        existing_key = (
            str(existing.get("template_id", "")),
            str(existing.get("project_name", "")).strip().casefold(),
        )
        if existing_key != project_key:
            updated.append(existing)
    updated.append(project)
    return updated

def load_project(payload, templates):
    """Validate a downloaded project and rebuild its SVG from trusted fields."""
    try:
        data = json.loads(payload) if isinstance(payload, (str, bytes, bytearray)) else payload
    except (TypeError, ValueError) as exc:
        raise ValueError("ملف المشروع ليس JSON صالحًا.") from exc
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("إصدار ملف المشروع غير مدعوم.")
    template_id = str(data.get("template_id", ""))
    template = next((item for item in templates if item.get("id") == template_id), None)
    if template is None:
        raise ValueError("القالب المرتبط بالمشروع غير موجود في المكتبة.")
    design = data.get("design")
    if not isinstance(design, dict):
        raise ValueError("بيانات التصميم غير مكتملة.")
    return build_project(
        template,
        data.get("project_name", template.get("title", "مشروع مستورد")),
        design.get("headline", template.get("title", "")),
        design.get("subtitle", ""),
        design.get("background", "#14213d"),
        design.get("accent", "#fca311"),
    )
