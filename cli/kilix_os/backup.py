"""Save and restore the kilix-os settings: kilix backup.

A backup is a private gzip tar. Its first member, manifest.json, names every
other member with its size and SHA-256. It holds your own settings (the small
files kilix-os keeps for you) and copies of the system settings kilix-os
writes. It holds no passwords: Wi-Fi passwords stay with NetworkManager.

Restoring changes only the files the backup names, each in one step, and keeps
a copy of each file it replaces. Your own files are restored by you; system
files by root, through kilix-os-admin, which checks the archive again.

Only the standard library is used here: kilix-os-admin loads this file as root.
"""
import hashlib
import io
import json
import os
import re
import sys
import tarfile
import tempfile
import time

FORMAT = "kilix-os.backup/v1"
MANIFEST = "manifest.json"
FILE_MAX = 1 << 20
TOTAL_MAX = 8 << 20
MEMBERS_MAX = 200
SYSTEM = ("/etc/kilix-os/chrome.conf", "/etc/kilix-os/kilix.conf", "/etc/kilix-os/session.conf",
          "/etc/kilix-os/voice.json", "/etc/kilix-os/keyboard.env", "/etc/systemd/logind.conf.d/50-kilix-os.conf",
          "/etc/udev/rules.d/80-kilix-os-wifi.rules", "/etc/NetworkManager/conf.d/80-kilix-os-wifi.conf")
USER_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,100}")


class BackupError(Exception):
    pass


def data_dir():
    home = os.environ.get("GPU_TERMINAL_HOME") or os.path.expanduser("~/.local/gpu_terminal")
    return os.path.join(home, "kilix-os")


def default_folder():
    return os.path.expanduser("~/kilix-os-backups")


def user_files():
    """Your settings: the plain files directly in the kilix-os data folder."""
    found = {}
    folder = data_dir()
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return found
    for name in names:
        path = os.path.join(folder, name)
        if USER_NAME.fullmatch(name) and not name.endswith(".new"):
            data = read_plain(path)
            if data is not None:
                found[f"user/{name}"] = data
    return found


def read_plain(path):
    """A regular file's bytes, or None: never through a link, never a large one."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not (st.st_mode & 0o170000 == 0o100000) or st.st_size > FILE_MAX:
            return None
        return f.read(FILE_MAX + 1)[:FILE_MAX]


def destination(name):
    """Where a member goes back to; None for a name a backup cannot hold."""
    kind, _, rest = name.partition("/")
    if kind == "user" and USER_NAME.fullmatch(rest):
        return os.path.join(data_dir(), rest)
    if kind == "system" and "/" + rest in SYSTEM:
        return "/" + rest
    return None


def create(output=None):
    files = user_files()
    for path in SYSTEM:
        data = read_plain(path)
        if data is not None:
            files["system" + path] = data
    manifest = {"format": FORMAT, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "version": (read_plain("/usr/share/kilix-os/VERSION") or b"").decode(errors="replace").strip(),
                "files": [{"name": n, "size": len(d), "sha256": hashlib.sha256(d).hexdigest()}
                          for n, d in files.items()]}
    if output is None:
        os.makedirs(default_folder(), mode=0o700, exist_ok=True)
        output = os.path.join(default_folder(), time.strftime("kilix-os-%Y%m%d-%H%M%S.tar.gz"))
    folder = os.path.dirname(os.path.abspath(output))
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".kilix-os-backup-")
    try:
        with os.fdopen(fd, "wb") as raw, tarfile.open(fileobj=raw, mode="w:gz") as tar:
            for name, data in [(MANIFEST, json.dumps(manifest, indent=1).encode())] + list(files.items()):
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(data), 0o600, int(time.time())
                tar.addfile(info, io.BytesIO(data))
        os.chmod(tmp, 0o600)
        os.replace(tmp, output)
    except BaseException:
        os.unlink(tmp)
        raise
    return output, manifest


def read(archive):
    """The manifest and the files of a backup, after every check; or BackupError."""
    try:
        tar = tarfile.open(archive, mode="r:gz")
    except (OSError, tarfile.TarError) as e:
        raise BackupError(f"cannot read {archive}: {e}") from None
    files, manifest, total = {}, None, 0
    with tar:
        try:
            for count, member in enumerate(tar):
                if count >= MEMBERS_MAX:
                    raise BackupError("too many files in it")
                if not member.isreg() or member.size > FILE_MAX:
                    raise BackupError(f"{member.name!r} is not a small plain file")
                total += member.size
                if total > TOTAL_MAX:
                    raise BackupError("too large")
                data = tar.extractfile(member).read()
                if count == 0:
                    if member.name != MANIFEST:
                        raise BackupError("it does not start with a manifest")
                    try:
                        manifest = json.loads(data)
                    except ValueError:
                        raise BackupError("its manifest is damaged") from None
                    continue
                if member.name in files or destination(member.name) is None:
                    raise BackupError(f"it holds {member.name!r}, which a backup cannot hold")
                files[member.name] = data
        except (OSError, tarfile.TarError, EOFError) as e:
            raise BackupError(f"it is damaged: {e}") from None
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT \
            or not isinstance(manifest.get("files"), list):
        raise BackupError("it is not a kilix-os backup")
    listed = {}
    for entry in manifest["files"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            raise BackupError("its manifest is damaged")
        listed[entry["name"]] = entry
    if set(listed) != set(files):
        raise BackupError("its files do not match its manifest")
    for name, data in files.items():
        if listed[name].get("sha256") != hashlib.sha256(data).hexdigest():
            raise BackupError(f"{name} does not match its checksum")
    return manifest, files


def changes(files, kind):
    """(member name, destination, "new" or "changed") for members that differ from now."""
    found = []
    for name, data in sorted(files.items()):
        if not name.startswith(kind + "/"):
            continue
        dest = destination(name)
        now = read_plain(dest)
        if now != data:
            found.append((name, dest, "new" if now is None and not os.path.lexists(dest) else "changed"))
    return found


def put(dest, data, mode, keep):
    """Write one file in one step, keeping a copy of what was there in KEEP."""
    folder = os.path.dirname(dest)
    os.makedirs(folder, exist_ok=True)
    if os.path.islink(dest) or (os.path.exists(dest) and not os.path.isfile(dest)):
        raise BackupError(f"{dest} is not a plain file; left alone")
    old = read_plain(dest)
    if old is not None:
        os.makedirs(keep, mode=0o700, exist_ok=True)
        with open(os.path.join(keep, dest.strip("/").replace("/", "_")), "wb") as f:
            f.write(old)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".kilix-os-restore-")
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.chmod(tmp, mode)
    os.replace(tmp, dest)


def restore(archive, kind):
    """Put back the files of one kind ("user" or "system"). Returns what changed."""
    _manifest, files = read(archive)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    if kind == "user":
        keep, mode = os.path.join(data_dir(), f"before-restore-{stamp}"), 0o600
    else:
        keep, mode = f"/var/backups/kilix-os/before-restore-{stamp}", 0o644
    done = changes(files, kind)
    for name, dest, _state in done:
        put(dest, files[name], mode, keep)
    return done, keep


def describe(archive):
    manifest, files = read(archive)
    print(f"{archive}\nMade {manifest.get('created', '?')} by kilix-os {manifest.get('version') or '?'}.")
    for kind, title in (("user", "Your settings"), ("system", "System settings")):
        names = [n for n in sorted(files) if n.startswith(kind + "/")]
        differ = {n: state for n, _d, state in changes(files, kind)}
        print(f"\n{title}:")
        for name in names:
            print(f"  {destination(name)}  {differ.get(name, 'same as now')}")
        if not names:
            print("  none")


def main(argv):
    usage = ("usage: kilix backup [create [FILE] | list | show FILE | restore FILE]\n"
             "  create   save your kilix-os settings and the system ones, in ~/kilix-os-backups\n"
             "  list     the backups there\n"
             "  show     what one holds, and what differs from now\n"
             "  restore  put your settings back; it says how to put the system ones back")
    word, rest = (argv[0], argv[1:]) if argv else ("create", [])
    try:
        if word in ("-h", "--help", "help"):
            print(usage)
            return 0
        if word == "create" and len(rest) <= 1:
            path, manifest = create(rest[0] if rest else None)
            print(f"Saved {len(manifest['files'])} files in {path}")
            return 0
        if word in ("list", "ls") and not rest:
            folder = default_folder()
            names = sorted((n for n in os.listdir(folder) if n.endswith(".tar.gz")), reverse=True) \
                if os.path.isdir(folder) else []
            for name in names:
                print(os.path.join(folder, name))
            if not names:
                print(f"No backups in {folder}. Make one with: kilix backup")
            return 0
        if word == "show" and len(rest) == 1:
            describe(rest[0])
            return 0
        if word == "restore" and len(rest) == 1:
            if os.getuid() == 0:
                print("kilix backup: run this as yourself; it says what to run with sudo", file=sys.stderr)
                return 2
            done, keep = restore(rest[0], "user")
            for _name, dest, state in done:
                print(f"restored {dest} ({state})")
            if done:
                print(f"The files it replaced are in {keep}.")
            else:
                print("Your settings already match this backup.")
            _manifest, files = read(rest[0])
            if system := changes(files, "system"):
                print(f"\n{len(system)} system setting{'s differ' if len(system) > 1 else ' differs'}: "
                      + ", ".join(dest for _n, dest, _s in system))
                print(f"To restore {'them' if len(system) > 1 else 'it'} too:\n  sudo /usr/lib/kilix-os/kilix-os-admin restore {os.path.abspath(rest[0])}")
            print("Some settings apply at the next login.")
            return 0
    except BackupError as e:
        print(f"kilix backup: not restored, {e}" if word == "restore" else f"kilix backup: {e}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"kilix backup: {e}", file=sys.stderr)
        return 1
    print(usage, file=sys.stderr)
    return 2
