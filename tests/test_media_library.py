import unittest

from media_library import normalize_media_pages


class MediaLibraryNormalizationTests(unittest.TestCase):
    def make_page(
        self,
        mime="image/jpeg",
        license_name="CC BY 4.0",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        artist="<a>Creator</a>",
    ):
        return {
            "title": "File:Sample media.jpg",
            "imageinfo": [{
                "url": "https://upload.wikimedia.org/sample-media",
                "thumburl": "https://upload.wikimedia.org/sample-thumb",
                "descriptionurl": "https://commons.wikimedia.org/wiki/File:Sample_media.jpg",
                "mime": mime,
                "extmetadata": {
                    "LicenseShortName": {"value": license_name},
                    "LicenseUrl": {"value": license_url},
                    "Artist": {"value": artist},
                    "Credit": {"value": "Test credit"},
                },
            }],
        }

    def test_cc_by_image_is_returned_with_attribution(self):
        results = normalize_media_pages([self.make_page()], "image")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Sample media.jpg")
        self.assertEqual(results[0]["artist"], "Creator")
        self.assertTrue(results[0]["attribution_required"])
        self.assertEqual(
            results[0]["page_url"],
            "https://commons.wikimedia.org/wiki/File:Sample_media.jpg",
        )

    def test_long_creative_commons_attribution_label_requires_attribution(self):
        page = self.make_page(
            license_name="Creative Commons Attribution 4.0 International",
            license_url="https://creativecommons.org/licenses/by/4.0/",
        )
        results = normalize_media_pages([page], "image")
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0]["attribution_required"])

    def test_cc_by_sa_requires_attribution(self):
        page = self.make_page(
            license_name="CC BY-SA 4.0",
            license_url="https://creativecommons.org/licenses/by-sa/4.0/",
        )
        results = normalize_media_pages([page], "image")
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0]["attribution_required"])
        self.assertIn("المشاركة بالمثل", results[0]["license_notice"])

    def test_cc_by_label_without_canonical_license_url_is_excluded(self):
        page = self.make_page(license_name="CC BY 4.0", license_url="")
        self.assertEqual(normalize_media_pages([page], "image"), [])

    def test_cc_by_sa_label_without_canonical_license_url_is_excluded(self):
        page = self.make_page(license_name="CC BY-SA 4.0", license_url="")
        self.assertEqual(normalize_media_pages([page], "image"), [])

    def test_noncommercial_and_no_derivatives_are_excluded(self):
        noncommercial = self.make_page(
            license_name="CC BY-NC 4.0",
            license_url="https://creativecommons.org/licenses/by-nc/4.0/",
        )
        no_derivatives = self.make_page(
            license_name="CC BY-ND 4.0",
            license_url="https://creativecommons.org/licenses/by-nd/4.0/",
        )
        self.assertEqual(
            normalize_media_pages([noncommercial, no_derivatives], "image"),
            [],
        )

    def test_restrictions_override_an_otherwise_allowed_license(self):
        restricted = self.make_page()
        restricted["imageinfo"][0]["extmetadata"]["Restrictions"] = {
            "value": "Non-commercial use only"
        }
        self.assertEqual(normalize_media_pages([restricted], "image"), [])

    def test_unknown_license_is_excluded(self):
        page = self.make_page(license_name="Unknown", license_url="")
        self.assertEqual(normalize_media_pages([page], "image"), [])

    def test_video_results_keep_direct_video_and_preview_urls(self):
        page = self.make_page(
            mime="video/webm",
            license_name="CC0",
            license_url="https://creativecommons.org/publicdomain/zero/1.0/",
        )
        results = normalize_media_pages([page], "video")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["mime"], "video/webm")
        self.assertFalse(results[0]["attribution_required"])
        self.assertEqual(
            results[0]["media_url"],
            "https://upload.wikimedia.org/sample-media",
        )
        self.assertEqual(
            results[0]["preview_url"],
            "https://upload.wikimedia.org/sample-thumb",
        )

    def test_video_with_noncommercial_or_no_derivatives_license_is_excluded(self):
        noncommercial = self.make_page(
            mime="video/webm",
            license_name="CC BY-NC 4.0",
            license_url="https://creativecommons.org/licenses/by-nc/4.0/",
        )
        no_derivatives = self.make_page(
            mime="video/webm",
            license_name="CC BY-ND 4.0",
            license_url="https://creativecommons.org/licenses/by-nd/4.0/",
        )
        self.assertEqual(
            normalize_media_pages([noncommercial, no_derivatives], "video"),
            [],
        )

    def test_wrong_media_type_is_excluded(self):
        self.assertEqual(
            normalize_media_pages([self.make_page()], "video"),
            [],
        )

    def test_non_wikimedia_or_insecure_asset_urls_are_excluded(self):
        invalid_urls = [
            ("url", "https://example.com/photo.jpg"),
            ("thumburl", "http://upload.wikimedia.org/photo.jpg"),
            ("descriptionurl", "https://commons.wikimedia.org.attacker.example/file"),
            ("LicenseUrl", "https://creativecommons.org.attacker.example/licenses/by/4.0/"),
            ("url", "https://user@upload.wikimedia.org/photo.jpg"),
            ("url", "https://upload.wikimedia.org:444/photo.jpg"),
        ]

        for field, bad_url in invalid_urls:
            with self.subTest(field=field, url=bad_url):
                page = self.make_page()
                if field == "LicenseUrl":
                    page["imageinfo"][0]["extmetadata"][field] = {"value": bad_url}
                else:
                    page["imageinfo"][0][field] = bad_url

                self.assertEqual(normalize_media_pages([page], "image"), [])


if __name__ == "__main__":
    unittest.main()
