#!/bin/bash
# Build the release packages, with their source packages, from the
# public commits in pins.env. Needs Docker and the network.
#
#   packaging/build.sh OUTDIR
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
[ $# = 1 ] || { sed -n '2,5s/^# \{0,1\}//p' "$0" >&2; exit 2; }
mkdir -p "$1"
out=$(cd "$1" && pwd)
[ -z "$(ls -A "$out")" ] || { echo "build.sh: $out is not empty" >&2; exit 1; }
image=kilix-os-packaging
docker build -q -t "$image" "$here" >/dev/null
docker run --rm -v "$here:/packaging:ro" -v "$out:/out" "$image" bash -c '
    set -e
    runuser -u builder -- bash /packaging/build-inside.sh
    cp /srv/build/release/* /out/
    chown -R "$1" /out' _ "$(id -u):$(id -g)"
(cd "$out" && sha256sum -- * > SHA256SUMS)
ls -l "$out"
