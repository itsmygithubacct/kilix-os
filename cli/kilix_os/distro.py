"""What differs between the systems kilix-os runs on: Debian and Fedora.

Only the standard library is used here: kilix-os-admin loads this file as root.
"""
import glob
import os
import re

_FILE = (os.getuid() != 0 and os.environ.get("KILIX_OS_RELEASE_FILE")) or "/etc/os-release"


def _name():
    try:
        with open(_FILE, encoding="utf-8") as f:
            found = re.search(r'^ID="?([a-z]+)', f.read(), re.M)
    except OSError:
        found = None
    return found[1] if found else ""


FEDORA = _name() == "fedora"
NAME = "Fedora" if FEDORA else "Debian"
ADMINS = "wheel" if FEDORA else "sudo"
if FEDORA:
    BASE = ("cage", "tmux", "NetworkManager-tui", "polkit", "pulseaudio-utils", "python3-gobject-base",
            "swayidle", "ipa-gothic-fonts", "plymouth", "plymouth-scripts", "plymouth-plugin-script",
            "plymouth-plugin-label")
    PACKAGE = {"network-manager": "NetworkManager-tui", "python3-gi": "python3-gobject-base",
               "fonts-vlgothic": "ipa-gothic-fonts"}
    KANA = "/usr/share/fonts/ipa-gothic-fonts/ipag.ttf"
    # Fedora gives the person at the screen the devices; no groups are needed.
    DESK_GROUPS = ()
    UPDATE = "dnf upgrade"
    GI = next(iter(glob.glob("/usr/lib64/python3.*/site-packages/gi/__init__.py")), "/nonexistent/gi")
else:
    BASE = ("cage", "tmux", "network-manager", "polkitd", "pulseaudio-utils", "physlock", "python3-gi",
            "swayidle", "fonts-vlgothic", "plymouth", "plymouth-label")
    PACKAGE = {}
    KANA = "/usr/share/fonts/truetype/vlgothic/VL-Gothic-Regular.ttf"
    DESK_GROUPS = ("audio", "video", "plugdev", "netdev", "bluetooth")
    UPDATE = "apt upgrade"
    GI = "/usr/lib/python3/dist-packages/gi/__init__.py"


def package(debian):
    """The name here of a package, given its Debian name."""
    return PACKAGE.get(debian, debian)


def splash_on():
    if not FEDORA:
        return os.path.exists("/etc/default/grub.d/kilix-os.cfg")
    try:
        with open("/etc/plymouth/plymouthd.conf", encoding="utf-8") as f:
            return re.search(r"^Theme=kilix-os$", f.read(), re.M) is not None
    except OSError:
        return False
