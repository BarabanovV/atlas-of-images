from pathlib import Path
import sys

from wallpaper_atlas.__main__ import main


if __name__ == "__main__":
    arguments = sys.argv[1:]
    if not arguments:
        launch_at_login = Path(sys.executable).stem.lower().endswith("startup")
        arguments = ["gui", "--startup"] if launch_at_login else ["gui"]
    raise SystemExit(main(arguments))
