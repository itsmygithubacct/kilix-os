# kilix-os

A bare-bones Debian session that boots straight into
[Kilix](https://github.com/itsmygithubacct/kilix#readme) and runs nothing else.
It is meant for old laptops and other machines with little memory or storage.

![A kilix-os screen: one page across the top bar, the status widgets, and the volume card](docs/session.png)

**Status:** 0.2.1. There is no installer image: kilix-os is
a small set of files added to an existing Debian 13 system.

## What it does

- Logs one user in on tty1 at boot and shows Kilix full-screen, with its pages,
  split panes and pane buttons.
- Uses [cage](https://github.com/cage-kiosk/cage), a Wayland compositor that
  shows a single program. There is no display manager, window manager or desktop.
- Restarts Kilix if it exits. After five exits in two minutes it stops trying
  and puts an ordinary login prompt on tty1.
- Keeps the other text consoles: `Ctrl+Alt+F2` is always a normal login.
- Keeps shells alive through an engine crash and puts the first one back where
  it was, with a small memory limit per pane.
- Shows volume, microphone, Wi-Fi, battery and clock at the end of the top bar.
- Includes [tmux](https://github.com/tmux/tmux), its command-line helper `tb`
  and `nmtui` for joining networks.
- Takes dictation offline, with a 17 MB speech model included.
- Can show [the fire kitten](docs/boot-splash.png) while the machine starts.

## kilix-os or Plebian-OS?

[Plebian-OS](https://github.com/itsmygithubacct/plebian-os#readme) is the full
system. kilix-os shares its terminal and leaves out the rest.

| | kilix-os | Plebian-OS |
|---|---|---|
| Session | systemd, cage, Kilix engine | LightDM, Xorg, Openbox, Pleb, Kilix |
| Desktop | none | Kilix 95 |
| Graphical programs | none set up | open in Kilix tabs |
| Voice | dictation with one small English model | dictation and read-aloud, choice of models |
| Games, app catalog | no | yes |
| Telemetry sampler and session logs | off | on |
| Install | files on an existing Debian 13 | installer ISO |

## Install

You need Debian 13 on AMD64 and a working display driver with OpenGL 3.3.

Download the five `.deb` files, `SHA256SUMS` and the kilix-os source archive from the [Releases page](https://github.com/itsmygithubacct/kilix-os/releases) into one
directory, then check and install them there:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install --no-install-recommends ./kilix-*.deb ./tmux-cli_*.deb \
    tmux network-manager polkitd cage libpam-systemd \
    libgl1-mesa-dri dbus-user-session fonts-dejavu-core \
    pulseaudio pulseaudio-utils
```

tmux, `tb` (the `tmux-cli` package, from
[tmux-browse](https://github.com/itsmygithubacct/tmux-browse)) and `nmtui` (part
of NetworkManager) are required: `enable` refuses to continue without them.
`kilix-volume`, `kilix-dictation` and the sound packages are only needed for
their widgets. If you use PipeWire, keep it and leave out `pulseaudio`.

NetworkManager does not take over a connection that is already set up in
`/etc/network/interfaces`; move it yourself for `nmtui` and the Wi-Fi widget to
see it.

Unpack the kilix-os source archive and, inside it, run:

```sh
./install.sh check              # reports what is missing
sudo ./install.sh install       # copies files; does not change how you log in
sudo ./install.sh enable USER   # log USER in from the next boot
```

**Updates:** Debian's own updates do not cover these five packages, because there
is no apt repository for them yet. Watch the Releases page, and install newer
packages the same way.

For the boot picture, which adds `splash` to the GRUB command line and rebuilds
the initramfs:

```sh
sudo apt install --no-install-recommends plymouth plymouth-label
sudo ./install.sh splash on     # or: splash off
```

`sudo ./install.sh disable` restores the text login, and `uninstall` also
removes the boot picture and the files. Settings in `/etc/kilix-os` are kept.

### Autologin and security

Anyone who can reach the keyboard gets the logged-in user's session without a
password. `enable` refuses root, and refuses a user who has passwordless sudo,
because the two together give root to whoever opens the lid. There is no screen
lock yet.

## Widgets

| Widget | Click | Double-click |
|---|---|---|
| Volume | a small volume card | the full mixer |
| Microphone | start or stop dictation | |
| Wi-Fi | the current connection | NetworkManager, to join a network |
| Battery | charge and state | show or hide the percentage |
| Clock | date, then calendar | |

**Dictation:** allow the microphone once by running `kilix-stt --grant-consent`
in Kilix. After that, click the microphone and speak. The text appears at the
prompt when you pause, and Enter is never pressed for you. Nothing you say leaves
the computer. On a 2014 Celeron laptop, five seconds of speech take about seven
seconds to recognise.

A right-click on any widget but volume looks for the full Kilix settings, which
kilix-os does not have, and says so. Hide a widget in `chrome.conf`.

## Settings

| File | Purpose |
|---|---|
| `/etc/kilix-os/kilix.conf` | engine settings and key bindings |
| `/etc/kilix-os/chrome.conf` | which buttons and status items are shown |
| `/etc/kilix-os/session.conf` | persistent panes and their memory limit |
| `~/.local/gpu_terminal/kilix-os/kilix.conf` | your own engine settings, read last |

| Keys | Action |
|---|---|
| `Ctrl+Alt+R` / `Ctrl+Alt+D` | split right / split down |
| `Alt+Arrows` | move between panes |
| `Ctrl+Alt+Z` | maximize or restore the pane |
| `Ctrl+Alt+W` | close the pane and end its shell |
| `Ctrl+Shift+T` | new page |
| `Ctrl+PageUp` / `Ctrl+PageDown` | previous / next page |

## Troubleshooting

Press `Ctrl+Alt+F2`, log in, and read the session's log:

```sh
journalctl -b -t kilix-os
```

Edits to the settings files apply at the next login, or with `Ctrl+Shift+F5`.

## Development

`sh tests/run.sh` runs the offline tests. They need no root, display or Kilix.
The boot picture's sources are in [art/](art/README.md).

`packaging/build.sh OUTDIR` rebuilds the five packages and their source packages in a Debian 13 container, from the public commits in
[packaging/pins.env](packaging/pins.env). It adds one
[engine patch](packaging/patches/drawn-symbols.patch).

The widget symbols are finished drawings in `assets/widgets.ksym`, made once by
[Neuronte](https://github.com/itsmygithubacct/neuronte-v2) with
`art/symbols/draw.py`. Neuronte itself is not installed.

## License

[MIT](LICENSE). Kilix and its engine, a kitty fork, are separate programs under
the GPL version 3, and so is the voice service. kilix-os starts them and does not
include their code, apart from the engine patch in `packaging/patches`, which is
under the engine's license. Each release carries the matching source packages.
The Whistle speech model and its runtime, by Cactus Compute, are under the Apache
license 2.0. The boot picture is original artwork under the MIT license.
