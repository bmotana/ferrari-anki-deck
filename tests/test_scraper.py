import csv
import os
import tempfile
import unittest
import zipfile
from io import BytesIO
from unittest.mock import MagicMock, patch

from PIL import Image

from ferrari_scraper import (
    FerrariScraper,
    compress_image_bytes,
    slugify_filename,
)


def _make_test_png(width: int, height: int, mode: str = "RGB") -> bytes:
    color = (200, 20, 20, 128) if mode == "RGBA" else (200, 20, 20)
    img = Image.new(mode, (width, height), color)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class ImageCompressionTests(unittest.TestCase):
    def test_slugify_filename(self):
        self.assertEqual(slugify_filename("Ferrari 296 GTB"), "ferrari_296_gtb")
        self.assertEqual(slugify_filename("Ferrari 365 GTB/4"), "ferrari_365_gtb_4")
        self.assertEqual(slugify_filename("!!!"), "ferrari_car")

    def test_compress_downscales_wide_image_and_converts_rgba_to_jpeg(self):
        png_bytes = _make_test_png(1600, 1000, mode="RGBA")
        out_bytes = compress_image_bytes(png_bytes, max_width=800, quality=75)

        with Image.open(BytesIO(out_bytes)) as result:
            self.assertEqual(result.format, "JPEG")
            self.assertEqual(result.size, (800, 500))

    def test_compress_does_not_upscale_smaller_image(self):
        png_bytes = _make_test_png(400, 300, mode="RGB")
        out_bytes = compress_image_bytes(png_bytes, max_width=800, quality=80)

        with Image.open(BytesIO(out_bytes)) as result:
            self.assertEqual(result.size, (400, 300))

    def test_compress_rejects_invalid_quality(self):
        png_bytes = _make_test_png(100, 100, mode="RGB")
        with self.assertRaises(ValueError):
            compress_image_bytes(png_bytes, max_width=800, quality=0)
        with self.assertRaises(ValueError):
            compress_image_bytes(png_bytes, max_width=800, quality=96)


class ScraperMediaAndExportTests(unittest.TestCase):
    def test_get_image_info_requests_thumbnail_width(self):
        scraper = FerrariScraper(request_delay=0, image_width=640)
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "query": {
                "pages": {
                    "1": {
                        "imageinfo": [
                            {
                                "url": "https://upload.wikimedia.org/orig.jpg",
                                "thumburl": "https://upload.wikimedia.org/640px-orig.jpg",
                                "extmetadata": {
                                    "LicenseShortName": {"value": "CC BY 4.0"},
                                    "Artist": {"value": "<span>Photographer</span>"},
                                },
                            }
                        ]
                    }
                }
            }
        }
        with patch.object(scraper.session, "get", return_value=mock_resp) as mock_get:
            info = scraper.get_image_info("Test.jpg", thumb_width=640)

        self.assertEqual(
            info["direct_image_url"], "https://upload.wikimedia.org/orig.jpg"
        )
        self.assertEqual(
            info["thumb_url"], "https://upload.wikimedia.org/640px-orig.jpg"
        )
        self.assertEqual(info["license"], "CC BY 4.0")
        self.assertEqual(info["artist"], "Photographer")
        self.assertEqual(mock_get.call_args.kwargs["params"]["iiurlwidth"], 640)

    def test_download_images_csv_and_apkg_export(self):
        raw_png = _make_test_png(1200, 800, mode="RGB")
        scraper = FerrariScraper(request_delay=0, image_width=600, image_quality=75)

        cars = [
            {
                "name": "Ferrari 296",
                "years_produced": "2021",
                "image_url": "https://example.com/296.jpg",
                "download_image_url": "https://example.com/296_thumb.jpg",
            },
            {
                "name": "Ferrari 296",
                "years_produced": "2022",
                "image_url": "https://example.com/296b.jpg",
                "download_image_url": "https://example.com/296b_thumb.jpg",
            },
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            media_dir = os.path.join(tmpdir, "media")
            csv_path = os.path.join(tmpdir, "anki.csv")
            remote_csv_path = os.path.join(tmpdir, "anki_remote.csv")
            apkg_path = os.path.join(tmpdir, "ferrari.apkg")

            with patch.object(scraper, "_fetch_image_bytes", return_value=raw_png):
                scraper.download_images(cars, media_dir)

            self.assertEqual(cars[0]["local_image"], "ferrari_296.jpg")
            self.assertEqual(cars[1]["local_image"], "ferrari_296_2.jpg")
            self.assertTrue(os.path.isfile(os.path.join(media_dir, "ferrari_296.jpg")))

            scraper.save_anki_csv(cars, csv_path, use_local_images=True)
            with open(csv_path, encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(
                rows[1], ['<img src="ferrari_296.jpg">', "Ferrari 296 (2021)"]
            )
            self.assertEqual(
                rows[2], ['<img src="ferrari_296_2.jpg">', "Ferrari 296 (2022)"]
            )

            scraper.save_anki_csv(cars, remote_csv_path, use_local_images=False)
            with open(remote_csv_path, encoding="utf-8-sig", newline="") as f:
                remote_rows = list(csv.reader(f))
            self.assertEqual(
                remote_rows[1],
                ['<img src="https://example.com/296.jpg">', "Ferrari 296 (2021)"],
            )

            scraper.save_anki_apkg(cars, apkg_path, media_dir=media_dir)
            self.assertTrue(os.path.isfile(apkg_path))
            with zipfile.ZipFile(apkg_path) as zf:
                media_map = zf.read("media").decode("utf-8")
                self.assertIn("ferrari_296.jpg", media_map)
                self.assertIn("ferrari_296_2.jpg", media_map)

            kaggle_path = os.path.join(tmpdir, "kaggle.csv")
            scraper.save_kaggle_csv(cars, kaggle_path)
            with open(kaggle_path, encoding="utf-8-sig", newline="") as f:
                kaggle_rows = list(csv.DictReader(f))
            self.assertEqual(kaggle_rows[0]["image_url"], "https://example.com/296.jpg")

    def test_download_images_falls_back_to_canonical_url(self):
        raw_png = _make_test_png(400, 300, mode="RGB")
        scraper = FerrariScraper(request_delay=0, image_width=800, image_quality=75)
        cars = [
            {
                "name": "Ferrari Enzo",
                "years_produced": "2002-2004",
                "image_url": "https://example.com/enzo_orig.jpg",
                "download_image_url": "https://example.com/enzo_thumb.jpg",
            }
        ]

        def fake_fetch(url: str) -> bytes:
            if "thumb" in url:
                raise RuntimeError("thumb failed")
            return raw_png

        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(scraper, "_fetch_image_bytes", side_effect=fake_fetch):
                scraper.download_images(cars, tmpdir)

            self.assertEqual(cars[0]["local_image"], "ferrari_enzo.jpg")
            self.assertTrue(os.path.isfile(os.path.join(tmpdir, "ferrari_enzo.jpg")))


if __name__ == "__main__":
    unittest.main()
