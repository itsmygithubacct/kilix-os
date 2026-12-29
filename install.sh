#!/bin/sh
# Install, enable and remove the kilix-os session.
#
#   ./install.sh check              report what is missing; changes nothing
#   ./install.sh install            copy the session files; does not autologin
#   ./install.sh enable USER        log USER in to Kilix on tty1 from next boot
#   ./install.sh disable            go back to a text login on tty1
#   ./install.sh splash on|off      use the kilix-os boot picture, or stop using it
#   ./install.sh uninstall          undo all of the above, then remove the files
#
# DESTDIR stages the files of `install` and `uninstall` somewhere else.
set -eu

here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
dest=${DESTDIR:-}
unit=kilix-os@
kilix_link=../lib/kilix-os/kilix
# Programs outside Kilix, such as tmux over SSH from a Kilix pane, look here.
terminfo=/etc/terminfo/x/xterm-kitty
terminfo_link=/usr/lib/kilix/engine/share/terminfo/x/xterm-kitty
theme=/usr/share/plymouth/themes/kilix-os
grub_part=/etc/default/grub.d/kilix-os.cfg
# Fedora: exists when "splash on" had to add rhgb to the kernel command line.
rhgb_mark=/var/lib/kilix-os/added-rhgb
# shellcheck source=/dev/null
release=$(. "${KILIX_OS_RELEASE_FILE:-/etc/os-release}" && echo "${ID:-?} ${VERSION_ID:-?}")
case "$release" in
    'fedora '*) fedora=1 ;;
    *) fedora=0 ;;
esac

die() { echo "kilix-os: $*" >&2; exit 1; }
usage() { sed -n '2,12s/^# \{0,1\}//p' "$0"; }
need_root() {
    [ -n "$dest" ] || [ "$(id -u)" = 0 ] || die "run this as root"
}
enabled_units() {
    for link in /etc/systemd/system/multi-user.target.wants/"$unit"*.service; do
        [ -L "$link" ] && basename "$link"
    done
    return 0
}

# The unit that asks for a name and password on tty1: Fedora can use kmscon.
tty1_login() {
    case "$(readlink /etc/systemd/system/autovt@.service)" in
        */kmsconvt@.service) echo kmsconvt@tty1.service ;;
        *) echo getty@tty1.service ;;
    esac
}

check() {
    bad=0
    if [ "$fedora" = 1 ]; then nm=NetworkManager-tui gi=python3-gobject-base kana=ipa-gothic-fonts
    else nm=network-manager gi=python3-gi kana=fonts-vlgothic; fi
    case "$release" in
        'debian 13') echo "ok       Debian 13" ;;
        'fedora 45') echo "ok       Fedora 45" ;;
        *) echo "warning  built for Debian 13 and Fedora 45, this is $release" ;;
    esac
    for path in /usr/bin/cage /usr/lib/kilix/engine/bin/kitty; do
        if [ -x "$path" ]; then echo "ok       $path"
        else echo "missing  $path"; bad=1; fi
    done
    for need in python3:python3 tmux:tmux tb:tmux-cli nmtui:$nm \
        physlock:physlock swayidle:swayidle plebian-model-sizer:plebian-model-sizer; do
        if command -v "${need%%:*}" >/dev/null 2>&1; then echo "ok       ${need%%:*}"
        else echo "missing  ${need%%:*}, from the package ${need#*:}"; bad=1; fi
    done
    # The engine opens these at run time, so its package does not pull them in.
    for lib in libwayland-cursor.so.0 libwayland-egl.so.1; do
        if /sbin/ldconfig -p | grep -q "$lib"; then echo "ok       $lib"
        else echo "missing  $lib"; bad=1; fi
    done
    if [ -x /usr/lib/kilix/native/kitty-pty-broker ]; then
        echo "ok       pane broker"
    else
        echo "warning  no pane broker (kilix-native): shells will not survive a crash"
    fi
    if [ -e "$terminfo" ] || [ -e /usr/share/terminfo/x/xterm-kitty ]; then echo "ok       terminal type xterm-kitty"
    else echo "warning  no terminal type xterm-kitty: tmux over SSH from Kilix will not start; run install"; fi
    optional() { # COMMAND PACKAGE WIDGET
        if command -v "$1" >/dev/null 2>&1; then echo "ok       $3"
        else echo "warning  $3 needs the package $2"; fi
    }
    optional kilix-volume kilix-volume "volume widget"
    optional kilix-temps kilix-tools "kilix temps, memory and switch"
    optional pactl pulseaudio-utils "sound"
    if python3 -Ic 'import gi' 2>/dev/null; then echo "ok       notifications"
    else echo "warning  notifications need the package $gi"; fi
    optional kilix-voiced kilix-dictation "dictation and reading aloud"
    if [ -x /usr/lib/kilix-ask/pty ]; then echo "ok       kilix pty, pane commands and pane logs"
    else echo "warning  kilix pty, pane commands and pane logs need the package kilix-ask"; fi
    if [ -x /usr/lib/kilix-ask/answer ] && [ -x /usr/share/kilix-needle/kilix-needle ]; then echo "ok       kilix ask"
    else echo "warning  kilix ask needs the packages kilix-ask and kilix-needle"; fi
    if [ -x /usr/lib/kilix/native/screensavers/flames ]; then echo "ok       screensavers"
    else echo "warning  the flames screensaver needs the kilix-native package of this release"; fi
    if [ -e /usr/share/fonts/truetype/vlgothic/VL-Gothic-Regular.ttf ] || [ -e /usr/share/fonts/ipa-gothic-fonts/ipag.ttf ]; then
        echo "ok       the font of the Matrix rain"
    else echo "warning  the Matrix rain needs the package $kana"; fi
    if [ -d /usr/share/kilix-content ]; then echo "ok       add-ons"
    else echo "warning  add-ons need the package kilix-content"; fi
    if ls /dev/dri/card* >/dev/null 2>&1; then echo "ok       display device"
    else echo "missing  /dev/dri/card*"; bad=1; fi
    return "$bad"
}

install_files() {
    need_root
    install -d "$dest/usr/lib/kilix-os" "$dest/etc/kilix-os" \
        "$dest/etc/pam.d" "$dest/usr/lib/systemd/system" "$dest$theme" \
        "$dest/usr/share/kilix-os" "$dest/usr/bin" "$dest/usr/lib/kilix-os/kilix_os"
    install -m 0755 "$here/cli/kilix-os" "$here/cli/kilix-os-admin" "$here/cli/kilix-os-volume" "$here/cli/kilix-os-brightness" "$here/cli/kilix-os-notify-service" \
        "$here/cli/kilix" "$here/session/kilix-os-idle" "$dest/usr/lib/kilix-os/"
    install -m 0644 "$here"/cli/kilix_os/*.py "$dest/usr/lib/kilix-os/kilix_os/"
    # The kilix-os command uses this copy for autologin and the boot picture.
    install -m 0755 "$here/install.sh" "$dest/usr/lib/kilix-os/kilix-os-setup"
    ln -sf ../lib/kilix-os/kilix-os "$dest/usr/bin/kilix-os"
    # Full Kilix has a command of the same name; leave that one alone.
    if [ ! -e "$dest/usr/bin/kilix" ] || [ "$(readlink "$dest/usr/bin/kilix")" = "$kilix_link" ]; then
        ln -sf "$kilix_link" "$dest/usr/bin/kilix"
    else
        echo "kept the other kilix command in $dest/usr/bin"
    fi
    if [ -e "$dest$terminfo" ] && [ "$(readlink "$dest$terminfo")" != "$terminfo_link" ]; then
        echo "kept the other $dest$terminfo"
    else
        install -d "$dest${terminfo%/*}"
        ln -sfn "$terminfo_link" "$dest$terminfo"
    fi
    rm -f "$dest/usr/lib/kilix-os/kilix-remote"
    install -m 0644 "$here/VERSION" "$dest/usr/share/kilix-os/"
    install -m 0644 "$here/assets/widgets.ksym" "$dest/usr/share/kilix-os/"
    install -m 0755 "$here/session/kilix-os-start" "$here/session/kilix-os-session" "$dest/usr/lib/kilix-os/"
    install -m 0644 "$here/systemd/kilix-os@.service" "$dest/usr/lib/systemd/system/"
    if [ "$fedora" = 1 ]; then pam=$here/pam/kilix-os.fedora; else pam=$here/pam/kilix-os; fi
    install -m 0644 "$pam" "$dest/etc/pam.d/kilix-os"
    install -m 0644 "$here"/plymouth/kilix-os/* "$dest$theme/"
    # A copy of the settings as shipped tells an unedited file, which an upgrade
    # replaces, from one you changed, which it keeps.
    shipped="$dest/usr/share/kilix-os/config"
    install -d "$shipped"
    for name in session.conf kilix.conf chrome.conf voice.json; do
        target="$dest/etc/kilix-os/$name"
        if [ -e "$target" ] && ! cmp -s "$here/config/$name" "$target" \
            && ! cmp -s "$shipped/$name" "$target"; then
            install -m 0644 "$here/config/$name" "$target.new"
            echo "kept your $target; the new version is $target.new"
        else
            install -m 0644 "$here/config/$name" "$target"
        fi
        install -m 0644 "$here/config/$name" "$shipped/$name"
    done
    # Files unpacked elsewhere and copied may carry the wrong SELinux label.
    if [ -z "$dest" ] && command -v restorecon >/dev/null 2>&1; then
        restorecon -RF /usr/lib/kilix-os /usr/share/kilix-os /etc/kilix-os /etc/pam.d/kilix-os \
            /usr/lib/systemd/system/kilix-os@.service "$theme" "${terminfo%/*}"
    fi
    [ -n "$dest" ] || systemctl daemon-reload
    echo "installed; autologin is unchanged"
}

enable_user() {
    need_root
    [ -z "$dest" ] || die "enable does not support DESTDIR"
    user=${1:-}
    [ -n "$user" ] || die "enable needs a user name"
    uid=$(id -u -- "$user" 2>/dev/null) || die "no such user: $user"
    [ "$uid" != 0 ] || die "refusing to log root in automatically"
    [ -e /usr/lib/systemd/system/kilix-os@.service ] || die "run install first"
    check || die "fix the missing items first"
    # Autologin plus passwordless sudo gives root to whoever opens the lid.
    if command -v sudo >/dev/null 2>&1 \
        && LC_ALL=C sudo -n -l -U "$user" 2>/dev/null | grep -q NOPASSWD \
        && [ "${KILIX_OS_ALLOW_NOPASSWD:-0}" != 1 ]; then
        die "$user has passwordless sudo, so autologin would hand root to anyone at the keyboard. Remove that rule, or set KILIX_OS_ALLOW_NOPASSWD=1 to accept it."
    fi
    for old in $(enabled_units); do systemctl disable "$old"; done
    # Both want tty1. The unit's OnFailure can still start the disabled getty.
    systemctl disable getty@tty1.service
    [ "$(tty1_login)" = getty@tty1.service ] || systemctl disable "$(tty1_login)"
    systemctl enable "$unit$user.service"
    echo "enabled for $user from the next boot"
    echo "to switch now: systemctl start $unit$user.service"
}

disable_all() {
    need_root
    [ -z "$dest" ] || return 0
    for old in $(enabled_units); do systemctl disable "$old"; done
    systemctl enable "$(tty1_login)"
    echo "tty1 is a text login from the next boot"
}

splash_is_on() {
    if [ "$fedora" = 1 ]; then grep -qx 'Theme=kilix-os' /etc/plymouth/plymouthd.conf 2>/dev/null
    else [ -e "$grub_part" ]; fi
}

# Fedora keeps kernel arguments with grubby, and dracut builds the start-up files.
fedora_splash() {
    case "${1:-}" in
        on)
            for need in /usr/sbin/plymouth-set-default-theme /usr/lib64/plymouth/script.so /usr/lib64/plymouth/label-pango.so; do
                [ -e "$need" ] || die "install plymouth-scripts, plymouth-plugin-script and plymouth-plugin-label first"
            done
            [ -e "$theme/kilix-os.plymouth" ] || die "run install first"
            plymouth-set-default-theme kilix-os
            if ! grubby --info=DEFAULT | grep -qE '^args=.*[" ](rhgb|splash)[" ]'; then
                grubby --update-kernel=ALL --args=rhgb
                install -d "${rhgb_mark%/*}"
                : > "$rhgb_mark"
            fi ;;
        off)
            plymouth-set-default-theme --reset
            if [ -e "$rhgb_mark" ]; then
                grubby --update-kernel=ALL --remove-args=rhgb
                rm -f "$rhgb_mark"
                rmdir "${rhgb_mark%/*}" 2>/dev/null || :
            fi ;;
        *) die "splash needs on or off" ;;
    esac
    # Only the kernel that starts next; the older ones stay as they were.
    kernel=$(grubby --default-kernel)
    dracut --force --kver "${kernel##*/vmlinuz-}"
}

set_splash() {
    need_root
    [ -z "$dest" ] || die "splash does not support DESTDIR"
    if [ "$fedora" = 1 ]; then fedora_splash "$@"; return; fi
    case "${1:-}" in
        on)
            command -v plymouth-set-default-theme >/dev/null 2>&1 \
                || die "install plymouth and plymouth-label first"
            [ -e "$theme/kilix-os.plymouth" ] || die "run install first"
            plymouth-set-default-theme kilix-os
            if [ -d /etc/default ] && command -v update-grub >/dev/null 2>&1; then
                install -d /etc/default/grub.d
                # shellcheck disable=SC2016
                echo 'GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT splash"' > "$grub_part"
                update-grub
            else
                echo "add 'splash' to the kernel command line yourself"
            fi
            update-initramfs -u ;;
        off)
            rm -f "$grub_part"
            ! command -v plymouth-set-default-theme >/dev/null 2>&1 \
                || plymouth-set-default-theme --reset
            ! command -v update-grub >/dev/null 2>&1 || update-grub
            update-initramfs -u ;;
        *) die "splash needs on or off" ;;
    esac
}

uninstall_files() {
    need_root
    disable_all
    if [ -z "$dest" ] && splash_is_on; then set_splash off; fi
    [ "$(readlink "$dest/usr/bin/kilix")" != "$kilix_link" ] || rm -f "$dest/usr/bin/kilix"
    if [ "$(readlink "$dest$terminfo")" = "$terminfo_link" ]; then
        rm -f "$dest$terminfo"
        rmdir "$dest${terminfo%/*}" 2>/dev/null || :
    fi
    rm -f "$dest/usr/bin/kilix-os" \
        "$dest/usr/lib/systemd/system/kilix-os@.service" "$dest/etc/pam.d/kilix-os"
    for file in /etc/systemd/logind.conf.d/50-kilix-os.conf \
        /etc/udev/rules.d/80-kilix-os-wifi.rules /etc/NetworkManager/conf.d/80-kilix-os-wifi.conf; do
        rm -f "$dest$file"
    done
    rm -f "$dest"/etc/sudoers.d/kilix-os-nopasswd-*
    rm -rf "$dest$theme" "$dest/usr/share/kilix-os" "$dest/usr/lib/kilix-os"
    [ -n "$dest" ] || systemctl daemon-reload
    echo "removed; settings are still in $dest/etc/kilix-os"
}

case "${1:-}" in
    check) check ;;
    install) install_files ;;
    enable) shift; enable_user "$@" ;;
    disable) disable_all ;;
    splash) shift; set_splash "$@" ;;
    uninstall) uninstall_files ;;
    -h|--help|help) usage ;;
    *) usage >&2; exit 2 ;;
esac
