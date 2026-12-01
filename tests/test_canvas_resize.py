import math
import unittest

from canvas_resize import apply_canvas_resize
from template_catalog import TEMPLATE_CATALOG, customize_template


class CanvasResizeTests(unittest.TestCase):
    def setUp(self):
        self.template = customize_template(TEMPLATE_CATALOG[0])

    def test_image_southeast_resize_updates_dimensions_without_moving_origin(self):
        resized = apply_canvas_resize(
            self.template,
            {"layer": "image", "anchor": "se", "dx": 90, "dy": 60},
        )
        image = resized["image_layer"]
        self.assertEqual((image["x"], image["y"]), (6, 24))
        self.assertEqual((image["width"], image["height"]), (50, 67))

    def test_image_northwest_resize_keeps_opposite_corner_anchored(self):
        resized = apply_canvas_resize(
            self.template,
            {"layer": "image", "anchor": "nw", "dx": -45, "dy": -30},
        )
        image = resized["image_layer"]
        self.assertEqual((image["x"], image["y"]), (1, 19))
        self.assertEqual((image["width"], image["height"]), (45, 62))
        self.assertEqual(image["x"] + image["width"], 46)
        self.assertEqual(image["y"] + image["height"], 81)

    def test_image_resize_respects_schema_and_canvas_maximums(self):
        resized = apply_canvas_resize(
            self.template,
            {"layer": "image", "anchor": "se", "dx": 900, "dy": 600},
        )
        image = resized["image_layer"]
        self.assertEqual((image["width"], image["height"]), (80, 76))
        self.assertLessEqual(image["x"] + image["width"], 100)
        self.assertLessEqual(image["y"] + image["height"], 100)

    def test_image_resize_respects_minimums_and_keeps_southeast_edge(self):
        resized = apply_canvas_resize(
            self.template,
            {"layer": "image", "anchor": "nw", "dx": 900, "dy": 600},
        )
        image = resized["image_layer"]
        self.assertEqual((image["x"], image["y"]), (36, 71))
        self.assertEqual((image["width"], image["height"]), (10, 10))

    def test_shape_resize_changes_only_selected_shape(self):
        resized = apply_canvas_resize(
            self.template,
            {"layer": "rectangle", "anchor": "se", "dx": 45, "dy": 30},
        )
        rectangle = resized["shape_layers"]["rectangle"]
        self.assertEqual((rectangle["width"], rectangle["height"]), (29, 23))
        self.assertEqual(
            resized["shape_layers"]["circle"],
            self.template["shape_layers"]["circle"],
        )

    def test_shape_resize_preserves_rotation_color_and_opacity(self):
        rotated = customize_template(
            self.template,
            shape_layers={
                "rectangle": {
                    "visible": True,
                    "x": 8,
                    "y": 12,
                    "width": 24,
                    "height": 18,
                    "color": "#AABBCC",
                    "stroke_width": 3,
                    "rotation": 35,
                    "opacity": 55,
                }
            },
        )
        resized = apply_canvas_resize(
            rotated,
            {"layer": "rectangle", "anchor": "se", "dx": 45, "dy": 30},
        )
        rectangle = resized["shape_layers"]["rectangle"]
        self.assertEqual(rectangle["rotation"], 35)
        self.assertEqual(rectangle["color"], "#AABBCC")
        self.assertEqual(rectangle["opacity"], 55)

    def test_line_can_be_resized_without_forcing_nonzero_height(self):
        resized = apply_canvas_resize(
            self.template,
            {"layer": "line", "anchor": "se", "dx": 90, "dy": 0},
        )
        line = resized["shape_layers"]["line"]
        self.assertEqual(line["width"], 38)
        self.assertEqual(line["height"], 0)

    def test_resize_rejects_unknown_layers_anchors_and_invalid_deltas(self):
        invalid_payloads = (
            {"layer": "headline", "anchor": "se", "dx": 1, "dy": 1},
            {"layer": ["image"], "anchor": "se", "dx": 1, "dy": 1},
            {"layer": "image", "anchor": "center", "dx": 1, "dy": 1},
            {"layer": "image", "anchor": "se", "dx": True, "dy": 1},
            {"layer": "image", "anchor": "se", "dx": math.nan, "dy": 1},
            {"layer": "image", "anchor": "se", "dx": 901, "dy": 1},
            {"layer": "image", "anchor": "se", "dx": 1, "dy": 601},
            {"layer": "image", "anchor": "se", "dx": 1},
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    apply_canvas_resize(self.template, payload)

    def test_resize_requires_template_and_payload_objects(self):
        with self.assertRaises(ValueError):
            apply_canvas_resize(None, {"layer": "image", "anchor": "se", "dx": 1, "dy": 1})
        with self.assertRaises(ValueError):
            apply_canvas_resize(self.template, None)


    def test_image_resize_can_preserve_aspect_ratio(self):
        resized = apply_canvas_resize(
            self.template,
            {
                "layer": "image",
                "anchor": "se",
                "dx": 90,
                "dy": 60,
                "preserve_aspect_ratio": True,
            },
        )
        image = resized["image_layer"]
        self.assertEqual((image["x"], image["y"]), (6, 24))
        self.assertEqual((image["width"], image["height"]), (50, 71))
        self.assertAlmostEqual(
            image["width"] / image["height"],
            40 / 57,
            delta=0.02,
        )

    def test_aspect_preserving_northwest_resize_keeps_opposite_corner(self):
        resized = apply_canvas_resize(
            self.template,
            {
                "layer": "image",
                "anchor": "nw",
                "dx": -45,
                "dy": -30,
                "preserve_aspect_ratio": True,
            },
        )
        image = resized["image_layer"]
        self.assertEqual((image["x"], image["y"]), (1, 17))
        self.assertEqual((image["width"], image["height"]), (45, 64))
        self.assertEqual(image["x"] + image["width"], 46)
        self.assertEqual(image["y"] + image["height"], 81)

    def test_aspect_preserving_image_resize_respects_canvas_and_schema_bounds(self):
        resized = apply_canvas_resize(
            self.template,
            {
                "layer": "image",
                "anchor": "se",
                "dx": 900,
                "dy": 600,
                "preserve_aspect_ratio": True,
            },
        )
        image = resized["image_layer"]
        self.assertLessEqual(image["width"], 80)
        self.assertLessEqual(image["height"], 80)
        self.assertLessEqual(image["x"] + image["width"], 100)
        self.assertLessEqual(image["y"] + image["height"], 100)

    def test_aspect_ratio_flag_must_be_boolean_and_is_image_only(self):
        invalid = (
            {
                "layer": "image", "anchor": "se", "dx": 1, "dy": 1,
                "preserve_aspect_ratio": "yes",
            },
            {
                "layer": "rectangle", "anchor": "se", "dx": 1, "dy": 1,
                "preserve_aspect_ratio": True,
            },
        )
        for payload in invalid:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    apply_canvas_resize(self.template, payload)


if __name__ == "__main__":
    unittest.main()
