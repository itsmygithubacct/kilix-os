#!/bin/bash
# Runs in the container as an unprivileged user. Use build.sh.
set -euo pipefail
umask 022
# shellcheck source=packaging/pins.env
. /packaging/pins.env
sources=/srv/build/sources release=/srv/build/release
mkdir -p "$release/logs"
PHYSLOCK_URL=https://deb.debian.org/debian/pool/main/p/physlock/physlock_13.orig.tar.gz
PHYSLOCK_SHA256=a1203050f02f2a7363dd4a67e0fe59f64dccb7e997e35a8c5cbf494ea0b6c1ba

get() { curl -fsSL -o "$2" "$1"; echo "$3  $2" | sha256sum -c -; }

build() { # NAME
    local name=$1 top=/srv/build/rpm/$1 version debrev='' file
    mkdir -p "$top/SOURCES" "$top/SPECS"
    if [ "$name" = physlock ]; then
        version=13
        get "$PHYSLOCK_URL" "$top/SOURCES/${PHYSLOCK_URL##*/}" "$PHYSLOCK_SHA256"
        cp /packaging/fedora/physlock.pam "$top/SOURCES/"
    else
        for file in "$sources/${name}"_*.tar.xz; do ln -s "$file" "$top/SOURCES/"; done
        version=${file##*/"${name}"_}
        version=${version%.tar.xz} version=${version%.orig}
        if [ "$name" = kilix-engine ]; then
            file=$(echo "$sources/${name}"_*.debian.tar.xz)
            debrev=${file%.debian.tar.xz} debrev=${debrev##*-}
        elif [ "$name" = kilix-dictation ]; then
            get "$VOSK_WHEEL_URL" "$top/SOURCES/vosk.whl" "$VOSK_WHEEL_SHA256"
        fi
    fi
    sed "s/@VERSION@/$version/; s/@DEBREV@/$debrev/" "/packaging/fedora/specs/$name.spec" > "$top/SPECS/$name.spec"
    if grep -n '@[A-Z]*@' "$top/SPECS/$name.spec"; then return 1; fi
    rpmbuild --define "_topdir $top" --define "packager itsmygithubacct" -ba "$top/SPECS/$name.spec"
    cp "$top"/RPMS/*/*.rpm "$top"/SRPMS/*.rpm "$release/"
}

# The packages do not depend on each other to build.
declare -A jobs
for spec in /packaging/fedora/specs/*.spec; do
    name=$(basename "$spec" .spec)
    (set -e; build "$name") > "$release/logs/$name.log" 2>&1 &
    jobs[$name]=$!
done
bad=0
for name in "${!jobs[@]}"; do
    if wait "${jobs[$name]}"; then echo "built    $name"
    else echo "FAILED   $name"; tail -n 25 "$release/logs/$name.log"; bad=1; fi
done
[ "$bad" = 0 ] || exit 1
rpmlint "$release"/*.rpm > "$release/logs/rpmlint.log" 2>&1 || :
