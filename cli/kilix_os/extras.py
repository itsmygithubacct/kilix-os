"""The text size, pane recordings and the guides: kilix font-size, transcript, help-search."""
import os
import re
import subprocess
import sys
import time

from . import addons, system

FONT = f"{system.DATA}/font-size"
CONF = os.environ.get("KILIX_OS_CONF_DIR", "/etc/kilix-os") + "/kilix.conf"
RECORD = f"{system.DATA}/transcripts"   # present: new panes are recorded
STORE = f"{system.HOME}/kilix/state/transcripts"
VIEWER = os.environ.get("KILIX_OS_FROM_KILIX", "/usr/lib/kilix-ask") + "/scripts/transcript-view.py"
BROKER = os.environ.get("KITTY_PTY_BROKER_EXECUTABLE", "/usr/lib/kilix/native/kitty-pty-broker")
KITTEN = os.environ.get("KILIX_OS_KITTEN", "/usr/lib/kilix/engine/bin/kitten")
BUDGET = 64 << 20                       # all recordings together
PANE_LIMIT = 4 << 20                    # one pane's recording


def say(text):
    print(f"kilix: {text}", file=sys.stderr)


# --- text size --------------------------------------------------------------

def valid_size(text):
    try:
        size = float(text)
    except ValueError:
        return None
    return round(size, 1) if 4 <= size <= 110 else None


def font_size():
    """The size the session starts with."""
    setting = r"^\s*font_size\s+(\S+)"
    for path, pattern in ((FONT, r"(.*)"), (f"{system.DATA}/kilix.conf", setting), (CONF, setting)):
        found = re.search(pattern, system.read(path), re.M)
        if found and (size := valid_size(found[1])):
            return size
    return 11.0


def font_command(argv):
    usage = "usage: kilix font-size [SIZE | +STEP | -STEP | larger | smaller | reset]"
    if len(argv) > 1 or argv[:1] in (["-h"], ["--help"], ["help"]):
        print(usage, file=sys.stdout if argv[:1] in (["-h"], ["--help"], ["help"]) else sys.stderr)
        return 0 if argv[:1] in (["-h"], ["--help"], ["help"]) else 2
    now = font_size()
    word = argv[0] if argv else "show"
    if word in ("show", "get", "status"):
        print(f"font_size {now:g}")
        return 0
    if word in ("reset", "default"):
        try:
            os.unlink(FONT)
        except FileNotFoundError:
            pass
        new = font_size()
    else:
        word = {"larger": "+2", "up": "+2", "smaller": "-2", "down": "-2"}.get(word, word)
        step = valid_step(word[1:]) if word[:1] in "+-" else None
        new = valid_size(word) if step is None else valid_size(str(now + step if word[0] == "+" else now - step))
        if new is None:
            say("the size is a number from 4 to 110, or +N or -N")
            print(usage, file=sys.stderr)
            return 2
        os.makedirs(system.DATA, mode=0o700, exist_ok=True)
        with open(FONT, "w") as f:
            f.write(f"{new:g}\n")
    print(f"font_size {new:g}")
    address = addons.engine_address()
    if address:
        done = subprocess.run([KITTEN, "@", "--to", address, "set-font-size", "--all", f"{new:g}"],
                              capture_output=True, text=True)
        if done.returncode == 0:
            return 0
    print("Saved for the next login. To change it now as well, allow control of panes in\n"
          "kilix-os config, Add-ons; or press Ctrl+Shift+= and Ctrl+Shift+- in Kilix.", file=sys.stderr)
    return 0


def valid_step(text):
    try:
        step = float(text)
    except ValueError:
        return None
    return step if 0 < step <= 100 else None


# --- pane recordings ----------------------------------------------------------

def set_recording(on):
    if on:
        os.makedirs(system.DATA, mode=0o700, exist_ok=True)
        open(RECORD, "w").close()
    else:
        try:
            os.unlink(RECORD)
        except FileNotFoundError:
            pass


def store():
    return os.environ.get("KILIX_TRANSCRIPT_DIR") or STORE


def live_sessions():
    """Broker sessions still running: their recordings are being written."""
    try:
        done = subprocess.run([BROKER, "list"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return {line.split("\t")[0] for line in done.stdout.splitlines() if line} if done.returncode == 0 else None


def recordings():
    """(modified, size, id, label) of each recording, newest first."""
    found = []
    try:
        names = os.listdir(store())
    except OSError:
        return []
    for name in names:
        if not name.endswith(".log"):
            continue
        try:
            st = os.stat(os.path.join(store(), name))
        except OSError:
            continue
        meta = system.settings(os.path.join(store(), name[:-4] + ".meta"))
        found.append((st.st_mtime, st.st_size, name[:-4], meta.get("cmd") or meta.get("cwd") or ""))
    return sorted(found, reverse=True)


def valid_id(text):
    return re.fullmatch(r"[A-Za-z0-9._-]{1,64}", text) and text not in (".", "..")


def transcript_command(argv):
    usage = ("usage: kilix transcript [list | view ID | show ID | path [ID] | on | off | prune]\n"
             "  list   recorded panes, newest first\n"
             "  view   read one as text in a pager\n"
             "  show   write one as it was recorded, control codes and all\n"
             "  on     record the output of every new pane, from the next login\n"
             "  off    stop recording from the next login; recordings stay until removed\n"
             "  prune  remove the oldest finished recordings over 64 MB")
    word, rest = (argv[0], argv[1:]) if argv else ("list", [])
    if word in ("-h", "--help", "help"):
        print(usage)
        return 0
    if word in ("list", "ls") and not rest:
        on = os.path.exists(RECORD)
        print(f"Recording: {'on' if on else 'off'}" + ("" if on else ". Turn it on with: kilix transcript on"))
        print(f"Folder: {store()}")
        for when, size, name, label in recordings():
            print(f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(when))}  {system.size(size):>8}  "
                  f"{name}  {label[:60]}")
        return 0
    if word in ("on", "off") and not rest:
        set_recording(word == "on")
        if word == "on":
            print("Panes opened after the next login are recorded, up to 4 MB each and 64 MB in all.\n"
                  f"Everything shown in them is kept in {store()}, readable only by you.")
        else:
            print("Recording stops at the next login. Remove recordings with: kilix transcript prune --all")
        return 0
    if word == "prune" and rest in ([], ["--all"]):
        removed = prune(0 if rest else BUDGET)
        print(f"Removed {removed} recording{'s' if removed != 1 else ''}.")
        return 0
    if word == "path" and len(rest) <= 1:
        if rest and not valid_id(rest[0]):
            return bad_id(rest[0])
        print(os.path.join(store(), f"{rest[0]}.log") if rest else store())
        return 0
    if word in ("view", "show", "cat") and len(rest) == 1:
        name = rest[0].removesuffix(".log")
        if not valid_id(name):
            return bad_id(name)
        path = os.path.join(store(), f"{name}.log")
        if not os.path.isfile(path):
            say(f"no recording {name}. kilix transcript list shows them.")
            return 1
        if word == "view":
            os.execvp("python3", ["python3", VIEWER, store(), name])
        # A recording is raw terminal output; into a terminal it would run it.
        if sys.stdout.isatty():
            say("show writes raw terminal output; use kilix transcript view, or pipe it (| less -R)")
            return 2
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                sys.stdout.buffer.write(chunk)
        return 0
    print(usage, file=sys.stderr)
    return 2


def bad_id(text):
    say(f"not a recording name: {text!r}")
    return 2


def prune(budget):
    """Remove finished recordings, oldest first, until the rest fit the budget."""
    live = live_sessions()
    if live is None:
        return 0    # cannot tell which are being written
    removed, kept = 0, 0
    for _when, size, name, _label in recordings():
        if name in live or kept + size <= budget:
            kept += size
            continue
        for suffix in (".log", ".meta"):
            try:
                os.unlink(os.path.join(store(), name + suffix))
            except FileNotFoundError:
                pass
        removed += 1
    return removed


# --- the guides -------------------------------------------------------------

def help_search(argv):
    program = addons.path_of("kilix-help-llm")
    if not program:
        say("searching the Kilix guides needs the Help add-on: kilix app install kilix-help-llm")
        return 1
    if not argv:
        print("usage: kilix help-search WORDS", file=sys.stderr)
        return 2
    os.execve(program, [program, "lookup", *argv], addons.environment())
