#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
snap=$(realpath "${1:?Pass a locally built Atlas snap file}")
(cd "$(dirname "$snap")" && sha256sum -c "$(basename "$snap").sha256")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
unsquashfs -no-progress -d "$work/root" "$snap" >/dev/null
snap pack --check-skeleton "$work/root"
if find "$work/root" \( -name AGENTS.md -o -name '.git' -o -name '*.sqlite*' -o -name '*.log' -o -name '.env*' -o -name decisions.json -o -name edits.json \) | grep -q .; then
    echo 'Unexpected private or runtime data in snap' >&2
    exit 1
fi
app=/snap/atlas-of-images/x1
runtime=$app/gnome-platform
export ATLAS_CHECK_ROOT=$work/root
xvfb-run -a bash -eu -c '
app=$1
runtime=$2
bwrap --die-with-parent --unshare-net --ro-bind /snap/core26/current / --tmpfs /snap \
 --ro-bind "$ATLAS_CHECK_ROOT" "$app" --ro-bind /snap/gnome-core26/current "$runtime" \
 --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
 --ro-bind "$XAUTHORITY" /tmp/test-auth --clearenv --setenv XAUTHORITY /tmp/test-auth --setenv DISPLAY "$DISPLAY" \
 --setenv PATH "$runtime/usr/bin:/usr/bin:/bin" --setenv LD_LIBRARY_PATH "$app/usr/lib/x86_64-linux-gnu:$runtime/usr/lib/x86_64-linux-gnu" \
 --setenv SNAP "$app" --setenv SNAP_DESKTOP_RUNTIME "$runtime" --setenv SNAP_NAME atlas-of-images \
 --setenv SNAP_USER_COMMON /tmp/common --setenv SNAP_USER_DATA /tmp/x1 --setenv HOME /tmp/x1 \
 --setenv XDG_DATA_DIRS "$runtime/usr/share" --setenv XDG_CURRENT_DESKTOP ubuntu:GNOME --setenv GSETTINGS_BACKEND memory \
 --setenv FONTCONFIG_PATH "$runtime/etc/fonts" --setenv FONTCONFIG_FILE "$runtime/etc/fonts/fonts.conf" \
 --setenv GI_TYPELIB_PATH "$runtime/usr/lib/x86_64-linux-gnu/girepository-1.0" \
 --setenv XLOCALEDIR "$app/usr/share/X11/locale" --setenv LANG C.UTF-8 -- /bin/sh -ec "$3"
' _ "$app" "$runtime" '
 mkdir -p "$HOME" "$SNAP_USER_COMMON"
 sed "/^exec /d" "$SNAP/bin/start" > /tmp/env
 . /tmp/env
 "$SNAP_DESKTOP_RUNTIME/usr/bin/python3" -P -u -
' < packaging/ubuntu/check_runtime.py
