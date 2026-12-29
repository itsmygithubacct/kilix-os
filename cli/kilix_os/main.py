"""Command line of kilix-os."""
import argparse
import os
import sys

from . import addons, ask, backup, config, extras, notices, power, sizer, system, ui

PAGES = {"config": ("kilix-os settings", config.rows, "login, users, network, packages, add-ons and models"),
         "power-management": ("Power management", power.rows, "lid, power button, screensaver, lock, sleep and Wi-Fi power"),
         "notifications": ("Notifications", notices.rows, "messages from programs, newest first"),
         "size": ("Model sizer", sizer.rows, "what this machine can run")}


def main(argv):
    p = argparse.ArgumentParser(prog="kilix-os", description="Settings and tools for the kilix-os session.")
    sub = p.add_subparsers(dest="verb", metavar="COMMAND")
    for name, (_title, _rows, text) in PAGES.items():
        s = sub.add_parser(name, help=text, aliases=["power"] if name == "power-management" else [])
        s.add_argument("--print", action="store_true", help="print the page as text and change nothing")
        s.set_defaults(page=name)
    sub.add_parser("lock", help="lock the screen now")
    sub.add_parser("addon", help="install one add-on").add_argument("id")
    sub.add_parser("ask", help="ask a question or make a plain request; also: kilix ask")
    sub.add_parser("check", help="report what is missing")
    sub.add_parser("version", help="print the version")
    sub.add_parser("notify", help="show a notification: kilix notify TITLE [TEXT]")
    sub.add_parser("remind", help="set or list reminders: kilix remind in 10 minutes to stretch")
    sub.add_parser("font-size", help="show or set the text size: kilix font-size 13")
    sub.add_parser("transcript", help="recorded pane output: kilix transcript help")
    sub.add_parser("backup", help="save or restore settings: kilix backup help")
    sub.add_parser("help-search", help="search the Kilix guides, with the Help add-on")
    # Their words are a request, so argparse must not read options out of them.
    if argv[:1] == ["ask"]:
        return ask.main(argv[1:])
    if argv[:1] == ["weather"]:
        return ask.weather(argv[1:])
    if argv[:1] == ["notify"]:
        return notices.notify_command(argv[1:])
    if argv[:1] == ["remind"]:
        return notices.remind_command(argv[1:])
    verbs = {"font-size": extras.font_command, "screen-size": extras.font_command,
             "transcript": extras.transcript_command, "transcripts": extras.transcript_command,
             "session-log": extras.transcript_command, "session-logs": extras.transcript_command,
             "backup": backup.main, "help-search": extras.help_search}
    if argv[:1] and argv[0] in verbs:
        return verbs[argv[0]](argv[1:])
    a = p.parse_args(argv)

    if a.verb is None:
        p.print_help()
        return 0
    if a.verb == "version":
        print("kilix-os", system.read("/usr/share/kilix-os/VERSION") or "development")
        return 0
    if a.verb == "check":
        os.execv(f"{system.LIB}/kilix-os-setup", ["kilix-os-setup", "check"])
    if a.verb == "lock":
        problem = power.lock()
        if problem:
            print(f"kilix-os: {problem}", file=sys.stderr)
        return 1 if problem else 0
    if a.verb == "addon":
        return addons.install_command(a.id)
    title, rows, _ = PAGES[a.page]
    if a.print or (a.page == "size" and not sys.stdout.isatty()):
        print(ui.text_page(title, rows()))
        return 0
    if os.getuid() == 0:
        print("kilix-os: run this as yourself; it asks for your password when it needs it.", file=sys.stderr)
        return 1
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("kilix-os: this needs a terminal. Use --print for plain text.", file=sys.stderr)
        return 1
    if a.page == "notifications":
        notices.show()
    else:
        ui.start(title, rows)
    return 0
