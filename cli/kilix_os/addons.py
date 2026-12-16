"""Programs and models that kilix-os can add, from the pinned Kilix catalog."""
import os
import re
import sys
from dataclasses import dataclass

from . import system
from .ui import Row

CONTENT = os.environ.get("KILIX_OS_CONTENT", "/usr/share/kilix-content/src")
DATA_HOME = os.environ.get("KILIX_DATA_HOME") or f"{system.HOME}/kilix/data"
ROOT = f"{DATA_HOME}/desktop-apps"
SHIM = f"{system.LIB}/kilix-remote"


@dataclass(frozen=True)
class Addon:
    id: str
    label: str
    use: str
    command: str


@dataclass(frozen=True)
class Model:
    id: str
    label: str
    bytes: int
    parameters: int
    needs: str                  # the add-on that runs it, or "" when built in
    install: tuple = ()         # arguments to that add-on's command
    note: str = ""


# Each of these installs and starts on a kilix-os machine without full Kilix.
ADDONS = (
    Addon("kilix-needle", "Kilix Ask", "plain requests for panes, files and system state", "kilix-os ask"),
    Addon("kilix-help-llm", "Kilix Help", "search the Kilix documentation offline", "kilix-help-llm lookup"),
    Addon("kilix-todo", "Todo", "a task list", "kilix-todo"),
    Addon("kilix-find", "Find", "search saved sources", "kilix-find"),
    Addon("kilix-graphs", "Graphs", "draw graphs and charts", "kilix-graphs"),
    Addon("kilix-pdf", "PDF viewer", "read PDF files in a pane", "kilix-pdf-viewer"),
    Addon("kilix-scheduled-task", "Scheduled tasks", "run commands on a schedule", "kilix-scheduled-task"),
    Addon("kilix-file", "File manager", "browse files", "kilix-file"),
    Addon("kilix-notepad", "Notepad", "a small text editor", "kilix-notepad"),
    Addon("kilix-calculator", "Calculator", "", "kilix-calculator"),
)
# Only models that do something in kilix-os. The larger Ask models start coding
# sessions and open Kilix apps, which needs the full `kilix` command.
MODELS = (
    Model("small-en-us", "Vosk small: dictation", 41_205_931, 0, ""),
    Model("needle2", "Needle 2: looser wording in Ask", 14_888_896, 45_000_000, "kilix-needle", ("install",),
          note="You read its license and type an agreement before it downloads."),
)


def installer():
    """The catalog and an installer, or None when kilix-content is missing."""
    if not os.path.isdir(CONTENT):
        return None
    if CONTENT not in sys.path:
        sys.path.insert(0, CONTENT)
    import kilix_content
    return kilix_content.verified_packaged_catalog(), kilix_content.Installer(ROOT)


def path_of(addon_id):
    """The installed program, or None."""
    found = installer()
    if not found:
        return None
    catalog, install = found
    spec = catalog.require(addon_id)
    return install.ready(spec)


def engine_address():
    """The running engine's control socket. A shell that outlived an engine
    still has the old engine's address, so it is looked up each time."""
    for name in re.findall(r"@(kilix-os-(\d+))$", system.read("/proc/net/unix"), re.M):
        try:
            if os.stat(f"/proc/{name[1]}").st_uid == os.getuid():
                return f"unix:@{name[0]}"
        except OSError:
            continue
    return None


def environment():
    """What Kilix would hand to an add-on it starts."""
    env = dict(os.environ)
    if address := engine_address():
        env["KITTY_LISTEN_ON"] = address
    env.update(KILIX_DATA_HOME=DATA_HOME, KILIX_CONTENT_ROOT=ROOT, KILIX_NEEDLE_KILIX=SHIM)
    return env


def install_command(addon_id):
    """Install one add-on. Runs on the normal screen: `kilix-os addon ID`."""
    found = installer()
    if not found:
        print("The kilix-content package is missing.", file=sys.stderr)
        return 1
    catalog, install = found
    known = {a.id: a for a in ADDONS}
    if addon_id not in known:
        print("Choose one of: " + ", ".join(known), file=sys.stderr)
        return 2
    if not (system.have("git") and system.have("make")):
        print("Add-ons need git and make. Install them in kilix-os config, Packages.", file=sys.stderr)
        return 1
    os.makedirs(ROOT, mode=0o700, exist_ok=True)
    try:
        program = install.ensure(catalog.require(addon_id), print)
    except Exception as error:  # the installer reports every failure this way
        print(f"Not installed: {error}", file=sys.stderr)
        return 1
    link(program)
    print(f"Installed. Start it with: {known[addon_id].command}")
    return 0


def link(program):
    """Put the program on the user's PATH, without replacing anything else there."""
    folder = os.path.expanduser("~/.local/bin")
    os.makedirs(folder, exist_ok=True)
    target = f"{folder}/{os.path.basename(program)}"
    if os.path.islink(target) and os.readlink(target).startswith(ROOT + "/"):
        os.unlink(target)
    if not os.path.lexists(target):
        os.symlink(program, target)


def model_ready(model):
    if not model.needs:
        return os.path.exists("/usr/lib/kilix-dictation/vosk/libvosk.so")
    found = installer()
    if not found:
        return False
    catalog, install = found
    spec = next((a for a in catalog.assets if a.id == model.id), None)
    return bool(spec) and os.path.isdir(install.asset_destination(spec))


def rows():
    if not installer():
        return [Row("The kilix-content package is missing", "it is in the kilix-os release")]

    def one(addon):
        ready = path_of(addon.id)

        def act(screen):
            if ready:
                screen.show(addon.label, ["Installed. Start it with:", "", f"    {addon.command}", "",
                                          f"Files: {os.path.dirname(ready)}"])
                return
            if not (system.have("git") and system.have("make")):
                if not screen.confirm("Add-ons need git and make", ["Install these two Debian packages first?"]):
                    return
                if not system.admin(screen, "packages", "addon-tools", pause=True):
                    return
            screen.run([f"{system.LIB}/kilix-os", "addon", addon.id], done=f"{addon.label} is installed.")
        return Row(addon.label, "installed" if ready else addon.use, act,
                   "Enter shows how to start it." if ready else "Enter downloads and installs it for you only.")
    return [one(a) for a in ADDONS]


def model_rows():
    from .sizer import estimates
    verdicts = estimates([(m.id, m.bytes, m.parameters) for m in MODELS if m.needs])

    def one(model):
        ready = model_ready(model)
        verdict, need = verdicts.get(model.id, ("unknown", 0))
        state = "installed" if ready else f"{system.size(model.bytes)} download, {verdict}"

        def act(screen):
            if ready:
                screen.show(model.label, ["Installed."])
                return
            program = path_of(model.needs)
            if not program:
                screen.show(model.label, ["Install its program first: Add-ons, "
                                          + next(a.label for a in ADDONS if a.id == model.needs) + "."])
                return
            if verdict != "fits" and not screen.confirm(model.label, [
                    f"The model sizer says: {verdict}. It estimates {system.size(need)} of memory.",
                    "It may run very slowly, or push other programs out of memory."], "Install it anyway"):
                return
            screen.run([program, *model.install], done="", env=environment())
        return Row(model.label, state, act, model.note)
    return [one(m) for m in MODELS] + [Row(""), Row("The model sizer lists larger models and whether they would fit here.")]


def ask(words):
    """kilix-os ask: run Kilix Ask with what it expects from a full Kilix."""
    program = path_of("kilix-needle")
    if not program:
        print("Kilix Ask is not installed. Add it with: kilix-os addon kilix-needle", file=sys.stderr)
        return 1
    os.execve(program, [program, "ask", "--commands-backend", "grammar", "--interactive", "--", *words],
              environment())
