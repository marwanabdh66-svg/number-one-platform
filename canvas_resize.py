"""Validated corner-resize updates for NUMBER ONE image and shape layers."""
from __future__ import annotations

from canvas_drag import _finite_delta
from template_catalog import (
    _IMAGE_LAYER_BOUNDS,
    _SHAPE_LAYER_BOUNDS,
    customize_template,
    normalize_image_layer,
    normalize_shape_layers,
)

_RESIZABLE_SHAPES = frozenset(_SHAPE_LAYER_BOUNDS)
_VALID_ANCHORS = frozenset({"nw", "ne", "sw", "se"})


def _clamp(value: int, minimum: int, maximum: int) -> int:
    """Clamp an integer while keeping a valid non-empty interval."""
    upper = max(minimum, maximum)
    return min(max(value, minimum), upper)


def _resize_axis(origin, size, delta_percent, direction, bounds):
    """Resize one percentage-based axis while keeping the opposite edge anchored."""
    minimum, maximum = bounds
    grows_from_end = direction in {"e", "s"}
    proposed = size + (delta_percent if grows_from_end else -delta_percent)

    if grows_from_end:
        available = 100 - origin
        safe_maximum = min(maximum, max(minimum, available))
        new_size = _clamp(int(round(proposed)), minimum, safe_maximum)
        new_origin = origin
    else:
        fixed_edge = min(100, origin + size)
        safe_maximum = min(maximum, max(minimum, fixed_edge))
        new_size = _clamp(int(round(proposed)), minimum, safe_maximum)
        new_origin = fixed_edge - new_size

    new_origin = _clamp(new_origin, 0, 100 - new_size)
    return new_origin, new_size



def _resize_image_preserving_aspect(settings, delta_x, delta_y, anchor, bounds):
    """Resize a raster image uniformly while keeping the opposite corner fixed."""
    x, y = settings["x"], settings["y"]
    width, height = settings["width"], settings["height"]
    grow_width = anchor[1] == "e"
    grow_height = anchor[0] == "s"

    proposed_width = width + (delta_x if grow_width else -delta_x)
    proposed_height = height + (delta_y if grow_height else -delta_y)
    scale_x = proposed_width / width
    scale_y = proposed_height / height
    scale = (
        scale_x
        if abs(scale_x - 1) >= abs(scale_y - 1)
        else scale_y
    )

    min_width, max_width = bounds["width"]
    min_height, max_height = bounds["height"]
    available_width = 100 - x if grow_width else x + width
    available_height = 100 - y if grow_height else y + height
    minimum_scale = max(min_width / width, min_height / height)
    maximum_scale = min(
        max_width / width,
        max_height / height,
        available_width / width,
        available_height / height,
    )
    if maximum_scale < minimum_scale:
        raise ValueError("The image cannot be resized within the canvas bounds.")

    scale = min(max(scale, minimum_scale), maximum_scale)
    new_width = int(round(width * scale))
    new_height = int(round(height * scale))
    new_width = _clamp(
        new_width, min_width, min(max_width, available_width)
    )
    new_height = _clamp(
        new_height, min_height, min(max_height, available_height)
    )

    new_x = x if grow_width else x + width - new_width
    new_y = y if grow_height else y + height - new_height
    new_x = _clamp(new_x, 0, 100 - new_width)
    new_y = _clamp(new_y, 0, 100 - new_height)
    settings.update({
        "x": new_x,
        "y": new_y,
        "width": new_width,
        "height": new_height,
    })
    return settings


def apply_canvas_resize(template: dict, payload: dict) -> dict:
    """Apply a validated corner resize to an image or geometric layer.

    Pointer deltas use the SVG viewBox coordinate system (900 x 600). The
    anchor is one of nw/ne/sw/se; the opposite corner remains fixed whenever
    the canvas bounds allow it. Dimensions and positions remain percentages.
    """
    if not isinstance(template, dict):
        raise ValueError("A template object is required.")
    if not isinstance(payload, dict):
        raise ValueError("A resize event object is required.")

    layer = payload.get("layer")
    if not isinstance(layer, str) or (
        layer != "image" and layer not in _RESIZABLE_SHAPES
    ):
        raise ValueError("The resized layer is not a supported image or shape.")

    anchor = payload.get("anchor")
    if not isinstance(anchor, str) or anchor not in _VALID_ANCHORS:
        raise ValueError("Resize anchor must be nw, ne, sw, or se.")

    dx = _finite_delta(payload.get("dx"), "x")
    dy = _finite_delta(payload.get("dy"), "y")
    delta_x = dx * 100 / 900
    delta_y = dy * 100 / 600
    preserve_aspect_ratio = payload.get("preserve_aspect_ratio", False)
    if not isinstance(preserve_aspect_ratio, bool):
        raise ValueError("Image aspect-ratio preference must be boolean.")
    if preserve_aspect_ratio and layer != "image":
        raise ValueError("Aspect-ratio preservation is available for images only.")

    if layer == "image":
        settings = normalize_image_layer(template.get("image_layer"))
        bounds = _IMAGE_LAYER_BOUNDS
        if preserve_aspect_ratio:
            settings = _resize_image_preserving_aspect(
                settings, delta_x, delta_y, anchor, bounds
            )
        else:
            x, width = _resize_axis(
                settings["x"], settings["width"], delta_x, anchor[1],
                bounds["width"],
            )
            y, height = _resize_axis(
                settings["y"], settings["height"], delta_y, anchor[0],
                bounds["height"],
            )
            settings.update({"x": x, "y": y, "width": width, "height": height})
        return customize_template(template, image_layer=settings)

    all_shapes = normalize_shape_layers(template.get("shape_layers"))
    settings = all_shapes[layer]
    bounds = _SHAPE_LAYER_BOUNDS[layer]
    x, width = _resize_axis(
        settings["x"], settings["width"], delta_x, anchor[1],
        bounds["width"],
    )
    y, height = _resize_axis(
        settings["y"], settings["height"], delta_y, anchor[0],
        bounds["height"],
    )
    settings.update({"x": x, "y": y, "width": width, "height": height})
    all_shapes[layer] = settings
    return customize_template(template, shape_layers=all_shapes)
