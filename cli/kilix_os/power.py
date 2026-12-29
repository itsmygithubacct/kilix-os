"""kilix-os power-management."""
import glob
import os
import subprocess

from . import distro, system
from .ui import Row

CONF = f"{system.DATA}/power.conf"
# As in session/kilix-os-idle, which reads the file.
DEFAULTS = {"SCREENSAVER": "5", "SCREENSAVER_PICK": "0",
            "LOCK_AFTER": "0", "LOCK_ON_SLEEP": "0", "SLEEP_BATTERY": "0", "SLEEP_AC": "0"}
LOGIND = "/etc/systemd/logind.conf.d/50-kilix-os.conf"
ACTIONS = [("suspend", "Sleep"), ("lock", "Lock the screen"), ("ignore", "Do nothing"),
           ("hibernate", "Hibernate"), ("poweroff", "Power off")]
PHRASE = dict(ACTIONS, reboot="Restart")
# logind's own defaults. The plugged-in lid follows the battery one until set.
LID = [("HandleLidSwitch", "Lid closed, on battery", "suspend"),
       ("HandleLidSwitchExternalPower", "Lid closed, plugged in", None),
       ("HandleLidSwitchDocked", "Lid closed, external screen", "ignore"),
       ("HandlePowerKey", "Power button", "poweroff")]
MINUTES = [("0", "Never")] + [(str(n), f"After {n} minute{'s' * (n > 1)}")
                               for n in (1, 2, 5, 10, 15, 30, 60)]

SAVERS = [("0", "A random one"), ("1", "Flames of hell"), ("2", "Matrix rain")]


def battery():
    for supply in sorted(glob.glob("/sys/class/power_supply/*")):
        if system.read(f"{supply}/type") == "Battery" and system.read(f"{supply}/scope") != "Device":
            level, state = system.read(f"{supply}/capacity"), system.read(f"{supply}/status")
            return f"{level}%, {state.lower()}" if level else state.lower()
    return "none"


def can_hibernate():
    return system.out("busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1",
                      "org.freedesktop.login1.Manager", "CanHibernate") == 's "yes"'


def in_force(key):
    """What logind does now, whichever file says so. "" when it follows another setting."""
    found = system.out("busctl", "get-property", "org.freedesktop.login1", "/org/freedesktop/login1",
                       "org.freedesktop.login1.Manager", key)
    return found[3:-1] if found.startswith('s "') else ""


def backlight():
    for path in sorted(glob.glob("/sys/class/backlight/*")):
        try:
            return os.path.basename(path), int(system.read(f"{path}/brightness")), \
                int(system.read(f"{path}/max_brightness"))
        except ValueError:
            continue
    return None


def wifi():
    for path in sorted(glob.glob("/sys/class/net/*/wireless")):
        return path.split("/")[4]
    return None


def lock_problem():
    """Why locking would be wrong now, or "" when it is fine."""
    if distro.FEDORA and not system.have("physlock"):
        return "Install physlock first. It comes with the kilix-os release."
    if not (system.have("physlock") and system.have("swayidle")):
        return "Install physlock and swayidle first: kilix-os config, Packages."
    if system.has_password() is False:
        return f"{system.USER} has no password, so a locked screen could not be opened."
    return ""


def lock():
    """Lock the machine's own screen. Returns an error text or ""."""
    if problem := lock_problem():
        return problem
    found = system.session()
    if not found:
        return f"{system.USER} is not logged in at this machine's screen."
    if not system.out("pgrep", "-u", system.USER, "-x", "swayidle"):
        return "The lock watcher is not running. Log out and in again, or restart."
    done = subprocess.run(["loginctl", "lock-session", found], capture_output=True, text=True)
    return done.stderr.strip()


def watcher_again():
    """The watcher reads its settings when it starts; the session restarts it."""
    subprocess.run(["pkill", "-u", system.USER, "-x", "swayidle"], check=False)


def rows():
    saved = {**DEFAULTS, **system.settings(CONF)}
    logind = system.settings(LOGIND)
    page = [Row("Battery", battery())]

    def lid(key, label, fallback):
        now = in_force(key) or logind.get(key) or fallback or \
            in_force("HandleLidSwitch") or logind.get("HandleLidSwitch") or "suspend"

        def change(screen):
            options = [a for a in ACTIONS if a[0] != "hibernate" or can_hibernate()]
            value = screen.choose(label, options, now)
            if value == "lock" and (problem := lock_problem()):
                screen.show("Not changed", [problem])
            elif value:
                system.admin(screen, "power", key, value)
        return Row(label, PHRASE.get(now, now), change,
                   "Applies to the whole machine. Asks for your password.")
    page += [lid(*item) for item in LID]

    def own(key, label, options, note):
        def change(screen):
            value = screen.choose(label, options, saved[key], note)
            if value is None:
                return
            if key.startswith("LOCK") and value != "0" and (problem := lock_problem()):
                screen.show("Not changed", [problem])
                return
            system.save(CONF, {**saved, key: value})
            watcher_again()
            screen.status = "Saved."
        return Row(label, dict(options).get(saved[key], f"After {saved[key]} minutes"), change, note)
    page += [
        own("SCREENSAVER", "Screensaver when idle", MINUTES,
            "Any key or pointer use ends it. It waits while sound is playing."),
        own("SCREENSAVER_PICK", "Which screensaver", SAVERS, ""),
        own("LOCK_AFTER", "Lock when idle", MINUTES, "Idle means no key or pointer use at this screen."),
        own("LOCK_ON_SLEEP", "Lock when going to sleep", [("0", "No"), ("1", "Yes")],
            "The password is asked for when the machine wakes."),
        own("SLEEP_BATTERY", "Sleep when idle, on battery", MINUTES,
            "Idle means no key or pointer use at this screen. Remote logins do not count."),
        own("SLEEP_AC", "Sleep when idle, plugged in", MINUTES,
            "Idle means no key or pointer use at this screen. Remote logins do not count."),
    ]

    if light := backlight():
        name, now, top = light

        def brightness(screen):
            value = screen.choose("Screen brightness", [(n, f"{n}%") for n in range(100, 0, -10)],
                                  round(now * 10 / top) * 10)
            if value:
                done = subprocess.run(
                    ["busctl", "call", "org.freedesktop.login1",
                     "/org/freedesktop/login1/session/auto", "org.freedesktop.login1.Session",
                     "SetBrightness", "ssu", "backlight", name, str(max(1, top * value // 100))],
                    capture_output=True, text=True)
                screen.status = done.stderr.strip()
        page.append(Row("Screen brightness", f"{now * 100 // top}%", brightness))

    if dev := wifi():
        link = system.read(f"/sys/class/net/{dev}/device/link/l1_aspm")
        if link:
            def toggle_link(screen):
                value = screen.choose("Wi-Fi card: link power saving", [("on", "On"), ("off", "Off")],
                                      "on" if link == "1" else "off",
                                      "Turn it off if the card drops out until a restart.")
                if value:
                    system.admin(screen, "wifi-link", value)
            page.append(Row("Wi-Fi card: link power saving", "On" if link == "1" else "Off", toggle_link,
                            "Saves a little power. Turn it off if the card drops out until a restart."))
        radio = system.read("/etc/NetworkManager/conf.d/80-kilix-os-wifi.conf")
        state = "Off" if "powersave=2" in radio else "On" if "powersave=3" in radio else "System default"

        def toggle_radio(screen):
            value = screen.choose("Wi-Fi radio: power saving", [("on", "On"), ("off", "Off")], state.lower(),
                                  "Off answers faster and uses more battery.")
            if value:
                system.admin(screen, "wifi-radio", value, done="Saved. It applies when Wi-Fi next connects.")
        page.append(Row("Wi-Fi radio: power saving", state, toggle_radio,
                        "Off answers faster and uses more battery."))

    def screensaver_now(screen):
        screen.run([f"{system.LIB}/kilix-os-idle", "screensaver"], pause=False, done="")

    def lock_now(screen):
        screen.status = lock() or "Locked."

    def machine(verb, title):
        def act(screen):
            if screen.confirm(title, ["Programs that are still running are stopped."]
                              if verb != "suspend" else ["Sleep now?"]):
                screen.run(["systemctl", verb], pause=False, done="")
        return Row(title, "", act)
    return page + [Row("Screensaver now", "", screensaver_now), Row("Lock now", "", lock_now), machine("suspend", "Sleep now"),
                   machine("reboot", "Restart"), machine("poweroff", "Power off")]
