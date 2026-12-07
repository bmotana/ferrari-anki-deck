import sys
import unittest
from unittest.mock import MagicMock, patch

from main import main, parse_args


class ParseArgsTests(unittest.TestCase):
    def test_parses_count_only_and_request_options(self):
        with patch.object(
            sys,
            "argv",
            [
                "main.py",
                "--count-only",
                "--limit",
                "5",
                "--delay",
                "0",
                "--anki-out",
                "anki.csv",
                "--kaggle-out",
                "kaggle.csv",
            ],
        ):
            args = parse_args()

        self.assertTrue(args.count_only)
        self.assertEqual(args.limit, 5)
        self.assertEqual(args.delay, 0)
        self.assertEqual(args.anki_out, "anki.csv")
        self.assertEqual(args.kaggle_out, "kaggle.csv")
        self.assertEqual(args.image_width, 800)
        self.assertEqual(args.image_quality, 80)
        self.assertFalse(args.remote_images)

    def test_parses_image_compression_and_apkg_options(self):
        with patch.object(
            sys,
            "argv",
            [
                "main.py",
                "--image-width",
                "640",
                "--image-quality",
                "65",
                "--media-dir",
                "custom_media",
                "--apkg-out",
                "custom.apkg",
                "--remote-images",
            ],
        ):
            args = parse_args()

        self.assertEqual(args.image_width, 640)
        self.assertEqual(args.image_quality, 65)
        self.assertEqual(args.media_dir, "custom_media")
        self.assertEqual(args.apkg_out, "custom.apkg")
        self.assertTrue(args.remote_images)

    def test_rejects_invalid_image_quality(self):
        for bad_quality in ("0", "100"):
            with patch.object(sys, "argv", ["main.py", "--image-quality", bad_quality]):
                with self.assertRaises(SystemExit):
                    parse_args()

    def test_rejects_negative_image_width(self):
        with patch.object(sys, "argv", ["main.py", "--image-width", "-1"]):
            with self.assertRaises(SystemExit):
                parse_args()


class MainFlowTests(unittest.TestCase):
    def test_main_downloads_images_and_writes_apkg_by_default(self):
        mock_scraper = MagicMock()
        mock_scraper.scrape.return_value = [
            {"name": "Ferrari 296", "years_produced": "2021"}
        ]

        with (
            patch.object(sys, "argv", ["main.py", "--limit", "1"]),
            patch("main.FerrariScraper", return_value=mock_scraper) as scraper_cls,
        ):
            rc = main()

        self.assertEqual(rc, 0)
        scraper_cls.assert_called_once_with(
            request_delay=0.25, image_width=800, image_quality=80
        )
        mock_scraper.scrape.assert_called_once_with(limit=1)
        mock_scraper.download_images.assert_called_once_with(
            mock_scraper.scrape.return_value, "anki_media"
        )
        mock_scraper.save_anki_csv.assert_called_once_with(
            mock_scraper.scrape.return_value, "ferrari_anki.csv", use_local_images=True
        )
        mock_scraper.save_kaggle_csv.assert_called_once_with(
            mock_scraper.scrape.return_value, "ferrari_kaggle.csv"
        )
        mock_scraper.save_anki_apkg.assert_called_once_with(
            mock_scraper.scrape.return_value, "ferrari.apkg", media_dir="anki_media"
        )

    def test_main_skips_download_and_apkg_with_remote_images(self):
        mock_scraper = MagicMock()
        mock_scraper.scrape.return_value = [
            {"name": "Ferrari 296", "years_produced": "2021"}
        ]

        with (
            patch.object(
                sys, "argv", ["main.py", "--remote-images", "--image-width", "0"]
            ),
            patch("main.FerrariScraper", return_value=mock_scraper) as scraper_cls,
        ):
            rc = main()

        self.assertEqual(rc, 0)
        scraper_cls.assert_called_once_with(
            request_delay=0.25, image_width=None, image_quality=80
        )
        mock_scraper.download_images.assert_not_called()
        mock_scraper.save_anki_csv.assert_called_once_with(
            mock_scraper.scrape.return_value, "ferrari_anki.csv", use_local_images=False
        )
        mock_scraper.save_anki_apkg.assert_not_called()


if __name__ == "__main__":
    unittest.main()
