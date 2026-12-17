#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-only
"""Answer one request directly, with the readers Kilix Ask tries first.

    answer REQUEST

Status 0: answered. 1: understood, but it failed. 2: usage. 3: not a request
these readers know. 4: a how-to question, for a documentation search.

The `kilix` launcher starts each reader as its own program. On a slow processor
that takes seconds, so here they share one.
"""
import importlib
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "config"))

READERS = ("weather", "calc", "facts", "sensors", "volume", "local", "alarm", "when", "self", "machine",
           "tools", "about")


def main(argv):
    text = " ".join(argv)
    if not text.strip():
        print("usage: answer REQUEST", file=sys.stderr)
        return 2
    import kilix_about
    # What Ask lists as possible: leave out what only full Kilix does.
    head, kilix, _ = kilix_about.CAPABILITIES.partition("  Kilix            ")
    if kilix:
        kilix_about.CAPABILITIES = head + (
            "  Kilix            what tabs are open? / what's the shortcut for a new tab?\n\n"
            "These change something, and say so: set the volume to 30, set the\n"
            "brightness to 40.\n\n"
            "Anything else goes to Needle, which shows a plan and acts only on a typed\n"
            "yes: split right, close the other panes, find pdf files in Downloads.\n"
            "Questions and requests about panes need remote control, which is off until\n"
            "you allow it in: kilix-os config, Add-ons.\n\n"
            "kilix ask --repl stays open for more questions.")
    kilix_about.ABOUT_KILIX = kilix_about.ABOUT_KILIX.replace(", and the desktop shell of Plebian-OS", "")
    import kilix_asktext
    plain = kilix_asktext.clean(text).strip() or text
    for name in READERS:
        try:
            status = importlib.import_module(f"kilix_{name}").main(["--ask", plain])
        except (ImportError, FileNotFoundError) as error:
            print(f"kilix ask: this needs full Kilix ({error})", file=sys.stderr)
            return 1
        if status != 3:
            return status if status in (0, 1, 2, 4) else 1
    return 3


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
