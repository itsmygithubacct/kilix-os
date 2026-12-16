"""A list of settings on a full screen: the one kind of page kilix-os has.

A page is a function that returns rows. It is called again after every action,
so the screen always shows what the system says now.
"""
import curses
import subprocess
from dataclasses import dataclass
from typing import Callable, Optional

BACK = object()


@dataclass
class Row:
    label: str
    value: str = ""
    action: Optional[Callable] = None   # None: the row only informs
    note: str = ""


def text_page(title, rows):
    """The same page as plain text, for --print and the tests."""
    width = max((len(r.label) for r in rows if r.value), default=0)
    return "\n".join([title, ""] + [f"  {r.label:<{width}}  {r.value}".rstrip() for r in rows])


class Screen:
    def __init__(self, window):
        self.w = window
        self.status = ""
        curses.curs_set(0)
        window.keypad(True)
        curses.set_escdelay(50)
        self.accent = self.dim = curses.A_NORMAL
        if curses.has_colors():
            curses.use_default_colors()
            curses.init_pair(1, curses.COLOR_YELLOW, -1)
            curses.init_pair(2, curses.COLOR_CYAN, -1)
            self.accent, self.dim = curses.color_pair(1), curses.color_pair(2)
        curses.mousemask(curses.BUTTON1_CLICKED | curses.BUTTON1_PRESSED
                         | curses.BUTTON4_PRESSED | curses.BUTTON5_PRESSED)
        curses.mouseinterval(0)

    def put(self, y, x, text, attr=0):
        height, width = self.w.getmaxyx()
        if 0 <= y < height and x < width - 1:
            self.w.addnstr(y, x, text, width - x - 1, attr)

    def frame(self, title, keys):
        self.w.erase()
        height, _ = self.w.getmaxyx()
        self.put(0, 1, title, self.accent | curses.A_BOLD)
        self.put(height - 1, 1, keys, self.dim)

    def list(self, title, rows, at=0, keys="Up/Down move   Enter change   Esc back   q quit"):
        """Let the user pick a row. Returns its index, or None for back."""
        usable = [i for i, r in enumerate(rows) if r.action]
        if usable and at not in usable:
            at = min(usable, key=lambda i: abs(i - at))
        top = 0
        while True:
            height, _ = self.w.getmaxyx()
            space = max(1, height - 6)
            top = max(0, min(top, at), at - space + 1)
            self.frame(title, keys)
            column = max((len(r.label) for r in rows if r.value), default=0) + 5
            for n, row in enumerate(rows[top:top + space]):
                here = top + n == at and row.action
                attr = curses.A_REVERSE if here else (0 if row.action else self.dim)
                self.put(2 + n, 2, f" {row.label:<{column - 4}}", attr)
                self.put(2 + n, column + 1, row.value, curses.A_BOLD if here else attr)
            if rows:
                self.put(height - 3, 2, rows[at].note, self.dim)
            self.put(height - 2, 2, self.status, self.accent)
            self.w.refresh()
            key = self.w.getch()
            if key == curses.KEY_RESIZE or key == -1:
                continue
            self.status = ""
            if key in (ord("q"), ord("Q")):
                raise SystemExit(0)
            if key in (27, curses.KEY_LEFT, curses.KEY_BACKSPACE, 127):
                return None
            if key == curses.KEY_MOUSE:
                try:
                    _, _, y, _, button = curses.getmouse()
                except curses.error:
                    continue
                if button & curses.BUTTON4_PRESSED:
                    key = curses.KEY_UP
                elif button & curses.BUTTON5_PRESSED:
                    key = curses.KEY_DOWN
                else:
                    hit = y - 2 + top
                    if 0 <= y - 2 < space and hit in usable:
                        if hit == at:
                            return at
                        at = hit
                    continue
            if not usable:
                continue
            place = usable.index(at)
            if key in (curses.KEY_UP, ord("k")):
                at = usable[max(0, place - 1)]
            elif key in (curses.KEY_DOWN, ord("j"), 9):
                at = usable[min(len(usable) - 1, place + 1)]
            elif key == curses.KEY_HOME:
                at = usable[0]
            elif key == curses.KEY_END:
                at = usable[-1]
            elif key in (10, 13, curses.KEY_ENTER, curses.KEY_RIGHT, ord(" ")):
                return at

    def page(self, title, build):
        at = 0
        while True:
            rows = build()
            at = self.list(title, rows, min(at, max(0, len(rows) - 1)))
            if at is None or rows[at].action(self) is BACK:
                return

    def choose(self, title, options, current=None, note=""):
        """Pick one of [(value, label)]. Returns the value, or None."""
        rows = [Row(label, "current" if value == current else "", lambda s: None, note)
                for value, label in options]
        start = next((i for i, (v, _) in enumerate(options) if v == current), 0)
        at = self.list(title, rows, start, "Up/Down move   Enter choose   Esc cancel")
        return None if at is None else options[at][0]

    def confirm(self, title, lines, yes="Yes, do it"):
        rows = [Row(line) for line in lines] + [Row("")]
        rows += [Row("Cancel", "", lambda s: None), Row(yes, "", lambda s: None)]
        at = self.list(title, rows, len(rows) - 2, "Up/Down move   Enter choose   Esc cancel")
        return at == len(rows) - 1

    def show(self, title, lines):
        rows = [Row(line, "", lambda s: None) for line in lines]
        self.list(title, rows, 0, "Up/Down scroll   Esc back")

    def ask(self, title, prompt, initial=""):
        """One line of text, or None."""
        text = initial
        curses.curs_set(1)
        try:
            while True:
                self.frame(title, "Enter accept   Esc cancel")
                self.put(2, 2, prompt)
                self.put(4, 2, "> " + text, curses.A_BOLD)
                self.w.refresh()
                key = self.w.getch()
                if key == 27:
                    return None
                if key in (10, 13, curses.KEY_ENTER):
                    return text.strip() or None
                if key in (curses.KEY_BACKSPACE, 127, 8):
                    text = text[:-1]
                elif 32 <= key < 127 and len(text) < 200:
                    text += chr(key)
        finally:
            curses.curs_set(0)

    def run(self, argv, done="Done.", pause=True, env=None):
        """Run a command on the normal screen, where sudo can ask for a password."""
        curses.endwin()
        print("\033[2J\033[H", end="", flush=True)
        try:
            status = subprocess.run(argv, env=env).returncode
        except KeyboardInterrupt:
            status = 130
        except OSError as error:
            print(error)
            status = 127
        if pause or status:
            try:
                input(f"\n{'Finished.' if not status else f'This did not work (status {status}).'}"
                      " Press Enter to go back. ")
            except (EOFError, KeyboardInterrupt):
                pass
        # The first refresh after endwin() takes the screen back. Draw all of it.
        self.w.clearok(True)
        self.w.refresh()
        self.status = done if not status else "That did not work."
        return status == 0


def start(title, build):
    curses.wrapper(lambda window: Screen(window).page(title, build))
