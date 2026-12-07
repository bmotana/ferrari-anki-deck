"""
main.py
-------
CLI entry point to scrape Ferrari road car models and output:
1. ferrari_anki.csv (flashcard deck with image front and model name + year)
2. ferrari_kaggle.csv (dataset with technical specs, production, engine, license)
"""

import argparse
import logging
import sys

from ferrari_scraper import (
    DEFAULT_IMAGE_QUALITY,
    DEFAULT_IMAGE_WIDTH,
    FerrariScraper,
)


def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )


def parse_args():
    parser = argparse.ArgumentParser(
        description="Scrape Ferrari road car models for Anki and Kaggle datasets."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of models to scrape (e.g. --limit 25).",
    )
    parser.add_argument(
        "--count-only",
        action="store_true",
        help="List available road models without scraping pages.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.25,
        help="Polite delay in seconds between Wikipedia requests (default: 0.25s).",
    )
    parser.add_argument(
        "--anki-out",
        type=str,
        default="ferrari_anki.csv",
        help="Output filepath for Anki deck CSV (default: ferrari_anki.csv).",
    )
    parser.add_argument(
        "--kaggle-out",
        type=str,
        default="ferrari_kaggle.csv",
        help="Output filepath for Kaggle dataset CSV (default: ferrari_kaggle.csv).",
    )
    parser.add_argument(
        "--apkg-out",
        type=str,
        default="ferrari.apkg",
        help=(
            "Output filepath for self-contained Anki package "
            "(default: ferrari.apkg; pass '' to skip)."
        ),
    )
    parser.add_argument(
        "--media-dir",
        type=str,
        default="anki_media",
        help=(
            "Directory to store downloaded/compressed Anki images "
            "(default: anki_media)."
        ),
    )
    parser.add_argument(
        "--image-width",
        type=int,
        default=DEFAULT_IMAGE_WIDTH,
        help=(
            f"Max image width in pixels for Anki photos "
            f"(default: {DEFAULT_IMAGE_WIDTH}; 0 keeps original width)."
        ),
    )
    parser.add_argument(
        "--image-quality",
        type=int,
        default=DEFAULT_IMAGE_QUALITY,
        help=(
            f"JPEG quality 1-95 for compressed Anki photos "
            f"(default: {DEFAULT_IMAGE_QUALITY}; lower = smaller/faster)."
        ),
    )
    parser.add_argument(
        "--remote-images",
        action="store_true",
        help=(
            "Keep remote Wikimedia URLs instead of downloading/compressing "
            "images locally."
        ),
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable verbose debug logging."
    )
    args = parser.parse_args()
    if not 1 <= args.image_quality <= 95:
        parser.error("--image-quality must be between 1 and 95")
    if args.image_width < 0:
        parser.error("--image-width must be 0 or greater")
    return args


def main():
    args = parse_args()
    setup_logging(args.verbose)

    image_width = args.image_width if args.image_width > 0 else None
    scraper = FerrariScraper(
        request_delay=args.delay,
        image_width=image_width,
        image_quality=args.image_quality,
    )

    if args.count_only:
        models = scraper.get_road_cars_list()
        print(f"\nFound {len(models)} production Ferrari road models:\n")
        for i, m in enumerate(models, start=1):
            year_info = f" ({m['list_year']})" if m["list_year"] else ""
            print(f"  {i:3d}. [{m['category']}] {m['name']}{year_info}")
        return 0

    print("=" * 60)
    print("       Ferrari Road Cars Dataset & Anki Deck Scraper        ")
    print("=" * 60)
    if args.limit:
        print(f"Mode: Test run limited to {args.limit} models")
    else:
        print("Mode: Full scrape of all production road models")
    print(f"Anki output:   {args.anki_out}")
    print(f"Kaggle output: {args.kaggle_out}")
    if args.remote_images:
        print("Images:        Remote URLs (--remote-images)")
    else:
        width_label = f"{image_width}px" if image_width else "original width"
        print(
            f"Images:        Local JPEG ({width_label}, "
            f"quality {args.image_quality}) -> {args.media_dir}"
        )
        if args.apkg_out:
            print(f"Anki package:  {args.apkg_out}")
    print("=" * 60)

    cars = scraper.scrape(limit=args.limit)

    use_local_images = not args.remote_images
    if use_local_images:
        scraper.download_images(cars, args.media_dir)

    # Save outputs
    scraper.save_anki_csv(cars, args.anki_out, use_local_images=use_local_images)
    scraper.save_kaggle_csv(cars, args.kaggle_out)
    if use_local_images and args.apkg_out:
        scraper.save_anki_apkg(cars, args.apkg_out, media_dir=args.media_dir)

    print("\n" + "=" * 60)
    print(f"Scraping successfully completed! Processed {len(cars)} models.")
    print(f"  1. Anki Deck saved to:   {args.anki_out}")
    print(f"  2. Kaggle Data saved to: {args.kaggle_out}")
    if use_local_images and args.apkg_out:
        print(f"  3. Anki Package saved:   {args.apkg_out}")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
