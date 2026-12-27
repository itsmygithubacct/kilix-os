"""What the system says now, and how a change is asked for."""
import getpass
import glob
import os
import re
import shutil
import subprocess

LIB = os.environ.get("KILIX_OS_LIB", "/usr/lib/kilix-os")
ADMIN = f"{LIB}/kilix-os-admin"
HOME = os.environ.get("GPU_TERMINAL_HOME") or os.path.expanduser("~/.local/gpu_terminal")
DATA = f"{HOME}/kilix-os"
USER = getpass.getuser()


def out(*argv, timeout=15):
    """Standard output of a command, or "" when it cannot be had."""
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def have(command):
    return shutil.which(command) is not None


def admin(screen, *args, done="Saved.", pause=False):
    """Run the root helper. sudo asks for the password when it needs one."""
    print_first = ["sudo", "-p", "kilix-os needs your password: ", ADMIN, *args]
    return screen.run(print_first, done=done, pause=pause)


def settings(path):
    return dict(re.findall(r"^(\w+)=(\S*)$", read(path), re.M))


def save(path, values):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = f"{path}.new"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("# Written by the kilix-os command.\n")
        f.writelines(f"{k}={v}\n" for k, v in values.items())
    os.replace(tmp, path)


def autologin_user():
    for link in glob.glob("/etc/systemd/system/multi-user.target.wants/kilix-os@*.service"):
        return os.path.basename(link)[len("kilix-os@"):-len(".service")]
    return None


def groups_of(name):
    return out("id", "-nG", name).split()


def users():
    """Ordinary accounts, lowest number first."""
    import pwd
    return [u.pw_name for u in sorted(pwd.getpwall(), key=lambda u: u.pw_uid)
            if 1000 <= u.pw_uid < 60000]


def has_password(name=USER):
    """True, False, or None when only root may look."""
    state = out("passwd", "-S", name).split()
    return state[1] in ("P", "PS") if len(state) > 1 else None


def session():
    """The login session on the machine's own screen, if it is this user's."""
    found = out("loginctl", "show-seat", "seat0", "-p", "ActiveSession", "--value")
    if found and out("loginctl", "show-session", found, "-p", "Name", "--value") == USER:
        return found
    return None


def size(n):
    for unit in ("B", "kB", "MB"):
        if n < 1000:
            return f"{n:.0f} {unit}"
        n /= 1000
    return f"{n:.1f} GB"
