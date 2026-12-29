#!/bin/bash
# Runs in the container as an unprivileged user. Use build.sh.
set -euo pipefail
umask 022
# shellcheck source=packaging/pins.env
. /packaging/pins.env
export DEBFULLNAME=itsmygithubacct
export DEBEMAIL=itsmygithubacct@users.noreply.github.com
work=/srv/build/work release=/srv/build/release
mkdir -p "$work/engine" "$work/native" "$release"

fetch() { # REPO COMMIT DIR
    git init -q "$3"
    git -C "$3" fetch -q --depth 1 "$1" "$2"
    git -C "$3" checkout -q FETCH_HEAD
    [ "$(git -C "$3" rev-parse HEAD)" = "$2" ]
}
changelog() { # SOURCE VERSION TEXT FILE
    { printf '%s (%s) trixie; urgency=medium\n\n%s\n\n -- %s <%s>  %s\n\n' \
        "$1" "$2" "$3" "$DEBFULLNAME" "$DEBEMAIL" "$PACKAGE_DATE"
      [ ! -f "$4" ] || cat "$4"; } > "$4.new"
    mv "$4.new" "$4"
}

# --- kilix-engine ---------------------------------------------------------
fetch "$ENGINE_REPO" "$ENGINE_COMMIT" "$work/engine/git"
cd "$work/engine/git"
# The engine opens these two at run time, so shlibs cannot see them.
sed -i 's/^Depends: libegl1, /Depends: libegl1, libwayland-cursor0, libwayland-egl1, /' debian/control
grep -q libwayland-cursor0 debian/control
changelog kilix-engine "$ENGINE_VERSION" \
    '  * Depend on libwayland-cursor0 and libwayland-egl1, which are loaded at run
    time. Without them the engine cannot start in a Wayland session.
  * Draw bar symbols from a file of finished drawings when one is set.
  * Show messages from a notification service in the bar when that is set.' debian/changelog
mkdir -p debian/patches
cp /packaging/patches/*.patch debian/patches/
printf '%s\n' drawn-symbols.patch notices.patch > debian/patches/series
debian/make-orig.sh "$work/engine"
upstream=${ENGINE_VERSION%-*}
cd "$work/engine"
tar -xf "kilix-engine_$upstream.orig.tar.xz"
cp -r git/debian "kilix-engine-$upstream/"
(cd "kilix-engine-$upstream" && dpkg-buildpackage -us -uc)

# --- kilix-native ---------------------------------------------------------
# The full Kilix source package also builds programs that need libraries this
# release does not carry, so this one holds the native helpers alone.
fetch "$KILIX_REPO" "$KILIX_COMMIT" "$work/native/git"
cd "$work/native/git"
tree="$work/native/kilix-native-$NATIVE_VERSION"
mkdir -p "$tree/third_party" "$tree/config"
cp -r config/screensavers "$tree/config/"
cp /packaging/kilix-native/flames.c /packaging/kilix-native/flames-kitten.h "$tree/config/screensavers/"
cp LICENSE "$tree/"
cp -r debian "$tree/"
for name in kitty-pty-broker kilix-state; do
    path=third_party/$name
    commit=$(git ls-tree HEAD "$path" | awk '{print $3}')
    fetch "$(git config -f .gitmodules "submodule.$path.url")" "$commit" "$work/native/$name"
    mkdir "$tree/$path"
    git -C "$work/native/$name" archive HEAD | tar -xf - -C "$tree/$path"
    echo "$path $commit" >> "$work/native/pins"
done
cd "$tree"
rm -f debian/kilix.* debian/make-source.sh debian/stage-private-bus.py debian/changelog
cp "$work/native/pins" debian/bundled-submodules.pins
cut -d' ' -f1 "$work/native/pins" > debian/bundled-submodules
python3 - <<'PY'
import re
control = open('debian/control').read().split('\n\n')
head = control[0].replace('Source: kilix\n', 'Source: kilix-native\n')
for unused in ('libkilix-encodec', 'libonnxruntime-dev', 'libsamplerate0-dev',
               'libssl-dev', 'libzstd-dev', 'pkgconf', 'zlib1g-dev'):
    head = re.sub(rf'^ {unused},?\n', '', head, flags=re.M)
head = re.sub(r',(\nStandards-Version)', r'\1', head)
body = [p for p in control if p.startswith('Package: kilix-native\n')]
assert len(body) == 1
open('debian/control', 'w').write(head + '\n\n' + body[0].rstrip() + '\n')
text = open('debian/copyright').read().split('\n\n')
kept = [p for p in text if not p.startswith('Files: third_party/')
        or p.startswith(('Files: third_party/kitty-pty-broker/', 'Files: third_party/kilix-state/'))]
open('debian/copyright', 'w').write('\n\n'.join(kept).rstrip() + '\n')
PY
changelog kilix-native "$NATIVE_VERSION" \
    "  * Build the native helpers alone, from Kilix ${KILIX_COMMIT:0:12}.
  * Add the flames screensaver." debian/changelog
dpkg-buildpackage -us -uc

# --- kilix-ask ------------------------------------------------------------
# The small programs behind Kilix Ask's direct answers, in the layout they
# expect. Weather comes from the installed engine.
fetch "$KILIX_REPO" "$ASK_COMMIT" "$work/ask/git"
tree="$work/ask/kilix-ask-$ASK_VERSION"
mkdir -p "$tree/config/kilix_sdk"
cd "$work/ask/git"
for name in asktext weather calc facts sensors volume local alarm when self machine tools about; do
    cp "config/kilix_$name.py" "$tree/config/"
done
cp config/agent_control.py config/content_app.py "$tree/config/"
# Pane commands, the whole of "kilix pty", and the pane log viewer.
cp config/remote.py config/kilix_pty*.py "$tree/config/"
mkdir -p "$tree/scripts"
cp scripts/transcript-view.py "$tree/scripts/"
# The functions behind "kilix pty", as Kilix's launcher has them. pty-functions.py
# takes them out by name, and fails if one is missing.
python3 /packaging/kilix-ask/pty-functions.py kilix > "$tree/pty-functions.sh"
for name in __init__ _packages _content_runtime paths panes content hostproc frontend_context caller_context; do
    cp "config/kilix_sdk/$name.py" "$tree/config/kilix_sdk/"
done
cp LICENSE VERSION "$tree/"
path=third_party/kilix-telemetry
commit=$(git ls-tree HEAD "$path" | awk '{print $3}')
fetch "$TELEMETRY_REPO" "$commit" "$work/ask/telemetry"
mkdir -p "$tree/$path/src/kilix_telemetry"
cp "$work/ask/telemetry/LICENSE" "$tree/$path/"
cp "$work/ask/telemetry/src/kilix_telemetry/sensors.py" "$tree/$path/src/kilix_telemetry/"
# What a pane showed, from its raw output: for pane logs and observe --text.
cd "$work/ask/git"
path=third_party/kilix-transcript-clean
commit=$(git ls-tree HEAD "$path" | awk '{print $3}')
fetch "$TRANSCRIPT_CLEAN_REPO" "$commit" "$work/ask/clean"
mkdir -p "$tree/$path/src"
cp "$work/ask/clean/LICENSE" "$tree/$path/"
cp -r "$work/ask/clean/src/kilix_transcript_clean" "$tree/$path/src/"
cp -r /packaging/kilix-ask "$tree/debian"
mv "$tree/debian/answer.py" "$tree/answer"
changelog kilix-ask "$ASK_VERSION" \
    "  * The direct answers of Kilix Ask, from Kilix ${ASK_COMMIT:0:12}." "$tree/debian/changelog"
(cd "$tree" && dpkg-buildpackage -us -uc)

# --- kilix-needle ---------------------------------------------------------
# It carries its own packaging. This release adds the table that picks the job
# for a request, and drops libraries that only its log and tuning commands use.
fetch "$NEEDLE_REPO" "$NEEDLE_COMMIT" "$work/needle/git"
tree="$work/needle/kilix-needle-$NEEDLE_VERSION"
mkdir "$tree"
git -C "$work/needle/git" archive HEAD | tar -xf - -C "$tree"
rm -r "$tree/evals" "$tree/experiments" "$tree/tests" "$tree/third_party"
cd "$tree"
# shellcheck disable=SC2016
sed -i 's/^Depends: .*/Depends: python3, kilix-content, ${misc:Depends}/' debian/control
# shellcheck disable=SC2016
sed -i 's|^\ttouch $(D)/router-grammar-only$|\tinstall -Dm 0644 -t $(D)/router-model router-model/router.json router-model/manifest.json|' debian/rules
grep -q '^Depends: python3, kilix-content, ' debian/control
grep -q router.json debian/rules
changelog kilix-needle "$NEEDLE_VERSION" \
    '  * Include the routing table, and depend only on what Kilix Ask uses.' debian/changelog
dpkg-buildpackage -us -uc

# --- kilix-volume ---------------------------------------------------------
fetch "$VOLUME_REPO" "$VOLUME_COMMIT" "$work/volume/git"
tree="$work/volume/kilix-volume-$VOLUME_VERSION"
mkdir -p "$tree/src" "$tree/tools"
cd "$work/volume/git"
cp -r tools/volume tools/temps tools/memory tools/switcher "$tree/tools/"
# kilix-os takes remote control without a password; let the tools do so too.
patch -s -p1 < /packaging/kilix-volume/no-password.patch
cp -r src/kilix_tui src/kilix_rollout "$tree/src/"
mkdir "$tree/src/kilix_desk"
cp src/kilix_desk/{__init__,tango}.py "$tree/src/kilix_desk/"
cp LICENSE "$tree/"
cp -r /packaging/kilix-volume "$tree/debian"
changelog kilix-volume "$VOLUME_VERSION" \
    "  * The volume control, and kilix-tools: temps, memory and the pane switcher,
    from kilix-tui-utils ${VOLUME_COMMIT:0:12}." "$tree/debian/changelog"
(cd "$tree" && dpkg-buildpackage -us -uc)

# --- kilix-dictation ------------------------------------------------------
fetch "$VOICE_REPO" "$VOICE_COMMIT" "$work/dictation/git"
tree="$work/dictation/kilix-dictation-$DICTATION_VERSION"
mkdir -p "$tree/vosk"
git -C "$work/dictation/git" archive HEAD | tar -xf - -C "$tree"
get() { curl -fsSL -o "$2" "$1"; echo "$3  $2" | sha256sum -c -; }
get "$MODEL_URL/$MODEL_NAME.zip" "$work/dictation/model.zip" "$MODEL_SHA256"
get "$VOSK_WHEEL_URL" "$work/dictation/vosk.whl" "$VOSK_WHEEL_SHA256"
python3 - "$work/dictation" "$tree/vosk" "$MODEL_NAME" <<'PY'
import pathlib, sys, zipfile
downloads, out, name = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(out / "libvosk.so").write_bytes(zipfile.ZipFile(downloads / "vosk.whl").read("vosk/libvosk.so"))
zipfile.ZipFile(downloads / "model.zip").extractall(out)
(out / name).rename(out / "small-en-us")
PY
cp -r /packaging/kilix-dictation "$tree/debian"
changelog kilix-dictation "$DICTATION_VERSION" \
    "  * Dictation from kilix-voice ${VOICE_COMMIT:0:12} with the Vosk small English model.
  * Read aloud with eSpeak.
  * The source package holds libvosk.so, which was missing." "$tree/debian/changelog"
(cd "$tree" && dpkg-buildpackage -us -uc)

# --- tmux-cli -------------------------------------------------------------
fetch "$TMUX_CLI_REPO" "$TMUX_CLI_COMMIT" "$work/tmux/git"
tree="$work/tmux/tmux-cli-$TMUX_CLI_VERSION"
mkdir "$tree"
git -C "$work/tmux/git" archive HEAD tb.py lib bin docs/tb.md LICENSE | tar -xf - -C "$tree"
cp -r /packaging/tmux-cli "$tree/debian"
changelog tmux-cli "$TMUX_CLI_VERSION" \
    "  * The tb command, from tmux-cli ${TMUX_CLI_COMMIT:0:12}." "$tree/debian/changelog"
(cd "$tree" && dpkg-buildpackage -us -uc)

# --- kilix-content --------------------------------------------------------
# It carries its own packaging.
fetch "$CONTENT_REPO" "$CONTENT_COMMIT" "$work/content/git"
tree="$work/content/kilix-content-$CONTENT_VERSION"
mkdir "$tree"
git -C "$work/content/git" archive HEAD | tar -xf - -C "$tree"
rm "$tree/debian/changelog"
changelog kilix-content "$CONTENT_VERSION" \
    "  * The catalog and installer, from kilix-content ${CONTENT_COMMIT:0:12}." "$tree/debian/changelog"
(cd "$tree" && dpkg-buildpackage -us -uc)

# --- plebian-model-sizer --------------------------------------------------
fetch "$SIZER_REPO" "$SIZER_COMMIT" "$work/sizer/git"
tree="$work/sizer/plebian-model-sizer-$SIZER_VERSION"
mkdir "$tree"
git -C "$work/sizer/git" archive HEAD:components plebian-model-sizer plebian-hardware | tar -xf - -C "$tree"
cp -r /packaging/plebian-model-sizer "$tree/debian"
changelog plebian-model-sizer "$SIZER_VERSION" \
    "  * The model sizer, from kilix-system-monitor ${SIZER_COMMIT:0:12}." "$tree/debian/changelog"
(cd "$tree" && dpkg-buildpackage -us -uc)

# --- collect --------------------------------------------------------------
cd "$work"
cp engine/*.deb engine/*.dsc engine/*.orig.tar.xz engine/*.debian.tar.xz "$release/"
for part in native ask needle volume dictation tmux content sizer; do
    cp "$part"/*.deb "$part"/*.dsc "$part"/*.tar.xz "$release/"
done
rm -f "$release"/*-dbgsym_*
lintian --fail-on none --suppress-tags initial-upload-closes-no-bugs "$release"/*.deb || true
