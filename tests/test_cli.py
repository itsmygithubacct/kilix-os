"""Offline tests of the kilix-os command. No root, display or engine is needed."""
import curses
import datetime
import fcntl
import json
import os
import pathlib
import pty
import pwd
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import unittest
from unittest import mock

TOP = pathlib.Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOP / "cli"))
HOME = tempfile.TemporaryDirectory()
os.environ.update(GPU_TERMINAL_HOME=HOME.name, KILIX_OS_CONTENT="/nonexistent")
from kilix_os import addons, backup, config, extras, notices, power, sizer, system, ui  # noqa: E402

ME = pwd.getpwuid(os.getuid()).pw_name


class Admin(unittest.TestCase):
    """The root helper, writing below a test directory instead of /."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = pathlib.Path(self.dir.name)
        (self.root / "etc").mkdir()

    def admin(self, *args, system="debian"):
        release = self.root / "os-release"
        release.write_text(f"ID={system}\n")
        return subprocess.run([sys.executable, TOP / "cli/kilix-os-admin", *args], text=True, capture_output=True,
                              env={**os.environ, "KILIX_OS_TEST_ROOT": self.dir.name, "KILIX_OS_RELEASE_FILE": str(release)})

    def test_power_keeps_the_other_settings(self):
        self.assertEqual(self.admin("power", "HandleLidSwitch", "lock").returncode, 0)
        self.assertEqual(self.admin("power", "HandlePowerKey", "ignore").returncode, 0)
        text = (self.root / "etc/systemd/logind.conf.d/50-kilix-os.conf").read_text()
        self.assertIn("[Login]\nHandleLidSwitch=lock\nHandlePowerKey=ignore\n", text)

    def test_power_says_when_another_file_wins(self):
        folder = self.root / "etc/systemd/logind.conf.d"
        folder.mkdir(parents=True)
        (folder / "10-early.conf").write_text("[Login]\nHandleLidSwitch=lock\n")
        (folder / "my-lid.conf").write_text("[Login]\n#HandlePowerKey=ignore\nHandleLidSwitch=ignore\n")
        done = self.admin("power", "HandleLidSwitch", "suspend")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("my-lid.conf", done.stderr)
        self.assertFalse((folder / "50-kilix-os.conf").exists())
        self.assertEqual(self.admin("power", "HandlePowerKey", "ignore").returncode, 0)

    def test_bad_values_are_refused(self):
        for args in (("power", "KillUserProcesses", "yes"), ("power", "HandleLidSwitch", "x\ny"),
                     ("user-add", "Bad Name"), ("user-add", "--help=x"), ("user-add", "a/b"),
                     ("nopasswd", "root", "on"), ("nopasswd", "ALL", "on"), ("password", "root"),
                     ("hostname", "a b"), ("hostname", "-x"), ("reconfigure", "bash"), ("packages", "vim")):
            with self.subTest(args):
                self.assertNotEqual(self.admin(*args).returncode, 0)
        self.assertEqual(list((self.root / "etc").iterdir()), [])

    @unittest.skipUnless(1000 <= os.getuid() < 60000, "needs an ordinary account")
    def test_nopasswd_and_autologin_need_a_second_yes(self):
        wants = self.root / "etc/systemd/system/multi-user.target.wants"
        wants.mkdir(parents=True)
        (wants / f"kilix-os@{ME}.service").touch()
        rule = self.root / f"etc/sudoers.d/kilix-os-nopasswd-{ME}"
        self.assertNotEqual(self.admin("nopasswd", ME, "on").returncode, 0)
        self.assertFalse(rule.exists())
        self.assertEqual(self.admin("nopasswd", ME, "on", "--accept-autologin").returncode, 0)
        self.assertEqual(rule.stat().st_mode & 0o777, 0o440)
        self.assertEqual(self.admin("nopasswd", ME, "off").returncode, 0)
        self.assertFalse(rule.exists())
        self.assertNotEqual(self.admin("user-del", ME).returncode, 0)

    def test_hostname_updates_hosts(self):
        (self.root / "etc/hosts").write_text("127.0.0.1\tlocalhost\n")
        self.assertEqual(self.admin("hostname", "small-pc").returncode, 0)
        self.assertEqual((self.root / "etc/hosts").read_text(), "127.0.0.1\tlocalhost\n127.0.1.1\tsmall-pc\n")

    def test_commands_of_each_system(self):
        for system_id, args, wanted in (
                ("debian", ("packages", "addon-tools"), "apt-get install --no-install-recommends git"),
                ("debian", ("packages", "base"), " physlock "),
                ("debian", ("reconfigure", "tzdata"), "dpkg-reconfigure tzdata"),
                ("fedora", ("packages", "update"), "dnf upgrade --refresh"),
                ("fedora", ("packages", "base"), " NetworkManager-tui "),
                ("fedora", ("region", "timezone", "Europe/Oslo"), "timedatectl set-timezone Europe/Oslo"),
                ("fedora", ("region", "language", "nb_NO.UTF-8"), "localectl set-locale LANG=nb_NO.UTF-8")):
            with self.subTest(args, system=system_id):
                done = self.admin(*args, system=system_id)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(wanted, done.stdout)
        # Fedora has no physlock package, no dpkg and no 127.0.1.1 line.
        self.assertNotIn("physlock", self.admin("packages", "base", system="fedora").stdout)
        self.assertNotEqual(self.admin("reconfigure", "tzdata", system="fedora").returncode, 0)
        self.assertNotEqual(self.admin("region", "timezone", "a b", system="fedora").returncode, 0)
        self.assertEqual(self.admin("hostname", "small-pc", system="fedora").returncode, 0)
        self.assertFalse((self.root / "etc/hosts").exists())


class Idle(unittest.TestCase):
    def watch(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            (tmp / "kilix-os").mkdir()
            (tmp / "kilix-os/power.conf").write_text(text)
            fake = tmp / "swayidle"
            fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
            fake.chmod(0o755)
            return subprocess.run([TOP / "session/kilix-os-idle"], text=True, capture_output=True,
                                  env={"PATH": f"{tmp}:{os.environ['PATH']}", "HOME": str(tmp),
                                       "GPU_TERMINAL_HOME": str(tmp), "KILIX_OS_LIB": "/L"}).stdout.splitlines()

    def test_defaults_are_lock_requests_and_the_screensaver(self):
        self.assertEqual(self.watch(""), ["-w", "lock", "/L/kilix-os-idle lock",
                                          "timeout", "300", "/L/kilix-os-idle screensaver idle"])
        script = (TOP / "session/kilix-os-idle").read_text()
        for name, value in power.DEFAULTS.items():      # the two must agree
            self.assertRegex(script, rf"(?m)^(\w+=\d+ )*{name}={value}\b")
        listed = script.split('savers="')[1].split('"')[0].split()
        self.assertEqual([label.split()[0].lower() for _, label in power.SAVERS[1:]], listed)

    def test_settings(self):
        self.assertEqual(self.watch("SCREENSAVER=0\nLOCK_AFTER=5\nSLEEP_BATTERY=10\nLOCK_ON_SLEEP=1\n"), [
            "-w", "lock", "/L/kilix-os-idle lock", "timeout", "300", "/L/kilix-os-idle lock",
            "timeout", "600", "/L/kilix-os-idle sleep battery", "before-sleep", "/L/kilix-os-idle lock"])

    def test_the_file_is_not_executed(self):
        self.assertEqual(len(self.watch("LOCK_AFTER=$(touch x)\nPATH=/x\nLOCK_AFTER=1;id\n")), 6)


@unittest.skipUnless(shutil.which("cc"), "needs a C compiler")
class Flames(unittest.TestCase):
    """The program in a terminal of its own, its output read as a terminal does."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.program = f"{cls.tmp.name}/flames"
        subprocess.run(["cc", "-O2", "-Wall", "-Wextra", "-Werror", "-o", cls.program,
                        TOP / "packaging/kilix-native/flames.c"], check=True)

    def start(self, columns, rows, *args):
        outer, inner = pty.openpty()
        fcntl.ioctl(inner, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
        child = subprocess.Popen([self.program, *args], stdin=inner, stdout=inner)
        os.close(inner)
        self.addCleanup(os.close, outer)
        self.addCleanup(child.kill)
        return child, outer

    def output(self, child, outer):
        parts = []
        while True:
            try:
                part = os.read(outer, 1 << 16)
            except OSError:
                break
            if not part:
                break
            parts.append(part)
        self.assertEqual(child.wait(5), 0)
        return b"".join(parts)

    def test_every_frame_stays_on_the_screen(self):
        cells = rb" |\xe2\x96\x80"
        run = re.compile(rb"\x1b\[(\d+);(\d+)H((?:%s|\x1b\[[34]8;2;\d+;\d+;\d+m)+)" % cells)
        for columns, rows in ((1, 1), (9, 3), (80, 24), (151, 42)):
            with self.subTest(size=(columns, rows)):
                data = self.output(*self.start(columns, rows, "--seed", "7", "--frames", "260"))
                lowest = 0
                for place in run.finditer(data):
                    y, x, drawn = int(place[1]), int(place[2]), place[3]
                    self.assertLessEqual(x - 1 + drawn.count(b" ") + drawn.count(b"\x80"), columns)
                    lowest = max(lowest, y)
                self.assertEqual(lowest, rows)
                frames = re.sub(rb"\x1b\[\?2026h(.*?)\x1b\[\?2026l", b"", run.sub(b"", data))
                self.assertEqual(frames, b"\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[0m\x1b[2J"
                                 b"\x1b[?2026l\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")

    def test_a_key_ends_it(self):
        child, outer = self.start(80, 24)
        os.read(outer, 1)
        os.write(outer, b"x")
        self.output(child, outer)


class Pages(unittest.TestCase):
    def test_every_page_renders(self):
        for build in (config.rows, config.login_rows, config.user_rows, config.network_rows, config.region_rows,
                      config.package_rows, config.addon_rows, notices.rows, notices.settings_rows, addons.model_rows, power.rows, sizer.rows):
            with self.subTest(build.__name__):
                rows = build()
                self.assertTrue(rows)
                self.assertTrue(all(isinstance(r, ui.Row) and isinstance(r.value, str) for r in rows))
                ui.text_page("x", rows)

    def test_the_lid_row_shows_what_is_in_force(self):
        said = {"HandleLidSwitch": "ignore", "HandleLidSwitchExternalPower": "", "HandlePowerKey": "lock"}
        with mock.patch.object(power, "in_force", lambda key: said.get(key, "")):
            shown = {r.label: r.value for r in power.rows()}
        self.assertEqual([shown[f"Lid closed, {n}"] for n in ("on battery", "plugged in", "external screen")],
                         ["Do nothing"] * 3)
        self.assertEqual(shown["Power button"], "Lock the screen")

    def test_settings_survive_a_round_trip(self):
        system.save(power.CONF, {**power.DEFAULTS, "LOCK_AFTER": "5"})
        self.assertEqual(next(r.value for r in power.rows() if r.label == "Lock when idle"), "After 5 minutes")

    def test_no_lock_for_a_user_without_a_password(self):
        with mock.patch.object(system, "has_password", return_value=False), \
                mock.patch.object(system, "have", return_value=True):
            self.assertIn("no password", power.lock_problem())


class Ask(unittest.TestCase):
    """Which program gets a request, with stand-ins that record it."""

    def ask(self, *args, answer=3, needle=0, stdin=""):
        with tempfile.TemporaryDirectory() as tmp:
            log = pathlib.Path(tmp, "log")
            log.touch()
            for name, status in (("answer", answer), ("needle", needle)):
                program = pathlib.Path(tmp, name)
                program.write_text(f'#!/bin/sh\necho "{name} $*" >> {log}\nexit {status}\n')
                program.chmod(0o755)
            done = subprocess.run([sys.executable, TOP / "cli/kilix-os", "ask", *args], text=True, capture_output=True,
                                  input=stdin, env={**os.environ, "KILIX_OS_ANSWERS": tmp,
                                                    "KILIX_OS_NEEDLE": f"{tmp}/needle"})
            return done.returncode, log.read_text().splitlines()

    def test_a_direct_answer_ends_it(self):
        self.assertEqual(self.ask("what", "time", "is", "it?", answer=0), (0, ["answer what time is it?"]))
        self.assertEqual(self.ask("set the volume to 900", answer=1)[0], 1)

    def test_other_requests_go_to_needle_with_a_question(self):
        self.assertEqual(self.ask("split right"), (0, [
            "answer split right", "needle ask --interactive --commands-backend grammar -- split right"]))
        self.assertIn("--yes", self.ask("--yes", "split right")[1][1])
        self.assertEqual(self.ask("x", needle=3)[0], 1)

    def test_options(self):
        self.assertEqual(self.ask("--bogus"), (2, []))
        self.assertEqual(self.ask(), (2, []))
        self.assertEqual(self.ask("--", "--yes", answer=0), (0, ["answer --yes"]))
        self.assertEqual(self.ask("--repl", answer=0, stdin="one\n\ntwo\nquit\nthree\n"), (0, ["answer one", "answer two"]))


class Reminders(unittest.TestCase):
    def test_requests(self):
        now = datetime.datetime(2026, 1, 5, 17, 0)
        for text, when, what in (
                ("remind me in 10 minutes to stretch", "05 17:10", "stretch"),
                ("Remind me to buy milk at 18:15.", "05 18:15", "buy milk"),
                ("set an alarm for 7:30", "06 07:30", "Alarm"),
                ("set a timer for 5 min", "05 17:05", "Time is up"),
                ("remind me at 5pm to eat", "06 17:00", "eat")):
            with self.subTest(text):
                found = notices.parse(text, now)
                self.assertEqual((f"{found[0]:%d %H:%M}", found[1]), (when, what))

    def test_other_requests_are_left_alone(self):
        for text in ("what time is it", "set the volume to 30", "remind me", "set an alarm for 25:00",
                     "set a timer for 10", "remind me at 13pm to eat"):
            self.assertIsNone(notices.parse(text), text)


def has_gi():
    return subprocess.run(["/usr/bin/python3", "-Ic", "import gi"], capture_output=True).returncode == 0


@unittest.skipUnless(has_gi() and shutil.which("dbus-run-session") and shutil.which("gdbus"), "needs gi and D-Bus")
class Service(unittest.TestCase):
    """The real service on a private bus."""

    def on_bus(self, script):
        with tempfile.TemporaryDirectory() as tmp:
            call = ("call() { m=$1; shift; gdbus call --session -d org.freedesktop.Notifications "
                    "-o /org/freedesktop/Notifications -m $m -- \"$@\"; }\n"
                    "N=org.freedesktop.Notifications; K=io.github.itsmygithubacct.KilixOS.Notices\n"
                    f"'{TOP}/cli/kilix-os-notify-service' & service=$!\n"
                    "gdbus wait --session --timeout 5 $N\n"
                    'send() { call $N.Notify "$1" "$2" "" "$3" "$4" "$5" "$6" "$7"; }\n')
            done = subprocess.run(["dbus-run-session", "--", "bash", "-c", call + script], text=True, capture_output=True,
                                  timeout=30, env={**os.environ, "XDG_RUNTIME_DIR": tmp, "GPU_TERMINAL_HOME": tmp})
            read = [json.loads(pathlib.Path(tmp, "kilix-notices", n).read_text()) for n in ("bar.json", "list.json")]
            self.assertEqual(pathlib.Path(tmp, "kilix-notices").stat().st_mode & 0o777, 0o700)
            return done, *read

    def test_messages(self):
        done, bar, kept = self.on_bus(
            "send app 0 $'One\\e[31m\\nline' $'first\\nsecond' '[]' '{}' 5000\n"
            "send app 0 Urgent '' '[]' \"{'urgency': <byte 2>}\" -1\n"
            "send app 0 Later '' '[]' '{}' -1\n")
        self.assertIn("(uint32 3,)", done.stdout, done.stderr)
        self.assertEqual((bar["text"], bar["urgency"], bar["until"], bar["unread"]), ("Urgent", 2, 0, 3))
        self.assertEqual(kept["items"][0]["title"], "One [31m line")
        self.assertEqual(kept["items"][0]["body"], "first\nsecond")

    def test_replace_read_invoke_and_exit(self):
        done, bar, kept = self.on_bus(
            "gdbus monitor --session -d $N > $XDG_RUNTIME_DIR/signals & watch=$!; sleep 0.5\n"
            "send app 0 A '' \"['default', 'Open']\" '{}' -1; send app 1 B '' \"['default', 'Open']\" '{}' -1\n"
            "send app 0 C '' '[]' '{}' -1; call $K.MarkRead; call $K.Invoke 1 nonsense; send app 0 D '' \"['default', '']\" '{}' -1\n"
            "call $K.Invoke 3 default; sleep 0.3; cat $XDG_RUNTIME_DIR/signals; kill $watch; wait $service; echo exit=$?\n")
        self.assertEqual([i["title"] for i in kept["items"]], ["C"])
        self.assertEqual((bar["unread"], bar["kept"], bar["text"]), (0, 1, ""))
        self.assertIn("ActionInvoked (uint32 3, 'default')", done.stdout, done.stderr)
        self.assertNotIn("nonsense", done.stdout)
        self.assertIn("exit=0", done.stdout)


class Backup(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.data = pathlib.Path(system.DATA)
        self.data.mkdir(parents=True, exist_ok=True)
        (self.data / "notify.conf").write_text("BATTERY=20\n")
        (self.data / "remote-control").write_text("")

    def test_save_change_restore(self):
        path, manifest = backup.create(str(self.dir / "b.tar.gz"))
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
        names = [f["name"] for f in manifest["files"]]
        self.assertIn("user/notify.conf", names)
        (self.data / "notify.conf").write_text("BATTERY=5\n")
        (self.data / "remote-control").unlink()
        done, keep = backup.restore(path, "user")
        self.assertEqual(sorted(d for _n, d, _s in done),
                         sorted([str(self.data / "notify.conf"), str(self.data / "remote-control")]))
        self.assertEqual((self.data / "notify.conf").read_text(), "BATTERY=20\n")
        self.assertEqual(pathlib.Path(keep, str(self.data / "notify.conf").strip("/").replace("/", "_")).read_text(),
                         "BATTERY=5\n")
        self.assertEqual(backup.restore(path, "user")[0], [])

    def tampered(self, name, data, manifest_name=None):
        import io
        import tarfile
        path = self.dir / "t.tar.gz"
        manifest = {"format": backup.FORMAT, "files": [{"name": manifest_name or name, "size": len(data),
                    "sha256": __import__("hashlib").sha256(b"other").hexdigest() if manifest_name == "bad" else
                    __import__("hashlib").sha256(data).hexdigest()}]}
        with tarfile.open(path, "w:gz") as tar:
            for n, d in (("manifest.json", json.dumps(manifest).encode()), (name, data)):
                info = tarfile.TarInfo(n)
                info.size = len(d)
                tar.addfile(info, io.BytesIO(d))
        return str(path)

    def test_refused(self):
        for archive in (self.tampered("user/../../evil", b"x"), self.tampered("system/etc/passwd", b"x"),
                        self.tampered("user/notify.conf", b"x", "bad"), self.tampered("user/a", b"x", "user/b"),
                        str(TOP / "README.md")):
            with self.subTest(archive), self.assertRaises(backup.BackupError):
                backup.read(archive)
        self.assertEqual((self.data / "notify.conf").read_text(), "BATTERY=20\n")


class Extras(unittest.TestCase):
    def setUp(self):
        for name in ("font-size", "transcripts"):
            pathlib.Path(system.DATA, name).unlink(missing_ok=True)

    def test_font_size(self):
        with mock.patch.object(addons, "engine_address", return_value=None), \
                mock.patch.object(extras, "CONF", "/nonexistent"), mock.patch("sys.stdout"), mock.patch("sys.stderr"):
            self.assertEqual(extras.font_command(["13"]), 0)
            self.assertEqual(extras.font_size(), 13.0)
            self.assertEqual(extras.font_command(["+2"]), 0)
            self.assertEqual(extras.font_size(), 15.0)
            self.assertEqual(extras.font_command(["smaller"]), 0)
            self.assertEqual(extras.font_size(), 13.0)
            self.assertEqual(extras.font_command(["200"]), 2)
            self.assertEqual(extras.font_command(["reset"]), 0)
            self.assertEqual(extras.font_size(), 11.0)

    def test_recordings(self):
        store = pathlib.Path(HOME.name, "rec")
        store.mkdir(exist_ok=True)
        for i, name in enumerate(("old", "live", "new")):
            (store / f"{name}.log").write_bytes(b"x" * 100)
            (store / f"{name}.meta").write_text(f"cwd=/\ncmd=bash {name}\n")
            os.utime(store / f"{name}.log", (1000 + i, 1000 + i))
        broker = store / "broker"
        broker.write_text("#!/bin/sh\nprintf 'live\\tattached\\n'\n")
        broker.chmod(0o755)
        with mock.patch.object(extras, "BROKER", str(broker)), mock.patch.dict(os.environ, KILIX_TRANSCRIPT_DIR=str(store)):
            self.assertEqual([r[2] for r in extras.recordings()], ["new", "live", "old"])
            self.assertEqual(extras.prune(150), 1)       # "old" goes; "live" is being written
            self.assertEqual(sorted(p.name for p in store.glob("*.log")), ["live.log", "new.log"])
            self.assertEqual(extras.prune(0), 1)
            self.assertEqual([p.name for p in store.glob("*.log")], ["live.log"])
        with mock.patch("sys.stdout"):
            self.assertEqual(extras.transcript_command(["on"]), 0)
            self.assertTrue(os.path.exists(extras.RECORD))
            self.assertEqual(extras.transcript_command(["off"]), 0)
            self.assertFalse(os.path.exists(extras.RECORD))
        with mock.patch("sys.stderr"):
            self.assertEqual(extras.transcript_command(["view", "../x"]), 2)


class FakeWindow:
    """Feeds keys to a Screen and remembers what was drawn."""

    def __init__(self, keys):
        self.keys, self.drawn = list(keys), []

    def getmaxyx(self):
        return 24, 80

    def addnstr(self, _y, _x, text, n, _attr=0):
        self.drawn.append(text[:n])

    def getch(self):
        return self.keys.pop(0)

    def keypad(self, _on): pass
    def erase(self): pass
    def refresh(self): pass


class Keys(unittest.TestCase):
    def screen(self, *keys):
        names = ("curs_set", "set_escdelay", "has_colors", "mousemask", "mouseinterval")
        for name in names:
            patch = mock.patch.object(curses, name, return_value=False)
            patch.start()
            self.addCleanup(patch.stop)
        return ui.Screen(FakeWindow(keys))

    def test_confirm_defaults_to_cancel(self):
        self.assertFalse(self.screen(10).confirm("Sure?", ["a"]))
        self.assertTrue(self.screen(curses.KEY_DOWN, 10).confirm("Sure?", ["a"]))
        self.assertFalse(self.screen(27).confirm("Sure?", ["a"]))

    def test_choose_starts_at_the_current_value(self):
        options = [("a", "A"), ("b", "B"), ("c", "C")]
        self.assertEqual(self.screen(10).choose("t", options, "b"), "b")
        self.assertEqual(self.screen(curses.KEY_DOWN, 10).choose("t", options, "b"), "c")
        self.assertIsNone(self.screen(27).choose("t", options, "b"))

    def test_text_entry(self):
        self.assertEqual(self.screen(ord("a"), ord("x"), 127, ord("b"), 10).ask("t", "p"), "ab")
        self.assertIsNone(self.screen(ord("a"), 27).ask("t", "p"))


if __name__ == "__main__":
    unittest.main()
