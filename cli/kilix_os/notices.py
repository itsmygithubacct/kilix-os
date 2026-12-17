"""Notifications: the list, sending one, reminders and settings."""
import datetime
import json
import os
import re
import subprocess
import sys
import time

from . import system
from .ui import BACK, Row

CONF = f"{system.DATA}/notify.conf"
DEFAULTS = {"QUIET": "0", "BATTERY": "15", "WIFI": "1"}
NAME, PATH = "org.freedesktop.Notifications", "/org/freedesktop/Notifications"
OWN = "io.github.itsmygithubacct.KilixOS.Notices"
REMINDER = "kilix-reminder-"


def runtime():
    return os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"


def call(interface, method, *args):
    """One call to the service, which the bus starts when needed. Returns an error text or ""."""
    done = subprocess.run(["busctl", "--user", "--quiet", "call", "--", NAME, PATH, interface, method, *args],
                          env={**os.environ, "XDG_RUNTIME_DIR": runtime()}, capture_output=True, text=True)
    return done.stderr.strip()


def send(title, body="", urgency=1, app="kilix-os"):
    return call(NAME, "Notify", "susssasa{sv}i", app, "0", "", title, body, "0", "1", "urgency", "y", str(urgency), "-1")


def items():
    try:
        with open(f"{runtime()}/kilix-notices/list.json", encoding="utf-8") as f:
            return sorted(json.load(f)["items"], key=lambda i: -i["time"])
    except (OSError, ValueError, KeyError, TypeError):
        return []


def rows():
    """The list, newest first."""
    def one(item):
        def act(screen):
            buttons = [(k, v if v.strip() and k != "default" else "Open") for k, v in item["actions"]]
            lines = [Row(line) for line in [item["app"], "", *item["body"].splitlines(), ""]]
            lines += [Row(label, "", lambda s: None) for _, label in buttons] + [Row("Remove", "", lambda s: None)]
            at = screen.list(item["title"], lines, len(lines) - 1 - len(buttons),
                             "Up/Down move   Enter choose   Esc back")
            if at is None:
                return None
            chosen = at - (len(lines) - 1 - len(buttons))
            if chosen < len(buttons):
                call(OWN, "Invoke", "us", str(item["id"]), buttons[chosen][0])
                return BACK     # what it opens is behind this list
            call(OWN, "Dismiss", "u", str(item["id"]))
            return None
        stamp = time.strftime("%H:%M", time.localtime(item["time"]))
        first = item["body"].splitlines()[0] if item["body"] else ""
        return Row(f"{stamp}  {item['title'][:34]}", first, act, "Enter opens it.")
    found = [one(i) for i in items()]

    def clear(_screen):
        call(OWN, "Clear")
    return found + [Row(""), Row("Remove all", "", clear)] if found else [Row("No notifications.")]


def show():
    if items():
        call(OWN, "MarkRead")
    from . import ui
    ui.start("Notifications", rows)


def settings_rows():
    saved = {**DEFAULTS, **system.settings(CONF)}

    def own(key, label, options, note):
        def change(screen):
            value = screen.choose(label, options, saved[key], note)
            if value is not None:
                system.save(CONF, {**saved, key: value})
                screen.status = "Saved."
        return Row(label, dict(options).get(saved[key], saved[key]), change, note)

    def cancel(unit, text):
        def act(screen):
            if screen.confirm("Cancel this reminder?", [text], "Cancel the reminder"):
                stop(unit)
        return act
    page = [own("QUIET", "Show messages in the top bar", [("0", "Yes"), ("1", "Only urgent ones")],
                "The others still wait in the list behind the bell."),
            own("BATTERY", "Low battery warning", [("0", "Off")] + [(str(n), f"At {n}%") for n in (10, 15, 20, 30)],
                "A second, urgent one comes at 5%."),
            own("WIFI", "Warn when Wi-Fi drops", [("1", "Yes"), ("0", "No")], "And say when it is back."),
            Row(""), Row("Reminders", "" if reminders() else "none")]
    return page + [Row(f"  {when:%a %H:%M}  {text}", "", cancel(unit, text), "Enter cancels it.")
                   for unit, when, text in reminders()]


# --- reminders: one-off timers of the user's systemd, gone after a restart

UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
AMOUNT = r"(?:(?P<n>\d{1,4})|an?|one) ?(?P<unit>s|m|h|d)(?:ec(?:ond)?s?|in(?:ute)?s?|(?:ou)?rs?|ays?)?"
CLOCK = r"(?P<hour>\d{1,2})(?::(?P<minute>\d\d))? ?(?P<half>am|pm)?"
REQUEST = re.compile(
    r"(?:please )?(?:remind me|set (?:an? |the )?(?P<kind>alarm|timer|reminder))"
    rf"(?: (?:to|about|that) (?P<before>.+?))?(?: (?:in|for) {AMOUNT}| (?:at|for) {CLOCK})"
    r"(?:(?: to| about| that|:) (?P<after>.+))?", re.I)


def parse(text, now=None):
    """(when, what) for a whole request such as "remind me in 10 minutes to stretch", or None."""
    match = REQUEST.fullmatch(" ".join(text.split()).rstrip(".!?"))
    if not match:
        return None
    now = now or datetime.datetime.now()
    if match["unit"]:
        when = now + datetime.timedelta(seconds=int(match["n"] or 1) * UNITS[match["unit"].lower()])
    elif (match["kind"] or "").lower() == "timer" and not (match["minute"] or match["half"]):
        return None     # "a timer for 10": ten of what?
    else:
        hour, minute = int(match["hour"]), int(match["minute"] or 0)
        half = (match["half"] or "").lower()
        if half:
            if not 1 <= hour <= 12:
                return None
            hour = hour % 12 + (12 if half == "pm" else 0)
        if hour > 23 or minute > 59:
            return None
        when = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if when <= now:
            when += datetime.timedelta(days=1)
    what = match["after"] or match["before"] or {"alarm": "Alarm", "timer": "Time is up"}.get(
        (match["kind"] or "").lower(), "Reminder")
    return when, what


def user(*argv):
    return subprocess.run(argv, env={**os.environ, "XDG_RUNTIME_DIR": runtime()}, capture_output=True, text=True)


def remind(when, what):
    """Set one. Returns an exit status."""
    if when <= datetime.datetime.now():
        print("kilix: that time has passed", file=sys.stderr)
        return 1
    done = user("systemd-run", "--user", "--quiet", "--collect",
                "--expand-environment=no", f"--unit={REMINDER}{time.time_ns()}",
                f"--on-calendar={when:%Y-%m-%d %H:%M:%S}", "--timer-property=AccuracySec=1s",
                f"--description={what}", "--", f"{system.LIB}/kilix-os", "notify", "--urgent", "--", "Reminder", what)
    if done.returncode:
        print(f"kilix: not set: {done.stderr.strip()}", file=sys.stderr)
        return 1
    day = "" if when.date() == datetime.date.today() else f"{when:%A} "
    print(f"Reminder set for {day}{when:%H:%M}: {what}")
    print("It shows in the top bar, without a sound. A restart of the machine cancels it.")
    return 0


def reminders():
    """[(unit, when, text)] still to come, soonest first."""
    done = user("systemctl", "--user", "show", "--property=Id,Description,NextElapseUSecRealtime",
                f"{REMINDER}*.timer")
    found = []
    for block in done.stdout.split("\n\n"):
        fields = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        # Local time, such as "Thu 2026-12-17 01:22:57 UTC".
        stamp = fields.get("NextElapseUSecRealtime", "").split()
        if len(stamp) >= 3:
            found.append((fields["Id"], datetime.datetime.fromisoformat(" ".join(stamp[1:3])), fields["Description"]))
    return sorted(found, key=lambda r: r[1])


def stop(unit):
    user("systemctl", "--user", "stop", unit)


def remind_command(argv):
    if not argv:
        for _, when, text in reminders():
            print(f"{when:%a %H:%M}  {text}")
        if not reminders():
            print('No reminders. Set one with: kilix remind in 10 minutes to stretch')
        return 0
    found = parse("remind me " + " ".join(argv))
    if not found:
        print("usage: kilix remind in 10 minutes to TEXT\n       kilix remind at 17:30 to TEXT", file=sys.stderr)
        return 2
    return remind(*found)


def notify_command(argv):
    urgency = 1
    words = list(argv)
    while words and words[0].startswith("--"):
        option = words.pop(0)
        if option == "--":
            break
        if option not in ("--urgent", "--low"):
            words = []
            break
        urgency = 2 if option == "--urgent" else 0
    if not 1 <= len(words) <= 2 or not words[0].strip():
        print("usage: kilix notify [--urgent | --low] [--] TITLE [TEXT]", file=sys.stderr)
        return 2
    problem = send(*words, urgency=urgency)
    if problem:
        print(f"kilix: not sent: {problem}", file=sys.stderr)
    return 1 if problem else 0
