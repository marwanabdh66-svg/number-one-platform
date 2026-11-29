"""Validated pointer-drag updates for NUMBER ONE template layers."""
from __future__ import annotations

import math

from template_catalog import (
    DEFAULT_LAYER_POSITIONS,
    _LAYER_POSITION_BOUNDS,
    customize_template,
    normalize_image_layer,
    normalize_shape_layers,
)

_TEXT_LAYERS = frozenset(DEFAULT_LAYER_POSITIONS)
_SHAPE_LAYERS = frozenset(("rectangle", "circle", "line"))


def _finite_delta(value, axis: str) -> float:
    """Accept finite SVG-space deltas within the 900 x 600 design canvas."""
    maximum = 900 if axis == "x" else 600
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Drag delta {axis} must be numeric.")
    candidate = float(value)
    if not math.isfinite(candidate) or abs(candidate) > maximum:
        raise ValueError(f"Drag delta {axis} is outside the supported canvas.")
    return candidate


def _percent(value: float) -> int:
    return max(0, min(100, int(round(value))))


def _bounded_origin(x, y, width, height, rotation):
    """Keep a moved image/shape inside the canvas, accounting for rotation.

    Coordinates and dimensions are percentages of the 900 x 600 viewBox.
    For rotations whose bounding box cannot fit, fall back to the unrotated
    bounds rather than allowing the layer origin to escape the canvas.
    """
    angle = math.radians(rotation % 360)
    cosine = abs(math.cos(angle))
    sine = abs(math.sin(angle))
    half_width = (cosine * width + sine * height) / 2
    half_height = (sine * width + cosine * height) / 2

    min_x = math.ceil(half_width - width / 2)
    max_x = math.floor(100 - half_width - width / 2)
    min_y = math.ceil(half_height - height / 2)
    max_y = math.floor(100 - half_height - height / 2)

    if min_x > max_x:
        min_x, max_x = 0, max(0, 100 - width)
    if min_y > max_y:
        min_y, max_y = 0, max(0, 100 - height)

    safe_x = min(max(int(round(x)), min_x), max_x)
    safe_y = min(max(int(round(y)), min_y), max_y)
    return safe_x, safe_y


def apply_canvas_drag(template: dict, payload: dict) -> dict:
    """Apply a pointer drag to one editable layer and return a validated template.

    Pointer deltas are expressed in the SVG viewBox coordinate system (900 x 600).
    The returned data uses the existing percentage-based project schema.
    """
    if not isinstance(template, dict):
        raise ValueError("A template object is required.")
    if not isinstance(payload, dict):
        raise ValueError("A drag event object is required.")

    layer = payload.get("layer")
    if not isinstance(layer, str):
        raise ValueError("The dragged layer name is invalid.")
    if layer != "image" and layer not in _TEXT_LAYERS and layer not in _SHAPE_LAYERS:
        raise ValueError("The dragged layer is not editable.")

    dx = _finite_delta(payload.get("dx"), "x")
    dy = _finite_delta(payload.get("dy"), "y")

    if layer in _TEXT_LAYERS:
        normalized = customize_template(template)
        positions = {
            name: dict(position)
            for name, position in normalized["layer_positions"].items()
        }
        x_start, x_end = _LAYER_POSITION_BOUNDS[layer]["x"]
        y_start, y_end = _LAYER_POSITION_BOUNDS[layer]["y"]
        positions[layer]["x"] = _percent(
            positions[layer]["x"] + dx * 100 / (x_end - x_start)
        )
        positions[layer]["y"] = _percent(
            positions[layer]["y"] + dy * 100 / (y_end - y_start)
        )
        return customize_template(template, layer_positions=positions)

    if layer == "image":
        image_layer = normalize_image_layer(template.get("image_layer"))
        image_layer["x"], image_layer["y"] = _bounded_origin(
            image_layer["x"] + dx * 100 / 900,
            image_layer["y"] + dy * 100 / 600,
            image_layer["width"],
            image_layer["height"],
            image_layer["rotation"],
        )
        return customize_template(template, image_layer=image_layer)

    shape_layers = normalize_shape_layers(template.get("shape_layers"))
    shape = shape_layers[layer]
    shape["x"], shape["y"] = _bounded_origin(
        shape["x"] + dx * 100 / 900,
        shape["y"] + dy * 100 / 600,
        shape["width"],
        shape["height"],
        shape["rotation"],
    )
    return customize_template(template, shape_layers=shape_layers)
