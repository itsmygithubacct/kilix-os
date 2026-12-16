# kilix-os

A bare-bones Debian session that boots straight into
[Kilix](https://github.com/itsmygithubacct/kilix#readme) and runs nothing else.
It is meant for old laptops and other machines with little memory or storage.

![The kilix-os boot picture: the Kilix fire kitten above the name](docs/boot-splash.png)

**Status:** 0.1.0, the first version. There is no installer image: kilix-os is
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
- Can show the fire kitten while the machine starts.

## kilix-os or Plebian-OS?

[Plebian-OS](https://github.com/itsmygithubacct/plebian-os#readme) is the full
system. kilix-os shares its terminal and leaves out the rest.

| | kilix-os | Plebian-OS |
|---|---|---|
| Session | systemd, cage, Kilix engine | LightDM, Xorg, Openbox, Pleb, Kilix |
| Desktop | none | Kilix 95 |
| Graphical programs | none set up | open in Kilix tabs |
| Voice, models, games, app catalog | no | yes |
| Telemetry sampler and session logs | off | on |
| Install | files on an existing Debian 13 | installer ISO |

## Install

You need Debian 13 on AMD64, a working display driver with OpenGL 3.3, and two
Kilix packages: `kilix-engine` and `kilix-native`. They are not in Debian and
are not published as separate downloads yet, so for now you build them from the
Kilix sources.

```sh
sudo apt install --no-install-recommends cage libpam-systemd \
    libwayland-cursor0 libwayland-egl1 libgl1-mesa-dri \
    dbus-user-session fonts-dejavu-core
sudo apt install ./kilix-engine_*.deb ./kilix-native_*.deb

./install.sh check              # reports what is missing
sudo ./install.sh install       # copies files; does not change how you log in
sudo ./install.sh enable USER   # log USER in from the next boot
```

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

## License

[MIT](LICENSE). Kilix and its engine, a kitty fork, are separate programs under
the GPL version 3. kilix-os starts them and does not include their code. The boot picture is original artwork under the MIT license.
