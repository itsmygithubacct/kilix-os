"""kilix-os config."""
import glob
import os
import socket

from . import addons, distro, extras, notices, power, sizer, system
from .ui import Row

REMOTE = f"{system.DATA}/remote-control"
# command, Debian package, purpose
BASE = [("/usr/bin/cage", "cage", "shows Kilix full-screen"),
        ("/usr/bin/tmux", "tmux", "terminal sessions"),
        ("/usr/bin/nmtui", distro.package("network-manager"), "Wi-Fi and networks"),
        ("/usr/bin/pactl", "pulseaudio-utils", "volume"),
        ("/usr/bin/swayidle", "swayidle", "screensaver, idle lock and sleep"),
        (distro.KANA, distro.package("fonts-vlgothic"), "Japanese font, for the Matrix rain"),
        (distro.GI, distro.package("python3-gi"), "notifications"),
        ("/usr/sbin/plymouthd", "plymouth", "boot picture")]
KILIX = [("/usr/lib/kilix/engine/bin/kitty", "kilix-engine", "the terminal"),
         ("/usr/lib/kilix/native/kitty-pty-broker", "kilix-native", "keeps shells alive"),
         ("/usr/bin/kilix-volume", "kilix-volume", "volume mixer"),
         ("/usr/bin/kilix-voiced", "kilix-dictation", "dictation and reading aloud"),
         ("/usr/bin/tb", "tmux-cli", "the tb command"),
         ("/usr/lib/kilix-ask/answer", "kilix-ask", "kilix ask: direct answers"),
         ("/usr/share/kilix-needle/kilix-needle", "kilix-needle", "kilix ask: plans and actions"),
         ("/usr/share/kilix-content", "kilix-content", "add-ons"),
         ("/usr/bin/plebian-model-sizer", "plebian-model-sizer", "the model sizer")]
# Fedora has no physlock of its own, so the release carries one.
(KILIX if distro.FEDORA else BASE).append(("/usr/bin/physlock", "physlock", "screen lock"))
ROOT_WARNING = ["Together, automatic login and sudo without a password give full control of this",
                "machine to anyone who can reach the keyboard. No password stands in the way."]


def page(title, build):
    return lambda screen: screen.page(title, build)


def nopasswd(name=system.USER):
    """Where sudo without a password comes from: "here", "elsewhere" or ""."""
    if os.path.lexists(f"/etc/sudoers.d/kilix-os-nopasswd-{name}"):
        return "here"
    return "elsewhere" if "NOPASSWD" in system.out("sudo", "-n", "-l") and name == system.USER else ""


def login_rows():
    auto, free, me = system.autologin_user(), nopasswd(), system.USER

    def set_auto(screen):
        names = [("off", "Off: ask for a name and password")] + [(u, u) for u in system.users()]
        who = screen.choose("Log in automatically", names, auto or "off", "Applies from the next start.")
        if not who or who == (auto or "off"):
            return
        args = ["autologin", who]
        if who != "off" and nopasswd(who):
            if not screen.confirm("This would give away root", ROOT_WARNING, "Log in automatically anyway"):
                return
            args.append("--accept-nopasswd")
        system.admin(screen, *args, done="Saved. It applies from the next start.", pause=True)

    def set_free(screen):
        if free == "elsewhere":
            screen.show("Not changed", ["A rule that kilix-os did not write allows this.",
                                        "Look in /etc/sudoers and /etc/sudoers.d."])
            return
        args = ["nopasswd", me, "off" if free else "on"]
        if not free:
            if not screen.confirm(f"sudo without a password for {me}", ROOT_WARNING if auto == me else
                                  [f"Any program {me} runs could then change the whole system."],
                                  "Allow it"):
                return
            if auto == me:
                args.append("--accept-autologin")
        system.admin(screen, *args)

    splash = distro.splash_on()

    def set_splash(screen):
        system.admin(screen, "splash", "off" if splash else "on", pause=True)
    return [Row("Log in automatically", auto or "off", set_auto, "The user whose Kilix session starts with the machine."),
            Row(f"sudo without a password for {me}", "on" if free else "off", set_free),
            Row("Boot picture", "on" if splash else "off", set_splash, "Rebuilds the start-up files, which takes a minute.")]


def user_rows():
    def one(name):
        groups = system.groups_of(name)
        state = "administrator" if distro.ADMINS in groups else "ordinary user"
        return Row(name, state + (", logs in automatically" if name == system.autologin_user() else ""),
                   page(f"User {name}", lambda: details(name)))

    def details(name):
        if name not in system.users():
            return [Row("This user is gone")]
        admin = distro.ADMINS in system.groups_of(name)

        def password(screen):
            if name == system.USER:
                screen.run(["passwd"], done="Password changed.")
            else:
                system.admin(screen, "password", name, done="Password changed.", pause=True)

        def toggle(screen):
            system.admin(screen, "user-admin", name, "off" if admin else "on",
                         done="Saved. It applies when the user next logs in.")

        def delete(screen):
            what = screen.choose(f"Delete {name}", [("", "Cancel"), ("keep", "Delete the user, keep the files"),
                                                    ("all", "Delete the user and the home folder")], "")
            if what == "all" and screen.ask(f"Delete {name} and all files in the home folder",
                                            f"This cannot be undone. Type {name} to confirm:") != name:
                screen.status = "Not deleted."
                return
            if what:
                system.admin(screen, "user-del", name, *(["--remove-home"] if what == "all" else []),
                             done=f"{name} is deleted.", pause=True)
        page_rows = [Row("Change password", "", password),
                     Row("Administrator (may use sudo)", "yes" if admin else "no", toggle)]
        return page_rows + ([Row("Delete this user", "", delete)] if name != system.USER else [])

    def add(screen):
        name = screen.ask("Add a user", "Name, in lower-case letters:")
        if name:
            system.admin(screen, "user-add", name, done=f"{name} is added.", pause=True)
    return [one(u) for u in system.users()] + [Row("Add a user", "", add)]


def network_rows():
    link = system.out("nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device")
    page_rows = []
    for line in link.splitlines():
        part = line.replace("\\:", " ").split(":")
        if len(part) >= 4 and part[1] in ("wifi", "ethernet"):
            page_rows.append(Row(part[0], f"{part[2]} {part[3]}".strip()))

    def tool(*args):
        return lambda screen: screen.run(["nmtui", *args], pause=False, done="")

    def name(screen):
        new = screen.ask("Machine name", "Lower-case letters, digits and -:", socket.gethostname())
        if new and new != socket.gethostname():
            system.admin(screen, "hostname", new)
    if not system.have("nmtui"):
        return [Row("NetworkManager is not installed", "see Packages")]
    return page_rows + [
        Row("Join a Wi-Fi network", "", tool("connect"), "Pick a network and type its password."),
        Row("Saved networks", "", tool("edit"), "Change a name or password, or forget a network."),
        Row("Machine name", socket.gethostname(), name)]


def region_choice(what, title, choices, current, done):
    """Search a long list of names, then pick one."""
    def change(screen):
        word = screen.ask(title, "Part of the name, or * for all:")
        if not word:
            return
        names = [n for n in system.out(*choices).split() if word == "*" or word.lower() in n.lower()]
        if not names:
            screen.status = f"Nothing matches {word}."
            return
        value = screen.choose(title, [(n, n) for n in names], current)
        if value:
            system.admin(screen, "region", what, value, done=done)
    return change


def fedora_region_rows(zone):
    keyboard = system.settings("/etc/vconsole.conf").get("KEYMAP", "").strip('"')
    language = system.settings("/etc/locale.conf").get("LANG", "").strip('"')
    later = "Saved. It applies from the next start."
    return [Row("Time zone", zone, region_choice("timezone", "Time zone", ("timedatectl", "list-timezones"), zone, "Saved.")),
            Row("Keyboard layout", keyboard, region_choice("keyboard", "Keyboard layout", ("localectl", "list-keymaps"), keyboard, later)),
            Row("Language", language, region_choice("language", "Language", ("localectl", "list-locales"), language, later),
                "Lists the languages that are installed. Others are in the langpacks packages.")]


def region_rows():
    zone = os.path.realpath("/etc/localtime").partition("zoneinfo/")[2]
    if distro.FEDORA:
        return fedora_region_rows(zone)
    keyboard = system.settings("/etc/default/keyboard")
    locale = system.settings("/etc/default/locale") or system.settings("/etc/locale.conf")

    def setup(what, done):
        return lambda screen: system.admin(screen, "reconfigure", what, done=done)
    later = "Saved. It applies from the next start."
    return [Row("Time zone", zone, setup("tzdata", "Saved.")),
            Row("Keyboard layout", keyboard.get("XKBLAYOUT", "").strip('"'), setup("keyboard-configuration", later)),
            Row("Language", locale.get("LANG", "").strip('"'), setup("locales", later))]


def package_rows():
    missing = [p for path, p, _ in BASE if not os.path.exists(path)]

    def fix(screen):
        system.admin(screen, "packages", "base", pause=True)

    def update(screen):
        system.admin(screen, "packages", "update", pause=True)
    rows = [Row(f"Update {distro.NAME} packages", "", update, f"Runs {distro.UPDATE}, which lists the changes and asks first."),
            Row("Install missing base packages", ", ".join(missing) or "nothing is missing", fix if missing else None),
            Row("")]
    for title, group in ((f"From {distro.NAME}", BASE), ("From the kilix-os release", KILIX)):
        rows.append(Row(title))
        rows += [Row(f"  {p}", ("installed" if os.path.exists(path) else "missing") + f"   {use}")
                 for path, p, use in group]
    return rows


def remote_on():
    return os.path.exists(REMOTE)


def addon_rows():
    def toggle(screen):
        if not remote_on() and not screen.confirm("Let commands control Kilix", [
                f"Programs running as {system.USER} could then open and close panes, read them",
                "and type into them. kilix ask needs this for pane requests, and kilix split,",
                "ls, switch and font-size need it too."], "Allow it"):
            return
        if remote_on():
            os.unlink(REMOTE)
        else:
            os.makedirs(system.DATA, mode=0o700, exist_ok=True)
            open(REMOTE, "w").close()
        screen.status = "Saved. It applies at the next login or restart."
    def record(screen):
        on = os.path.exists(extras.RECORD)
        if not on and not screen.confirm("Record pane output", [
                "Everything shown in a pane opened after the next login is written to disk,",
                f"up to 4 MB a pane and 64 MB in all, readable only by {system.USER}. That",
                "includes anything secret that a program prints. Read it with kilix transcript."],
                "Record"):
            return
        extras.set_recording(not on)
        screen.status = "Saved. It applies at the next login."
    return addons.rows() + [
        Row(""),
        Row("Let commands control Kilix panes", "on" if remote_on() else "off", toggle,
            "Off by default. kilix ask can still answer questions and find files."),
        Row("Record pane output", "on" if os.path.exists(extras.RECORD) else "off", record,
            "Off by default. kilix transcript lists and shows what panes showed.")]


def rows():
    count = len(glob.glob("/etc/systemd/system/multi-user.target.wants/kilix-os@*"))
    return [Row("Login and sudo", f"automatic login {'on' if count else 'off'}", page("Login and sudo", login_rows)),
            Row("Users and passwords", ", ".join(system.users()), page("Users and passwords", user_rows)),
            Row("Wi-Fi and network", socket.gethostname(), page("Wi-Fi and network", network_rows)),
            Row("Time, keyboard and language", "", page("Time, keyboard and language", region_rows)),
            Row("Power management", power.battery(), page("Power management", power.rows)),
            Row("Notifications", "", page("Notifications", notices.settings_rows)),
            Row("Packages", "", page("Packages", package_rows)),
            Row("Add-ons", "", page("Add-ons", addon_rows)),
            Row("Models", "", page("Models", addons.model_rows)),
            Row("Model sizer", "", page("Model sizer", sizer.rows))]
