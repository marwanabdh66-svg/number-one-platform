import unittest

from template_catalog import TEMPLATES, get_categories, search_templates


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

    def test_search_filters_by_category_and_keyword(self):
        results = search_templates("مبيعات المنتج", "منتجات")
        self.assertTrue(results)
        self.assertTrue(all(item["category"] == "منتجات" for item in results))
        self.assertTrue(all("مبيعات المنتج" in item["title"] for item in results))

    def test_search_returns_empty_for_unknown_keyword(self):
        self.assertEqual(search_templates("مصطلح غير موجود إطلاقًا"), [])


if __name__ == "__main__":
    unittest.main()
