"""Kilix Ask: a direct answer when there is one, else a job for Needle."""
import os
import subprocess
import sys

from . import addons, notices, system

ANSWERS = os.environ.get("KILIX_OS_ANSWERS", "/usr/lib/kilix-ask")
NEEDLE = os.environ.get("KILIX_OS_NEEDLE", "/usr/share/kilix-needle/kilix-needle")
USAGE = "usage: kilix ask [--yes] [--repl] [--] [REQUEST...]"
HELP = USAGE + """

Questions about the time, sums, units, this computer, its files and network,
and the weather are answered directly. Other requests are shown as a plan,
which runs only after you type yes.

  kilix ask "what's using the most memory?"
  kilix ask "find pdf files in Downloads"
  kilix ask "remind me in 10 minutes to stretch"
  kilix ask "what can you do?"   lists every kind of question

  --yes    act without the yes/no prompt
  --repl   keep asking until exit, quit or the end of input

With no request, it asks for one. Exit status: 0 answered or done, 1 not, 2 usage."""


def environment():
    """What these programs expect a full Kilix to set."""
    return {"KITTY_LISTEN_ON": "off", **addons.environment(), "KILIX_KITTEN": addons.SHIM,
            "KILIX_VOLUME_BIN": f"{system.LIB}/kilix-os-volume", "KILIX_APP_ID": "kilix-needle",
            "KILIX_APP_SURFACE": "current"}


def run(*argv):
    try:
        return subprocess.run(argv, env=environment()).returncode
    except KeyboardInterrupt:
        print(file=sys.stderr)
        return 1


def dispatch(text, yes):
    """Answer or do one request. Returns 0 or 1."""
    reminder = notices.parse(text)
    if reminder:
        return notices.remind(*reminder)
    status = run(f"{ANSWERS}/answer", text)
    if status == 4:
        program = addons.path_of("kilix-help-llm")
        if program:
            return min(run(program, "lookup", text), 1)
        print("This is a question for the Kilix guides. To search them here, install Help with:\n"
              "  kilix app install kilix-help-llm", file=sys.stderr)
        return 1
    if status == 3:
        status = run(NEEDLE, "ask", "--yes" if yes else "--interactive",
                     "--commands-backend", "grammar", "--", text)
        if status == 3:
            print('kilix ask: nothing here answers or does this. "kilix ask help" lists what Ask answers.',
                  file=sys.stderr)
    return 1 if status else 0


def prompt():
    """One line from the user, or None at the end of input."""
    try:
        if sys.stdin.isatty():
            import readline  # noqa: F401  line editing for input()
            return input("Ask Kilix: ")
        return sys.stdin.readline() or None
    except (EOFError, KeyboardInterrupt):
        print(file=sys.stderr)
        return None


def installed():
    missing = [p for p, path in (("kilix-ask", f"{ANSWERS}/answer"), ("kilix-needle", NEEDLE))
               if not os.access(path, os.X_OK)]
    if missing:
        print(f"kilix ask needs the package {' and '.join(missing)}, from the kilix-os release.", file=sys.stderr)
    return not missing


def main(argv):
    yes = repl = False
    words = list(argv)
    while words and words[0].startswith("-"):
        option = words.pop(0)
        if option == "--":
            break
        if option in ("-h", "--help"):
            print(HELP)
            return 0
        if option == "--yes":
            yes = True
        elif option == "--repl":
            repl = True
        else:
            print(USAGE, file=sys.stderr)
            return 2
    if not installed():
        return 1
    text = " ".join(words).strip()
    status, asked = 0, False
    while True:
        if not text:
            line = prompt()
            if line is None:
                if not asked and not sys.stdin.isatty():
                    print(USAGE, file=sys.stderr)
                    return 2
                return status
            text = line.strip()
        if text:
            if repl and text.lower() in ("exit", "quit"):
                return 0 if sys.stdin.isatty() else status
            status, asked = dispatch(text, yes), True
            text = ""
        if asked and not repl:
            return status


def weather(argv):
    if not installed():
        return 1
    return run(sys.executable, "-B", f"{ANSWERS}/config/kilix_weather.py", *argv)
