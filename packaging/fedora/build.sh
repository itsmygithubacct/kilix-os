#!/bin/bash
# Build the Fedora 45 packages from the source packages of a kilix-os release,
# so both systems run the same code. Needs Docker and the network.
#
#   packaging/fedora/build.sh RELEASEDIR OUTDIR
#
# RELEASEDIR holds SHA256SUMS and the source packages (*.tar.xz) that
# packaging/build.sh wrote, or that the Releases page offers.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
[ $# = 2 ] || { sed -n '2,8s/^# \{0,1\}//p' "$0" >&2; exit 2; }
sources=$(cd "$1" && pwd)
mkdir -p "$2"
out=$(cd "$2" && pwd)
[ -z "$(ls -A "$out")" ] || { echo "build.sh: $out is not empty" >&2; exit 1; }
(cd "$sources" && grep '\.tar\.xz$' SHA256SUMS | sha256sum --check --quiet --strict -)
image=kilix-os-packaging-fedora
docker build -q -t "$image" "$here" > /dev/null
# The release directory may be private to its owner, so root in the container
# hands the unprivileged builder a copy.
docker run --rm -v "${here%/*}:/packaging:ro" -v "$sources:/sources:ro" -v "$out:/out" "$image" bash -c '
    set -e
    install -d -o builder -g builder /srv/build/sources
    install -o builder -g builder -m 0644 /sources/*.tar.xz /srv/build/sources/
    rc=0
    runuser -u builder -- bash /packaging/fedora/build-inside.sh || rc=$?
    cp -r /srv/build/release/. /out/
    chown -R "$1" /out
    exit "$rc"' _ "$(id -u):$(id -g)"
(cd "$out" && sha256sum -- *.rpm > SHA256SUMS)
ls -l "$out"
