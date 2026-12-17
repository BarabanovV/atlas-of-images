#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
. /etc/os-release
[[ "$ID" = ubuntu && "$VERSION_ID" = 26.04 && "$(dpkg --print-architecture)" = amd64 ]] ||
    { echo "Build on Ubuntu 26.04 amd64" >&2; exit 1; }
python=${PYTHON:-.venv/bin/python}
version=$("$python" -c 'from wallpaper_atlas import __version__; print(__version__)')
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
mkdir -p build/ubuntu dist
work=$(mktemp -d "$PWD/build/ubuntu/snap.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
root=$work/prime
mkdir -p "$root"/{meta/gui,bin,gpu-2604,gnome-platform/usr/lib/x86_64-linux-gnu/webkit2gtk-4.1,gnome-platform/usr/libexec/glycin-loaders,app/wallpaper_atlas/assets} "$work/debs"
(
    cd "$work/debs"
    apt-get download python3.14-tk libtcl8.6 libtk8.6 libxss1 libx11-6 libx11-data libxext6 \
        libxcb1 libxau6 libxdmcp6 libx11-xcb1 libxdamage1 libxfixes3 libwayland-client0 \
        libwayland-cursor0 libwayland-egl1 libxcb-shm0 python3-pil python3-pil.imagetk libimagequant0 libraqm0 \
        libxml2-16 libwayland-server0 libgbm1 libgl1 libegl1 libglvnd0 libglx0
    for package in *.deb; do
        dpkg-deb -x "$package" "$root"
    done
    apt-get download x11-xserver-utils
    dpkg-deb -x x11-xserver-utils_*.deb "$work/randr"
    install -m755 "$work/randr/usr/bin/xrandr" "$root/bin/"
    install -Dm644 "$work/randr/usr/share/doc/x11-xserver-utils/copyright" "$root/usr/share/doc/x11-xserver-utils/copyright"
    sha256sum *.deb > "$work/dependencies.sha256"
)
src=packaging/ubuntu
sed "s/@VERSION@/$version/" "$src/snap.yaml.in" > "$root/meta/snap.yaml"
install -m755 "$src"/{atlas,start} "$root/bin/"
sed 's|${SNAP}|/snap/atlas-of-images/current|g' "$src/atlas-of-images.desktop" > "$work/atlas-of-images.desktop"
desktop-file-validate "$work/atlas-of-images.desktop"
install -m644 "$src/atlas-of-images.desktop" "$root/meta/gui/"
install -m644 wallpaper_atlas/assets/atlas-icon.png "$root/meta/gui/icon.png"
install -m644 LICENSE PRIVACY.md "$root/app/"
mkdir -p "$root/app/wallpaper_atlas/assets/gallery"
install -m644 docs/design/prototype/{index.html,atlas.css,labels.js,native.js,atlas.js} "$root/app/wallpaper_atlas/assets/gallery/"
for file in wallpaper_atlas/*.py wallpaper_atlas/platforms/*.py wallpaper_atlas/platforms/ubuntu/*.py; do
    install -Dm644 "$file" "$root/app/$file"
done
"$python" - "$work" <<'PY'
from pathlib import Path
from sys import argv
from wallpaper_atlas import collection as c

directory = Path(argv[1])
c.refresh(directory, "2000-01-01.0")
snapshot = c.read(directory / "collection.json")
print("Verified Pages export", snapshot["data_version"], len(snapshot["records"]))
PY
install -m644 wallpaper_atlas/assets/atlas-icon.png "$work/collection.json" "$root/app/wallpaper_atlas/assets/"
snap pack --check-skeleton "$root"
snap pack "$root" "$work"
name=atlas-of-images_${version}_amd64.snap
install -m644 "$work/$name" "dist/$name"
install -m644 "$work/dependencies.sha256" "dist/$name.dependencies.sha256"
(cd dist && sha256sum "$name" > "$name.sha256")
