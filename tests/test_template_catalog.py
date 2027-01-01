import unittest

from template_catalog import TEMPLATES, get_categories, get_catalog_summary, search_templates
from template_preview import render_template_preview
from template_editor import build_project, load_project, render_editable_svg, upsert_project


class TemplateCatalogTests(unittest.TestCase):
    def test_catalog_has_at_least_400_templates(self):
        self.assertGreaterEqual(len(TEMPLATES), 400)

    def test_template_ids_are_unique(self):
        ids = [item["id"] for item in TEMPLATES]
        self.assertEqual(len(ids), len(set(ids)))

    def test_every_template_has_required_metadata(self):
        required = {"id", "title", "category", "format", "tags", "preview_url", "status", "asset_type", "source_provider", "source_url", "license_status", "license_note"}
        for item in TEMPLATES:
            with self.subTest(template=item.get("id")):
                self.assertTrue(required.issubset(item))
                self.assertTrue(item["preview_url"].startswith("https://"))
                self.assertEqual(item["asset_type"], "preview_image")
                self.assertEqual(item["source_provider"], "Unsplash")
                self.assertTrue(item["source_url"].startswith("https://"))
                self.assertEqual(item["license_status"], "needs_manual_review")
                self.assertTrue(item["title"].strip())
                self.assertIn(item["category"], get_categories())

    def test_catalog_summary_reports_real_unique_preview_count(self):
        summary = get_catalog_summary()
        self.assertEqual(summary["total_templates"], len(TEMPLATES))
        self.assertEqual(summary["category_count"], len(get_categories()))
        self.assertEqual(summary["unique_preview_count"], len({item["preview_url"] for item in TEMPLATES}))
        self.assertEqual(summary["image_template_count"] + summary["video_template_count"], len(TEMPLATES))


    def test_local_previews_are_unique_and_do_not_require_remote_assets(self):
        samples = [render_template_preview(item) for item in TEMPLATES[:30]]
        self.assertEqual(len(samples), len(set(samples)))
        self.assertTrue(all("data:image/svg+xml;base64," in sample for sample in samples))
        self.assertTrue(all("images.unsplash.com" not in sample for sample in samples))

    def test_search_filters_by_category_and_keyword(self):
        results = search_templates("مبيعات المنتج", "منتجات")
        self.assertTrue(results)
        self.assertTrue(all(item["category"] == "منتجات" for item in results))
        self.assertTrue(all("مبيعات المنتج" in item["title"] for item in results))

    def test_search_returns_empty_for_unknown_keyword(self):
        self.assertEqual(search_templates("مصطلح غير موجود إطلاقًا"), [])


    def test_editable_svg_project_is_portable_and_escapes_user_text(self):
        template = {"id": "NO-001", "title": "قالب تجريبي", "category": "منتجات", "format": "منشور 4:5"}
        svg = render_editable_svg("NO-001", "<script>alert(1)</script>", "نص ثانوي", "#112233", "#abcdef")
        self.assertIn("&lt;script&gt;", svg)
        self.assertNotIn("<script>", svg)
        project = build_project(template, "مشروعي", "عنوان", "وصف", "#112233", "#abcdef")
        self.assertEqual(project["schema_version"], 1)
        self.assertEqual(project["template_id"], "NO-001")
        self.assertIn("<svg", project["design"]["svg"])
        self.assertEqual(project["design"]["background"], "#112233")

    def test_imported_project_is_validated_and_svg_is_regenerated(self):
        template = {"id": "NO-001", "title": "قالب تجريبي", "category": "منتجات", "format": "منشور 4:5"}
        original = build_project(template, "مشروع", "عنوان", "وصف", "#112233", "#abcdef")
        original["design"]["svg"] = '<svg><script>alert(1)</script></svg>'
        restored = load_project(original, [template])
        self.assertEqual(restored["template_id"], "NO-001")
        self.assertNotIn("<script>", restored["design"]["svg"])
        self.assertEqual(restored["design"]["background"], "#112233")

    def test_import_rejects_unknown_template_and_schema(self):
        with self.assertRaises(ValueError):
            load_project({"schema_version": 99}, [])
        with self.assertRaises(ValueError):
            load_project({"schema_version": 1, "template_id": "MISSING", "design": {}}, [])

    def test_saving_same_named_project_replaces_previous_version(self):
        template = {"id": "NO-001", "title": "قالب", "category": "منتجات", "format": "منشور"}
        first = build_project(template, "مشروعي", "قديم", "وصف", "#112233", "#abcdef")
        second = build_project(template, "مشروعي", "جديد", "وصف", "#112233", "#abcdef")
        projects = upsert_project([], first)
        projects = upsert_project(projects, second)
        self.assertEqual(len(projects), 1)
        self.assertEqual(projects[0]["design"]["headline"], "جديد")

    def test_saving_different_templates_keeps_both_projects(self):
        first_template = {"id": "NO-001", "title": "أ", "category": "منتجات", "format": "منشور"}
        second_template = {"id": "NO-002", "title": "ب", "category": "منتجات", "format": "منشور"}
        first = build_project(first_template, "مشروع", "أ", "", "#112233", "#abcdef")
        second = build_project(second_template, "مشروع", "ب", "", "#112233", "#abcdef")
        projects = upsert_project(upsert_project([], first), second)
        self.assertEqual(len(projects), 2)



if __name__ == "__main__":
    unittest.main()

