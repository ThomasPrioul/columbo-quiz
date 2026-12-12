import argparse
import sys

from columbo.build import build
from columbo.corpus import extract
from columbo.media import sync_media


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Extraire, enrichir et compiler le quiz Columbo.")
    parser.add_argument("commande", choices=("extract", "media", "build"), nargs="?", default="build")
    parser.add_argument("--overwrite-fiches", action="store_true", help="Remplacer explicitement les fiches lors de l'extraction")
    args = parser.parse_args()
    command = args.commande
    if args.overwrite_fiches and command != "extract":
        parser.error("--overwrite-fiches s'utilise uniquement avec extract")
    if command == "extract":
        extract(overwrite=args.overwrite_fiches)
    elif command == "media":
        sync_media()
    else:
        build()


if __name__ == "__main__":
    main()
