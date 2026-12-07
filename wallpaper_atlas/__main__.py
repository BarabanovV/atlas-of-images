import argparse
import json
from pathlib import Path
import sys

from PIL import Image

from . import APP_NAME
from .library import Library, data_directory
from .localization import LANGUAGES
from .sources import museum_images, space_images


def show(row, path: Path | None = None):
    card = dict(row)
    if path:
        card["local_file"] = str(path)
        with Image.open(path) as image:
            card["width"], card["height"] = image.size
    print(json.dumps(card, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} development CLI")
    parser.add_argument("--data-dir", type=Path, default=data_directory())
    commands = parser.add_subparsers(dest="command", required=True)
    refresh = commands.add_parser("refresh", help="Fetch metadata from the selected source")
    refresh.add_argument("source", choices=("cma", "apod"))
    refresh.add_argument("--query", default="landscape", help="Museum search")
    refresh.add_argument("--limit", type=int, choices=range(1, 41), default=12, metavar="1–40")
    commands.add_parser("list", help="List locally indexed images")
    commands.add_parser("current", help="Show the last selected image")
    next_command = commands.add_parser("next", help="Download and select an image")
    next_command.add_argument("--source", choices=("cma", "apod"))
    gui = commands.add_parser("gui", help="Open the desktop preview and controls")
    gui.add_argument("--language", choices=LANGUAGES)
    gui.add_argument("--image-id", type=int, help="Open an existing catalog image")
    gui.add_argument("--startup", action="store_true", help="Start hidden when a system tray is available")
    block = commands.add_parser("block", help="Exclude an image by its local ID")
    block.add_argument("image_id", type=int)
    args = parser.parse_args(argv)
    if args.command == "gui":
        from .desktop import run
        run(args.data_dir.resolve(), args.language, args.image_id, startup=args.startup)
        return 0
    library = Library(args.data_dir.resolve())
    try:
        if args.command == "refresh":
            records = (museum_images(args.query, args.limit) if args.source == "cma"
                       else space_images(args.limit))
            library.import_records(records)
            print(f"Indexed {len(records)} records from {args.source}")
        elif args.command == "list":
            for row in library.list_images():
                print(f"{row['id']}  {row['source']:5}  {row['title']}")
        elif args.command == "block":
            if not library.block(args.image_id):
                raise ValueError("Unknown image ID")
        elif args.command == "current":
            row = library.current()
            if row is None:
                raise ValueError("No current image. Run next first.")
            path = library.cache / f"{row['id']}.jpg"
            show(row, path if path.exists() else None)
        elif args.command == "next":
            row, path = library.prepare_next(args.source)
            library.select(row["id"])
            library.trim_cache()
            show(row, path)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        print(f"{APP_NAME}: {error}", file=sys.stderr)
        return 1
    finally:
        library.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
