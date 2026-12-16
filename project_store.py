"""Small, testable SQLite helpers for NUMBER ONE saved projects."""
import json
import re
from datetime import datetime
from urllib.parse import urlparse

from template_catalog import normalize_shape_layers, normalize_layer_order


_MEDIA_FIELDS = (
    "title",
    "media_type",
    "mime",
    "media_url",
    "preview_url",
    "page_url",
    "license_name",
    "license_url",
    "license_notice",
    "artist",
    "credit",
    "description",
    "attribution_required",
)


def _serialize_media_asset(media):
    """Validate and serialize source/license metadata without downloading media."""
    if media is None:
        return None
    if not isinstance(media, dict):
        raise ValueError("Media metadata must be an object.")

    media_type = str(media.get("media_type") or "").strip().lower()
    if media_type not in {"image", "video"}:
        raise ValueError("Media type must be image or video.")

    clean = {}
    for field in _MEDIA_FIELDS:
        value = media.get(field)
        if field == "attribution_required":
            if not isinstance(value, bool):
                raise ValueError("Media attribution_required must be a boolean.")
            clean[field] = value
        elif value is not None:
            clean[field] = str(value).strip()[:2048]

    for required in ("title", "media_url", "page_url", "license_name"):
        if not clean.get(required):
            raise ValueError(f"Media metadata is missing {required}.")

    clean["media_type"] = media_type
    if clean.get("attribution_required") is True and not clean.get("license_url"):
        raise ValueError("Media requiring attribution must include an official license URL.")

    allowed_hosts = {
        "media_url": {"upload.wikimedia.org"},
        "preview_url": {"upload.wikimedia.org", "thumb.wikimedia.org"},
        "page_url": {"commons.wikimedia.org"},
        "license_url": {"creativecommons.org"},
    }
    for field, hosts in allowed_hosts.items():
        value = clean.get(field)
        if not value:
            continue
        parsed = urlparse(value)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in hosts
            or parsed.port not in (None, 443)
            or parsed.username is not None
            or parsed.password is not None
            or not parsed.path
        ):
            raise ValueError("Media links must use approved HTTPS hosts.")

    payload = json.dumps(clean, ensure_ascii=False, separators=(",", ":"))
    if len(payload) > 12000:
        raise ValueError("Media metadata is too large to save.")
    return payload


_TEMPLATE_STRING_FIELDS = (
    "id", "category", "topic", "format", "style", "title",
    "description", "accent", "deep", "symbol", "source", "asset_type",
    "headline", "subtitle", "price", "call_to_action",
)
_TEMPLATE_PHOTO_FIELDS = (
    "title", "preview_url", "page_url", "artist",
    "license_name", "license_url", "license_notice", "attribution_required",
)
_TEMPLATE_LAYER_KEYS = (
    "headline", "subtitle", "price", "call_to_action", "symbol",
)
_TEMPLATE_POSITION_AXES = ("x", "y")
_TEMPLATE_IMAGE_LAYER_DEFAULTS = {
    "visible": True,
    "x": 6,
    "y": 24,
    "width": 40,
    "height": 57,
    "rotation": 0,
}
_TEMPLATE_IMAGE_LAYER_BOUNDS = {
    "x": (0, 100),
    "y": (0, 100),
    "width": (10, 80),
    "height": (10, 80),
    "rotation": (-180, 180),
}


def _serialize_template_photo(photo):
    """Keep only curated preview and license fields from a selected template."""
    if photo is None:
        return None
    if not isinstance(photo, dict):
        raise ValueError("Template photo metadata must be an object.")

    clean = {}
    for field in _TEMPLATE_PHOTO_FIELDS:
        value = photo.get(field)
        if field == "attribution_required":
            if not isinstance(value, bool):
                raise ValueError("Template photo attribution_required must be a boolean.")
            clean[field] = value
        elif value is not None:
            clean[field] = str(value).strip()[:2048]

    for required in ("title", "preview_url", "page_url", "artist", "license_name", "license_url"):
        if not clean.get(required):
            raise ValueError(f"Template photo metadata is missing {required}.")

    allowed_hosts = {
        "preview_url": {"upload.wikimedia.org", "thumb.wikimedia.org"},
        "page_url": {"commons.wikimedia.org"},
        "license_url": {"creativecommons.org"},
    }
    for field, hosts in allowed_hosts.items():
        parsed = urlparse(clean[field])
        if (
            parsed.scheme != "https"
            or parsed.hostname not in hosts
            or parsed.port not in (None, 443)
            or parsed.username
            or parsed.password
        ):
            raise ValueError("Template photo links must use approved HTTPS hosts.")

    return clean


def _serialize_template_metadata(template):
    """Validate and serialize the selected catalog entry and its photo license."""
    if template is None:
        return None
    if not isinstance(template, dict):
        raise ValueError("Template metadata must be an object.")

    clean = {}
    for field in _TEMPLATE_STRING_FIELDS:
        value = template.get(field)
        if value is not None:
            clean[field] = str(value).strip()[:2048]

    for required in ("id", "category", "topic", "format", "style", "title", "description"):
        if not clean.get(required):
            raise ValueError(f"Template metadata is missing {required}.")

    editable_limits = {
        "headline": 44,
        "subtitle": 70,
        "price": 28,
        "call_to_action": 28,
        "symbol": 8,
    }
    for field, limit in editable_limits.items():
        if field in clean:
            clean[field] = clean[field][:limit]

    for field in ("accent", "deep"):
        if field in clean and not re.fullmatch(r"#[0-9a-fA-F]{6}", clean[field]):
            raise ValueError(f"Template {field} must be a six-digit hex color.")

    layer_visibility = template.get("layer_visibility")
    if layer_visibility is not None:
        if not isinstance(layer_visibility, dict):
            raise ValueError("Template layer visibility must be an object.")
        clean_visibility = {}
        for layer_name in _TEMPLATE_LAYER_KEYS:
            visible = layer_visibility.get(layer_name, True)
            if not isinstance(visible, bool):
                raise ValueError(
                    f"Template layer visibility for {layer_name} must be boolean."
                )
            clean_visibility[layer_name] = visible
        clean["layer_visibility"] = clean_visibility

    layer_positions = template.get("layer_positions")
    if layer_positions is not None:
        if not isinstance(layer_positions, dict):
            raise ValueError("Template layer positions must be an object.")
        clean_positions = {}
        for layer_name, coordinates in layer_positions.items():
            if layer_name not in _TEMPLATE_LAYER_KEYS:
                raise ValueError(f"Unknown template layer position: {layer_name}.")
            if not isinstance(coordinates, dict):
                raise ValueError(
                    f"Template layer position for {layer_name} must be an object."
                )
            if set(coordinates) - set(_TEMPLATE_POSITION_AXES):
                raise ValueError(
                    f"Template layer position for {layer_name} has unsupported axes."
                )
            clean_coordinates = {}
            for axis in _TEMPLATE_POSITION_AXES:
                coordinate = coordinates.get(axis)
                if (
                    isinstance(coordinate, bool)
                    or not isinstance(coordinate, int)
                    or coordinate < 0
                    or coordinate > 100
                ):
                    raise ValueError(
                        f"Template layer position {axis} for {layer_name} must be an integer from 0 to 100."
                    )
                clean_coordinates[axis] = coordinate
            clean_positions[layer_name] = clean_coordinates
        clean["layer_positions"] = clean_positions

    image_layer = template.get("image_layer")
    if image_layer is not None:
        if not isinstance(image_layer, dict):
            raise ValueError("Template image layer must be an object.")
        if set(image_layer) - set(_TEMPLATE_IMAGE_LAYER_DEFAULTS):
            raise ValueError("Template image layer has unsupported fields.")

        clean_image_layer = {}
        visible = image_layer.get("visible", True)
        if not isinstance(visible, bool):
            raise ValueError("Template image layer visibility must be boolean.")
        clean_image_layer["visible"] = visible

        for field, (minimum, maximum) in _TEMPLATE_IMAGE_LAYER_BOUNDS.items():
            value = image_layer.get(field, _TEMPLATE_IMAGE_LAYER_DEFAULTS[field])
            if (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value < minimum
                or value > maximum
            ):
                raise ValueError(
                    f"Template image layer {field} must be an integer from {minimum} to {maximum}."
                )
            clean_image_layer[field] = value
        clean["image_layer"] = clean_image_layer

    shape_layers = template.get("shape_layers")
    if shape_layers is not None:
        clean["shape_layers"] = normalize_shape_layers(shape_layers)

    clean["layer_order"] = normalize_layer_order(template.get("layer_order"))

    if template.get("layout") is not None:
        try:
            layout = int(template["layout"])
        except (TypeError, ValueError):
            raise ValueError("Template layout must be an integer.") from None
        if layout < 0 or layout > 4:
            raise ValueError("Template layout is outside the supported range.")
        clean["layout"] = layout

    photo = _serialize_template_photo(template.get("photo_preview"))
    if photo is not None:
        clean["photo_preview"] = photo

    payload = json.dumps(clean, ensure_ascii=False, separators=(",", ":"))
    if len(payload) > 12000:
        raise ValueError("Template metadata is too large to save.")
    return payload


def format_media_attribution(media):
    """Build a reusable attribution block from saved media/license metadata."""
    if not isinstance(media, dict):
        return "بيانات الإسناد غير متاحة."

    author = str(
        media.get("artist") or media.get("credit") or media.get("title") or "غير مذكور"
    ).strip()
    license_name = str(media.get("license_name") or "ترخيص غير محدد").strip()
    source_url = str(media.get("page_url") or "غير متاح").strip()
    lines = [
        f"المؤلف: {author}",
        f"الترخيص: {license_name}",
        f"المصدر: {source_url}",
    ]

    license_url = str(media.get("license_url") or "").strip()
    if license_url:
        lines.append(f"رابط الترخيص: {license_url}")

    license_notice = str(media.get("license_notice") or "").strip()
    if license_notice:
        lines.append(f"ملاحظة الترخيص: {license_notice}")

    return "\n".join(lines)


def initialize_projects_table(connection):
    """Create the saved-projects table and safely migrate older local databases."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            title TEXT NOT NULL,
            template_id TEXT,
            prompt TEXT NOT NULL,
            created TEXT NOT NULL,
            media_json TEXT,
            template_json TEXT
        )
        """
    )

    # Existing installations may already have projects without media_json.
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(projects)").fetchall()
    }
    if "media_json" not in columns:
        connection.execute("ALTER TABLE projects ADD COLUMN media_json TEXT")
    if "template_json" not in columns:
        connection.execute("ALTER TABLE projects ADD COLUMN template_json TEXT")

    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_projects_username_id "
        "ON projects(username, id DESC)"
    )
    connection.commit()


def save_project(
    connection,
    username,
    title,
    prompt,
    template_id=None,
    created=None,
    media=None,
    template=None,
):
    """Save an advertising brief, selected catalog metadata, and optional media attribution."""
    safe_username = str(username or "").strip()
    safe_title = str(title or "").strip()
    safe_prompt = str(prompt or "").strip()

    if not safe_username:
        raise ValueError("A signed-in username is required.")
    if not safe_title or not safe_prompt:
        raise ValueError("Project title and prompt are required.")

    media_json = _serialize_media_asset(media)
    template_json = _serialize_template_metadata(template)
    metadata_template_id = str(template.get("id") or "").strip() if template else ""
    safe_template_id = str(template_id or metadata_template_id or "").strip() or None
    if metadata_template_id and safe_template_id != metadata_template_id:
        raise ValueError("Template ID does not match the saved template metadata.")

    cursor = connection.execute(
        """
        INSERT INTO projects
            (username, title, template_id, prompt, created, media_json, template_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            safe_username,
            safe_title,
            safe_template_id,
            safe_prompt,
            created or datetime.now().strftime("%Y-%m-%d %H:%M"),
            media_json,
            template_json,
        ),
    )
    connection.commit()
    return cursor.lastrowid


def list_projects(connection, username):
    """Return only the saved projects owned by the requested username."""
    safe_username = str(username or "").strip()
    if not safe_username:
        return []

    return connection.execute(
        """
        SELECT id, title, template_id, prompt, created, media_json, template_json
        FROM projects
        WHERE username = ?
        ORDER BY id DESC
        """,
        (safe_username,),
    ).fetchall()
