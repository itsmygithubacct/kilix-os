#!/bin/sh
# Offline tests. They need no root, display or engine.
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }
has() { grep -qxF -- "$1" "$tmp/out" || { cat "$tmp/out" >&2; fail "missing: $1"; }; }

python3 -B tests/test_cli.py
for f in install.sh session/kilix-os-session session/kilix-os-start cli/kilix cli/kilix-os-volume cli/kilix-os-brightness tests/run.sh; do sh -n "$f"; done
for f in session/kilix-os-idle packaging/build.sh packaging/build-inside.sh packaging/fedora/*.sh; do bash -n "$f"; done
if command -v shellcheck >/dev/null 2>&1; then
    shellcheck -x install.sh cli/kilix cli/kilix-os-volume cli/kilix-os-brightness session/* tests/run.sh packaging/*.sh packaging/fedora/*.sh
fi
# Results must not depend on the system the tests run on.
export KILIX_OS_RELEASE_FILE="$tmp/os-release"
echo 'ID=debian' > "$KILIX_OS_RELEASE_FILE"

# A stand-in engine that prints its arguments and the environment it was given.
cat > "$tmp/engine" <<'SH'
#!/bin/sh
for a in "$@"; do echo "arg=$a"; done
env | grep -E '^(KITTY_PTY_BROKER|GPU_TERMINAL_SETTINGS|KILIX_VOICE)' || :
SH
printf '#!/bin/sh\n' > "$tmp/broker"
chmod +x "$tmp/engine" "$tmp/broker"
mkdir -p "$tmp/home" "$tmp/run"
session() {
    env -i PATH="$PATH" HOME="$tmp/home" XDG_RUNTIME_DIR="$tmp/run" \
        KILIX_OS_CONF_DIR="$1" KILIX_OS_ENGINE="$tmp/engine" \
        KILIX_OS_BROKER="$tmp/broker" KILIX_OS_DICTATION="$tmp/dictation" session/kilix-os-session > "$tmp/out"
}

session "$PWD/config"
has "arg=$PWD/config/kilix.conf"
has "GPU_TERMINAL_SETTINGS_FILE=$PWD/config/chrome.conf"
has "KITTY_PTY_BROKER_JOURNAL_LIMIT=4194304"
[ "$(stat -c %a "$tmp/run/kilix-pty-broker")" = 700 ] || fail "broker directory mode"
token=$(sed -n 's/^KITTY_PTY_BROKER_STARTUP_TOKEN=//p' "$tmp/out")
echo "$token" | grep -qxE '[0-9a-f]{32}' || fail "bad startup token: $token"
! grep -q RECOVER_STARTUP "$tmp/out" || fail "nothing to recover on first start"
! grep -q TRANSCRIPT "$tmp/out" || fail "session logging must stay off"

# A restart in the same login looks for the first shell again.
session "$PWD/config"
has "KITTY_PTY_BROKER_STARTUP_TOKEN=$token"
has "KITTY_PTY_BROKER_RECOVER_STARTUP=1"

# The user's file comes after the system one, so it wins.
mkdir -p "$tmp/home/.local/gpu_terminal/kilix-os"
user="$tmp/home/.local/gpu_terminal/kilix-os/kilix.conf"
: > "$user"
session "$PWD/config"
[ "$(grep -n -e "$PWD/config/kilix.conf" -e "$user" "$tmp/out" | tail -1)" \
    = "$(grep -nF "arg=$user" "$tmp/out")" ] || fail "user config is not last"

# SELinux refuses to begin the login with our script itself.
grep -qx 'ExecStart=/bin/sh /usr/lib/kilix-os/kilix-os-start' systemd/kilix-os@.service || fail "ExecStart must begin with /bin/sh"

# cage gets the keyboard layout of the system, whoever wrote it.
# shellcheck disable=SC2016  # for the stand-in to expand
printf '#!/bin/sh\necho "$@"\nenv | grep ^XKB | sort\n' > "$tmp/cage"; chmod +x "$tmp/cage"
start() { env -i PATH="$PATH" KILIX_OS_ETC="$tmp/etc" KILIX_OS_CAGE="$tmp/cage" "$@" session/kilix-os-start > "$tmp/out"; }
start
[ "$(cat "$tmp/out")" = "-s -- /usr/lib/kilix-os/kilix-os-session" ] || fail "cage without a keyboard file"
mkdir -p "$tmp/etc/default"
printf '# x\nXKBMODEL="pc105"\nXKBLAYOUT="us,ru"\nXKBVARIANT=",phonetic"\nXKBOPTIONS=""\n\nBACKSPACE="guess"\n' > "$tmp/etc/default/keyboard"
start
has "XKB_DEFAULT_LAYOUT=us,ru"; has "XKB_DEFAULT_VARIANT=,phonetic"; has "XKB_DEFAULT_MODEL=pc105"
[ "$(grep -c ^XKB "$tmp/out")" = 3 ] || fail "empty keyboard settings must stay unset"
printf 'KEYMAP=no\nXKBLAYOUT=no\nXKBOPTIONS=terminate:ctrl_alt_bksp\n' > "$tmp/etc/vconsole.conf"
start
has "XKB_DEFAULT_LAYOUT=no"; has "XKB_DEFAULT_OPTIONS=terminate:ctrl_alt_bksp"
[ "$(grep -c ^XKB "$tmp/out")" = 2 ] || fail "two keyboard files were mixed"
start XKB_DEFAULT_LAYOUT=fr
[ "$(grep ^XKB "$tmp/out")" = XKB_DEFAULT_LAYOUT=fr ] || fail "a layout set for the unit must win"

# Persistence can be switched off.
cp -r config "$tmp/conf"
echo 'KILIX_OS_PERSIST=0' >> "$tmp/conf/session.conf"
session "$tmp/conf"
! grep -q KITTY_PTY_BROKER "$tmp/out" || fail "persistence not switched off"

# Dictation is wired up only when its package is there.
! grep -q KILIX_VOICE "$tmp/out" || fail "dictation set without its package"
mkdir -p "$tmp/dictation/vosk/small-en-us"
echo library > "$tmp/dictation/vosk/libvosk.so"
echo model > "$tmp/dictation/vosk/small-en-us/README"
voice="$tmp/home/.local/gpu_terminal/kilix/data/voice"
(umask 077; mkdir -p "$voice/models"; ln -s "$tmp/dictation/whistle" "$voice/models/whistle")
session "$PWD/config"
has "KILIX_VOICE_CONFIG=$PWD/config/voice.json"
python3 -c 'import json,sys; assert 0 < json.load(open(sys.argv[1]))["daemon"]["idle_seconds"] <= 5' config/voice.json \
    || fail "the voice service would stay in memory"
[ "$(cat "$voice/lib/current/libvosk.so")" = library ] || fail "library not linked"
[ "$(cat "$voice/models/small-en-us/README")" = model ] || fail "model not linked"
[ ! -L "$voice/models/whistle" ] || fail "old model link left behind"
[ "$(stat -c %a "$voice")" = 700 ] || fail "voice directory mode"

# Remote control is off until the user allows it.
! grep -q remote_control "$tmp/out" || fail "remote control is on by default"
: > "$tmp/home/.local/gpu_terminal/kilix-os/remote-control"
session "$PWD/config"
has "arg=allow_remote_control=socket-only"

# The idle watcher must let go of inherited files and end with the session, or
# cage never notices that the engine has gone.
mkdir -p "$tmp/fake"
printf '#!/bin/sh\nsleep 1\n' > "$tmp/fake/swayidle"; chmod +x "$tmp/fake/swayidle"
mkfifo "$tmp/pipe"
(sleep 2 & echo $! > "$tmp/parent"; wait) &
sleep 0.5
start=$(date +%s)
(PATH="$tmp/fake:$PATH" HOME="$tmp/home" session/kilix-os-idle guard "$(cat "$tmp/parent")" 7> "$tmp/pipe" > /dev/null 2>&1 &)
timeout 5 cat "$tmp/pipe" > /dev/null || fail "idle watcher holds inherited files"
[ $(($(date +%s) - start)) -le 1 ] || fail "idle watcher let go too late"
sleep 4
! pgrep -f "kilix-os-idle guard $(cat "$tmp/parent")\$" > /dev/null || fail "idle watcher outlived the session"

# The screensaver: which one, and that nothing of the session's engine reaches it.
mkdir -p "$tmp/savers" "$tmp/idle/kilix-os"
for name in flames matrix; do printf '#!/bin/sh\necho %s\n' "$name" > "$tmp/savers/$name"; chmod +x "$tmp/savers/$name"; done
saver() { # SETTING [NAME]: at a terminal without a screen of its own
    echo "SCREENSAVER_PICK=$1" > "$tmp/idle/kilix-os/power.conf"; shift
    env -u WAYLAND_DISPLAY GPU_TERMINAL_HOME="$tmp/idle" KILIX_OS_SAVERS="$tmp/savers" session/kilix-os-idle screensaver "$@"
}
[ "$(saver 1) $(saver 2) $(saver 1 matrix)" = "flames matrix matrix" ] || fail "the chosen screensaver"
[ "$(for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30; do saver 0; done | sort -u | tr '\n' ' ')" = "flames matrix " ] || fail "a random screensaver"
! saver 0 nothing 2> /dev/null || fail "an unknown screensaver"
rm "$tmp/savers/flames"
[ "$(saver 0) $(saver 1)" = "matrix matrix" ] || fail "a screensaver that is not installed"
# The whole way to the screen. The stand-in watcher sees a key after two seconds;
# the first question about sound finds some.
mkdir -p "$tmp/screen"
# shellcheck disable=SC2016  # for the stand-ins to expand
{
printf '#!/bin/sh\necho "$*" >> "%s"\nsleep 2; eval "$8"; exec sleep 5\n' "$tmp/watched" > "$tmp/screen/swayidle"
printf '#!/bin/sh\n[ -e "%s" ] || { : > "%s"; echo "Corked: no"; }\n' "$tmp/played" "$tmp/played" > "$tmp/screen/pactl"
printf '#!/bin/bash\necho "$*" > "%s"; env > "%s"; exec "${@: -4}"\n' "$tmp/shown" "$tmp/shown.env" > "$tmp/screen/engine"
printf '#!/bin/sh\nexec sleep 8.731\n' > "$tmp/savers/matrix"
}
chmod +x "$tmp/screen"/*
printf 'SCREENSAVER_PICK=2\nLOCK_AFTER=8\nSLEEP_BATTERY=3\n' > "$tmp/idle/kilix-os/power.conf"
start=$(date +%s)
env PATH="$tmp/screen:$PATH" WAYLAND_DISPLAY=none KITTY_PTY_BROKER_STARTUP_TOKEN=x KILIX_CHROME_X=x GPU_TERMINAL_HOME="$tmp/idle" \
    GPU_TERMINAL_SETTINGS_FILE=x KILIX_OS_SOUND_SECONDS=0.7 KILIX_OS_SAVERS="$tmp/savers" KILIX_OS_ENGINE="$tmp/screen/engine" \
    session/kilix-os-idle screensaver idle 7> "$tmp/pipe" &
timeout 9 cat "$tmp/pipe" > /dev/null || fail "the screensaver holds inherited files"
[ $(($(date +%s) - start)) -le 1 ] || fail "swayidle would have to wait for the screensaver"
[ ! -e "$tmp/shown" ] || fail "the screensaver did not wait for the sound to end"
sleep 1.5
grep -q '^--class kilix-screensaver .* saver-window matrix [0-9]*$' "$tmp/shown" || { cat "$tmp/shown"; fail "the screensaver was not shown"; }
! grep -E '^(KITTY_|KILIX_CHROME|GPU_TERMINAL_SETTINGS)' "$tmp/shown.env" || fail "the screensaver got the session's settings"
pgrep -f '^sleep 8\.731$' > /dev/null || fail "the screensaver does not run"
# Five minutes are gone: the lock is due in three. The sleep was due before.
grep -Eq '^-C /dev/null -w timeout 1 : resume kill [0-9]+ timeout 1(80|79|78) setsid -f [^ ]*session/kilix-os-idle lock$' "$tmp/watched" \
    || { cat "$tmp/watched"; fail "the lock must come on time"; }
sleep 2
! pgrep -f '^sleep 8\.731$' > /dev/null || fail "a key did not end the screensaver"

# The small kilix command, with stand-ins for the programs it starts.
mkdir -p "$tmp/lib"
# shellcheck disable=SC2016
printf '#!/bin/sh\necho "$0" "$@"\n' | tee "$tmp/lib/kilix-os" > "$tmp/kitten"; chmod +x "$tmp/lib/kilix-os" "$tmp/kitten"
# No sockets, so that a Kilix running here with control allowed is not found.
export KILIX_OS_SOCKETS=/dev/null
small() { env -u KITTY_LISTEN_ON KILIX_OS_LIB="$tmp/lib" KILIX_OS_KITTEN="$tmp/kitten" cli/kilix "$@"; }
[ "$(small ask --yes show memory)" = "$tmp/lib/kilix-os ask --yes show memory" ] || fail "kilix ask"
[ "$(small settings --widget network)" = "$tmp/lib/kilix-os config" ] || fail "kilix settings"
[ "$(small app install kilix-todo)" = "$tmp/lib/kilix-os addon kilix-todo" ] || fail "kilix app install"
small | grep -q '^usage: kilix' || fail "kilix without a command must show its help"
rc=0; small @ ls > /dev/null 2> "$tmp/err" || rc=$?
[ "$rc:$(grep -c 'kilix-os config' "$tmp/err")" = 1:1 ] || fail "remote control that is off must say so"
[ "$(KILIX_OS_KITTEN="$tmp/kitten" KITTY_LISTEN_ON=unix:x cli/kilix @ ls --self)" = "$tmp/kitten @ ls --self" ] || fail "kilix @"
# shellcheck disable=SC2016  # for the fake broker to expand
printf '#!/bin/sh\necho "$KITTY_PTY_BROKER_RUNTIME" "$@"\n' > "$tmp/broker-cli"; chmod +x "$tmp/broker-cli"
[ "$(env -u KITTY_PTY_BROKER_RUNTIME XDG_RUNTIME_DIR=/r KILIX_OS_FROM_KILIX=/nonexistent KITTY_PTY_BROKER_EXECUTABLE="$tmp/broker-cli" cli/kilix pty)" = "/r/kilix-pty-broker tui" ] || fail "kilix pty"
[ "$(KITTY_PTY_BROKER_RUNTIME=/x KILIX_OS_FROM_KILIX=/nonexistent KITTY_PTY_BROKER_EXECUTABLE="$tmp/broker-cli" cli/kilix pty list --json)" = "/x list --json" ] || fail "kilix pty list"
# Pane commands, pty and the tools.
mkdir -p "$tmp/fromkilix/config"
printf 'import os, sys\nprint(os.environ["KILIX_KITTEN"], os.environ["KITTY_LISTEN_ON"], *sys.argv[1:])\n' \
    > "$tmp/fromkilix/config/remote.py"
printf '#!/bin/sh\necho pty "$@"\n' > "$tmp/fromkilix/pty"; chmod +x "$tmp/fromkilix/pty"
rc=0; KILIX_OS_FROM_KILIX="$tmp/fromkilix" small split --cwd here 2> "$tmp/err" || rc=$?
[ "$rc:$(grep -c 'kilix-os config' "$tmp/err")" = 1:1 ] || fail "pane commands need control to be allowed"
[ "$(KILIX_OS_FROM_KILIX="$tmp/fromkilix" KILIX_OS_KITTEN="$tmp/kitten" KITTY_LISTEN_ON=unix:x cli/kilix split --cwd here)" \
    = "$tmp/kitten unix:x split --cwd here" ] || fail "kilix split"
[ "$(KILIX_OS_FROM_KILIX="$tmp/fromkilix" KILIX_OS_KITTEN="$tmp/kitten" KITTY_LISTEN_ON=unix:x cli/kilix fullscreen)" \
    = "$tmp/kitten @ resize-os-window --action toggle-fullscreen" ] || fail "kilix fullscreen must use the socket"
[ "$(KILIX_OS_FROM_KILIX="$tmp/fromkilix" small pty journals list)" = "pty journals list" ] || fail "kilix pty from kilix-ask"
[ "$(small shell -c 'echo shell')" = shell ] || fail "kilix shell"
[ "$(small backup help)" = "$tmp/lib/kilix-os backup help" ] || fail "kilix backup"
[ "$(small font-size +2)" = "$tmp/lib/kilix-os font-size +2" ] || fail "kilix font-size"
# An empty PATH, so the result does not depend on what this machine has installed.
mkdir -p "$tmp/nopath"
rc=0; env -u KITTY_LISTEN_ON PATH="$tmp/nopath" KILIX_OS_LIB="$tmp/lib" cli/kilix temps 2> "$tmp/err" || rc=$?
[ "$rc:$(grep -c 'package kilix-tools' "$tmp/err")" = 1:1 ] || fail "kilix temps without kilix-tools"
rc=0; small pdf-view x 2> "$tmp/err" || rc=$?
[ "$rc:$(grep -c 'full Kilix' "$tmp/err")" = 2:1 ] || fail "unknown kilix command"

cat > "$tmp/fake/pactl" <<'SH'
#!/bin/sh
case "$1" in
    get-sink-volume) echo "Volume: front-left: 19661 /  30% / -31.37 dB,   front-right: 19661 /  30% / -31.37 dB" ;;
    get-sink-mute) echo "Mute: yes" ;;
    get-default-sink) echo b ;;
    list) printf 'Sink #1\n\tName: a\n\tDescription: A\nSink #2\n\tName: b\n\tDescription: The B\n' ;;
    *) echo "$@" ;;
esac
SH
chmod +x "$tmp/fake/pactl"
volume() { PATH="$tmp/fake:$PATH" cli/kilix-os-volume "$@"; }
[ "$(volume get)" = "30% muted" ] || fail "volume get"
[ "$(volume sinks)" = "* 30% muted  The B  b" ] || fail "volume sinks"
[ "$(volume set 40)" = "set-sink-volume @DEFAULT_SINK@ 40%" ] || fail "volume set"
! volume set 900 2> /dev/null || fail "volume above 150"
[ "$(volume up)" = "set-sink-mute @DEFAULT_SINK@ 0
set-sink-volume @DEFAULT_SINK@ 35%" ] || fail "volume up"
[ "$(volume down)" = "set-sink-volume @DEFAULT_SINK@ 25%" ] || fail "volume down"
# shellcheck disable=SC2016  # for the stand-in to expand
printf '#!/bin/sh\nfor last; do :; done; echo "$last"\n' > "$tmp/fake/busctl"; chmod +x "$tmp/fake/busctl"
mkdir -p "$tmp/sys/backlight/panel"; echo 7500 > "$tmp/sys/backlight/panel/max_brightness"
bright() { echo "$1" > "$tmp/sys/backlight/panel/brightness"; PATH="$tmp/fake:$PATH" KILIX_OS_SYS="$tmp/sys" cli/kilix-os-brightness "$2"; }
[ "$(bright 2303 up) $(bright 2303 down) $(bright 7400 up) $(bright 100 down)" = "2678 1928 7500 75" ] || fail "brightness steps"
rm "$tmp/fake/busctl"

# Notifications: the bus entry is there only when wanted, and belongs to this session.
mkdir -p "$tmp/run/dbus-1/services"
entry="$tmp/run/dbus-1/services/org.freedesktop.Notifications.service"
export KILIX_OS_NOTIFY="$PWD/cli/kilix-os-notify-service"
notify_session() {
    env -i PATH="$PATH" HOME="$tmp/home" XDG_RUNTIME_DIR="$tmp/run" KILIX_OS_CONF_DIR="$1" KILIX_OS_ENGINE="$tmp/engine" \
        KILIX_OS_BROKER="$tmp/broker" KILIX_OS_NOTIFY="$KILIX_OS_NOTIFY" KILIX_OS_IDLE=/nonexistent session/kilix-os-session > "$tmp/out"
}
notify_session "$PWD/config"
grep -qx "Exec=$KILIX_OS_NOTIFY" "$entry" || fail "notification service not offered"
sed -i 's/^KILIX_CHROME_NOTICES=1/KILIX_CHROME_NOTICES=0/' "$tmp/conf/chrome.conf"
notify_session "$tmp/conf"
[ ! -e "$entry" ] || fail "notification service offered while off"

# Nothing the session leaves behind may hold cage's pipe once the engine has
# gone, whichever shell /bin/sh is.
printf '#!/bin/sh\nsleep 1\n' > "$tmp/slow-engine"; chmod +x "$tmp/slow-engine"
for shell in sh bash; do
    start=$(date +%s)
    (env -i PATH="$tmp/fake:$PATH" HOME="$tmp/home" XDG_RUNTIME_DIR="$tmp/run" KILIX_OS_CONF_DIR="$PWD/config" \
        KILIX_OS_ENGINE="$tmp/slow-engine" KILIX_OS_BROKER="$tmp/broker" KILIX_OS_NOTIFY="$KILIX_OS_NOTIFY" \
        KILIX_OS_IDLE="$PWD/session/kilix-os-idle" KILIX_OS_ALERT_SECONDS=1 "$shell" session/kilix-os-session 7> "$tmp/pipe" > /dev/null 2>&1 &)
    timeout 9 cat "$tmp/pipe" > /dev/null || fail "$shell: the session holds inherited files"
    [ $(($(date +%s) - start)) -le 4 ] || fail "$shell: the session let go too late"
done

# The sound system is started with the session, where there is one.
printf '#!/bin/sh\necho "$*" > "%s"\n' "$tmp/pactl-called" > "$tmp/bin-pactl"; chmod +x "$tmp/bin-pactl"
mkdir -p "$tmp/sound"; ln -s "$tmp/bin-pactl" "$tmp/sound/pactl"
PATH="$tmp/sound:$PATH" session "$PWD/config"; sleep 0.3
[ ! -e "$tmp/pactl-called" ] || fail "sound used without a sound system"
mkdir -p "$tmp/run/pulse"
python3 -c 'import socket, sys; socket.socket(socket.AF_UNIX).bind(sys.argv[1])' "$tmp/run/pulse/native"
PATH="$tmp/sound:$PATH" session "$PWD/config"; sleep 0.3
[ "$(cat "$tmp/pactl-called")" = info ] || fail "the sound system was not started"

# Battery and Wi-Fi messages, each once.
mkdir -p "$tmp/sys/power_supply/BAT0" "$tmp/sys/net/wlan0/wireless" "$tmp/alib"
printf '#!/bin/sh\necho "$*" >> "%s"\n' "$tmp/sent" > "$tmp/alib/kilix-os"; chmod +x "$tmp/alib/kilix-os"
put() { echo "$2" > "$tmp/sys/$1"; }
put power_supply/BAT0/type Battery; put power_supply/BAT0/status Discharging; put power_supply/BAT0/capacity 40
put net/wlan0/operstate up
sleep 6 & keep=$!
GPU_TERMINAL_HOME="$tmp/none" KILIX_OS_LIB="$tmp/alib" KILIX_OS_SYS="$tmp/sys" KILIX_OS_ALERT_SECONDS=0.2 \
    session/kilix-os-idle alerts "$keep" > /dev/null 2>&1 &
sleep 0.6; put power_supply/BAT0/capacity 14; sleep 0.8; put power_supply/BAT0/capacity 4; put net/wlan0/operstate down
sleep 1.2; put net/wlan0/operstate up; sleep 0.6
cut -d' ' -f2- "$tmp/sent" > "$tmp/out"
[ "$(wc -l < "$tmp/out")" = 4 ] || { cat "$tmp/out"; fail "wrong number of warnings"; }
has "Low battery 14% left"; has "--urgent Battery almost empty 4% left. Plug in now."; has "--low Wi-Fi is back"
kill "$keep"; sleep 0.6
! pgrep -f "kilix-os-idle alerts $keep\$" > /dev/null || fail "the watcher outlived the session"

# A missing engine is a clear error, not a blank screen.
rc=0
KILIX_OS_ENGINE="$tmp/none" session/kilix-os-session 2> "$tmp/err" || rc=$?
[ "$rc" = 127 ] || fail "missing engine exit status $rc"
grep -q 'engine not found' "$tmp/err" || fail "missing engine message"

# Staged install, edited settings kept, uninstall.
DESTDIR="$tmp/root" ./install.sh install > /dev/null
[ -s "$tmp/root/usr/share/plymouth/themes/kilix-os/kilix-os.script" ] || fail "theme not installed"
cmp -s assets/widgets.ksym "$tmp/root/usr/share/kilix-os/widgets.ksym" || fail "symbols not installed"
[ "$("$tmp/root/usr/bin/kilix-os" version)" != "" ] || fail "command does not start"
"$tmp/root/usr/bin/kilix" help > /dev/null || fail "kilix does not start"
[ -x "$tmp/root/usr/lib/kilix-os/kilix-os-setup" ] || fail "setup copy missing"
term="$tmp/root/etc/terminfo/x/xterm-kitty"
[ "$(readlink "$term")" = /usr/lib/kilix/engine/share/terminfo/x/xterm-kitty ] || fail "terminal type not installed"
echo '# mine' >> "$tmp/root/etc/kilix-os/kilix.conf"
DESTDIR="$tmp/root" ./install.sh install > /dev/null
grep -q '# mine' "$tmp/root/etc/kilix-os/kilix.conf" || fail "edited settings overwritten"
[ -e "$tmp/root/etc/kilix-os/kilix.conf.new" ] || fail "new settings not offered"
# An unedited file from an older version is replaced.
echo '# older version' | tee "$tmp/root/etc/kilix-os/chrome.conf" > "$tmp/root/usr/share/kilix-os/config/chrome.conf"
DESTDIR="$tmp/root" ./install.sh install > /dev/null
cmp -s config/chrome.conf "$tmp/root/etc/kilix-os/chrome.conf" || fail "unedited settings not upgraded"
DESTDIR="$tmp/root" ./install.sh uninstall > /dev/null
[ ! -e "$tmp/root/usr/lib/systemd/system/kilix-os@.service" ] || fail "unit left behind"
[ ! -e "$tmp/root/usr/lib/kilix-os" ] || fail "command files left behind"
[ ! -L "$tmp/root/usr/bin/kilix-os" ] || fail "command link left behind"
[ ! -L "$tmp/root/usr/bin/kilix" ] || fail "kilix command left behind"
[ ! -e "$tmp/root/etc/terminfo/x" ] || fail "terminal type left behind"
# A full Kilix command and another terminal type are neither replaced nor removed.
echo full > "$tmp/root/usr/bin/kilix"
mkdir -p "${term%/*}"; echo other > "$term"
DESTDIR="$tmp/root" ./install.sh install > /dev/null
DESTDIR="$tmp/root" ./install.sh uninstall > /dev/null
[ "$(cat "$tmp/root/usr/bin/kilix")" = full ] || fail "full kilix command was touched"
[ "$(cat "$term")" = other ] || fail "another terminal type was touched"
[ ! -e "$tmp/root/usr/share/plymouth/themes/kilix-os" ] || fail "theme left behind"
[ -e "$tmp/root/etc/kilix-os/kilix.conf" ] || fail "uninstall removed settings"

# tmux, tb and nmtui are required, not optional.
mkdir -p "$tmp/bin"
for c in dirname ls grep cat basename; do ln -s "$(command -v $c)" "$tmp/bin/$c"; done
PATH="$tmp/bin" /bin/sh ./install.sh check > "$tmp/out" && fail "check passed without its requirements"
has "missing  tmux, from the package tmux"
has "missing  tb, from the package tmux-cli"
has "missing  nmtui, from the package network-manager"
for c in tmux tb nmtui; do printf '#!/bin/sh\n' > "$tmp/bin/$c"; chmod +x "$tmp/bin/$c"; done
PATH="$tmp/bin" /bin/sh ./install.sh check > "$tmp/out" || :
has "ok       tmux"; has "ok       tb"; has "ok       nmtui"

# On Fedora: its own PAM file and package names.
printf 'ID=fedora\nVERSION_ID=45\n' > "$KILIX_OS_RELEASE_FILE"
rm "$tmp/bin/nmtui"
PATH="$tmp/bin" /bin/sh ./install.sh check > "$tmp/out" || :
has "ok       Fedora 45"; has "missing  nmtui, from the package NetworkManager-tui"
DESTDIR="$tmp/fedora" ./install.sh install > /dev/null
grep -q pam_selinux.so "$tmp/fedora/etc/pam.d/kilix-os" || fail "Fedora needs its own PAM file"
! grep -q '^@include' "$tmp/fedora/etc/pam.d/kilix-os" || fail "@include is Debian's"
echo 'ID=debian' > "$KILIX_OS_RELEASE_FILE"
DESTDIR="$tmp/debian" ./install.sh install > /dev/null
cmp -s pam/kilix-os "$tmp/debian/etc/pam.d/kilix-os" || fail "Debian's PAM file"

rc=0; ./install.sh bogus > /dev/null 2>&1 || rc=$?
[ "$rc" = 2 ] || fail "unknown command exit status $rc"
echo "all tests passed"
