# kilix-os

A bare-bones Debian or Fedora session that boots straight into
[Kilix](https://github.com/itsmygithubacct/kilix#readme) and runs nothing else.
It is meant for old laptops and other machines with little memory or storage.

![A kilix-os screen: one page across the top bar, the status widgets, and the volume card](docs/session.png)

**Status:** 0.7.2. There is no installer image: kilix-os is
a small set of files added to an existing Debian 13 or Fedora 45 system.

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
- Shows read-aloud, microphone, volume, Wi-Fi, battery and clock at the end of the top bar.
- Includes [tmux](https://github.com/tmux/tmux), its command-line helper `tb`
  and `nmtui` for joining networks.
- Has its own settings screens: `kilix-os config` and `kilix-os power-management`.
- Answers plain questions and requests with `kilix ask`.
- Shows notifications from programs in the top bar, without taking the keyboard,
  and sets reminders.
- Locks the screen on request, when idle, or before sleep.
- Shows a screensaver when idle: the flames of hell or the Matrix rain.
- Takes dictation and reads the screen aloud, offline. Neither stays in memory
  between uses.
- Can show [the fire kitten](docs/boot-splash.png) while the machine starts.

## kilix-os or Plebian-OS?

[Plebian-OS](https://github.com/itsmygithubacct/plebian-os#readme) is the full
system. kilix-os shares its terminal and leaves out the rest.

| | kilix-os | Plebian-OS |
|---|---|---|
| Session | systemd, cage, Kilix engine | LightDM, Xorg, Openbox, Pleb, Kilix |
| Desktop | none | Kilix 95 |
| Graphical programs | none set up | open in Kilix tabs |
| Voice | dictation with one small English model, read-aloud with eSpeak | a choice of models for both |
| Games, app catalog | no | yes |
| Telemetry sampler and session logs | off | on |
| Install | files on an existing Debian 13 or Fedora 45 | installer ISO |

## Install

You need Debian 13 or Fedora 45 on AMD64 and a working display driver with OpenGL 3.3.

### Debian 13

Download the ten `.deb` files, `SHA256SUMS` and the kilix-os source archive from the [Releases page](https://github.com/itsmygithubacct/kilix-os/releases) into one
directory, then check and install them there:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install --no-install-recommends ./kilix-*.deb ./tmux-cli_*.deb \
    ./plebian-model-sizer_*.deb physlock swayidle tmux network-manager polkitd cage libpam-systemd \
    libgl1-mesa-dri dbus-user-session fonts-dejavu-core fonts-vlgothic \
    pulseaudio pulseaudio-utils python3-gi
```

tmux, `tb` (the `tmux-cli` package, from
[tmux-browse](https://github.com/itsmygithubacct/tmux-browse)), `nmtui` (part of
NetworkManager), the screen locker (`physlock` and `swayidle`) and the model
sizer are required: `enable` refuses to continue without them.
`kilix-volume`, `kilix-dictation` and the sound packages are only needed for
their widgets, and `kilix-tools` for `kilix temps`, `memory` and `switch`. `kilix-ask`, `kilix-needle` and `kilix-content` are for `kilix ask`
and add-ons. `python3-gi` runs the notification service, and `libnotify-bin`
adds `notify-send` if you want it. `fonts-vlgothic` has the characters of the
Matrix rain; without it only the flames are shown. If you use PipeWire, keep it and leave out `pulseaudio`.

NetworkManager does not take over a connection that is already set up in
`/etc/network/interfaces`; move it yourself for `nmtui` and the Wi-Fi widget to
see it.

Unpack the kilix-os source archive and, inside it, run:

```sh
./install.sh check              # reports what is missing
sudo ./install.sh install       # copies files; does not change how you log in
sudo ./install.sh enable USER   # log USER in from the next boot
```

**Updates:** Debian's own updates do not cover these ten packages, because there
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

### Fedora 45

Download the eleven `.rpm` files that do not end in `.src.rpm`, `SHA256SUMS` and
the kilix-os source archive from the [Releases page](https://github.com/itsmygithubacct/kilix-os/releases)
into one directory. There is one more than for Debian, because Fedora has no
`physlock` of its own. Then check and install them there:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo dnf install --setopt=install_weak_deps=False $(ls *.rpm | grep -v '\.src\.rpm$') \
    cage swayidle tmux NetworkManager-tui polkit mesa-dri-drivers \
    dejavu-sans-mono-fonts dejavu-sans-fonts ipa-gothic-fonts python3-gobject-base \
    pipewire pipewire-pulseaudio wireplumber pulseaudio-utils alsa-ucm
```

Then run the same `install.sh` commands as on Debian. For the boot picture,
first install `plymouth-scripts`, `plymouth-plugin-script` and
`plymouth-plugin-label`; `splash on` rebuilds the start-up files of the newest
kernel with dracut, and later kernels get the picture by themselves.

What is different on Fedora:

- The session works with SELinux enforcing. It runs in the same domain as any
  other login of the user.
- `enable` turns off Fedora's `kmsconvt@tty1` as well as `getty@tty1`, and
  `disable` brings back the one Fedora uses. The other consoles keep theirs.
- Administrators are in the group `wheel`.
- `kilix-os config` sets the time zone, keyboard and language with `timedatectl`
  and `localectl`.
- The engine is built for Fedora 45's Python 3.15. `dnf` will not let a newer
  Fedora with another Python replace it silently: rebuild the packages first.

### Autologin and security

Anyone who can reach the keyboard gets the logged-in user's session without a
password. `enable` refuses root, and refuses a user who has passwordless sudo,
because the two together give root to whoever opens the lid. `kilix-os config`
can allow the pair after a warning.

Autologin is not protected by the screen lock: a restart opens the session again
without a password.

## The kilix-os command

| Command | What it does |
|---|---|
| `kilix-os config` | automatic login, sudo, users and passwords, Wi-Fi, time zone, keyboard, language, packages, add-ons, models |
| `kilix-os power-management` | what the lid and power button do, screensaver, lock and sleep when idle, brightness, Wi-Fi power saving |
| `kilix-os size` | memory, processor and storage, and which models would fit |
| `kilix-os lock` | lock the screen now, also on `Ctrl+Alt+L` |
| `kilix-os addon ID` | install one add-on |
| `kilix-os check` | report what is missing |

The screens run as you. A change to the whole machine goes through `sudo` and
asks for your password. `--print` shows a page as text and changes nothing.

**Lock:** the lock is a text screen that takes your password and blocks switching
to another console. It needs an account with a password. The panel stays lit
while locked. Remote logins are not affected. Out of the box nothing locks or sleeps on its own except the lid, which
follows Debian's default and puts the machine to sleep.

**Screensaver:** after 5 minutes without key or pointer use, one of two fills the
screen, at random: the flames of hell, where the Kilix fire kitten takes shape now
and then and bursts, or the Matrix rain. Any key or pointer movement ends it and
does nothing else. It waits while sound is playing, so it does not cover a film,
and while a program such as a browser asks the screen to stay on. It is not a
lock: nobody is asked for a password unless "Lock when idle" is also on. The time,
the choice and "Never" are in `kilix-os power-management`.

**Add-ons** come from the pinned
[Kilix catalog](https://github.com/itsmygithubacct/kilix-content) and are
installed for your user only: Help, a todo list, search, graphs, a PDF
viewer, scheduled tasks, and a few small tools. They need `git` and `make`, which
the screen offers to install.

**Models:** dictation is included, and Needle 2 can be added to let Ask understand
looser wording. The [Plebian model sizer](https://github.com/itsmygithubacct/kilix-system-monitor)
also lists larger models to show what the machine could run. kilix-os does not
install those.

## The kilix command

```sh
kilix ask "what's using the most memory?"
kilix ask "how many days until Christmas?"
kilix ask "find pdf files in Downloads"
kilix ask "what can you do?"      # lists every kind of question
kilix ask --repl                  # keep asking
```

Questions are answered directly, without a language model. Anything that would
do something is shown as a plan first and runs only when you type yes. Weather,
currency and public address questions use the network; the rest stay on the machine.

Ask can also open, close and type into panes, as in `kilix ask "split right"`,
once you allow it under Add-ons in `kilix-os config`. That lets any program
running as you control Kilix, so it is off by default. Starting coding sessions
and opening Kilix apps from Ask needs full Kilix. Requests that go to a plan are kept
in a private history file in your home directory; `KILIX_NEEDLE_HISTORY=0` turns that off.

Other commands:

| Command | What it does |
|---|---|
| `kilix pty` | the session manager of the pane broker, which keeps every shell running when Kilix restarts; also `list`, `observe ID`, `attach ID`, `journals`, `pane ID` and the rest of full Kilix's `kilix pty`, from any terminal, including over SSH |
| `kilix temps`, `kilix memory` | temperatures and fans; what uses memory |
| `kilix transcript` | what panes showed, once recording is on (`kilix transcript on`, or Add-ons in `kilix-os config`); `view ID` reads one |
| `kilix backup` | saves your kilix-os settings and the system ones in `~/kilix-os-backups`; `restore FILE` puts them back |
| `kilix font-size 13` | the text size, kept for the next login; `+2`, `-2` and `reset` too |
| `kilix help-search WORDS` | searches the Kilix guides, with the Help add-on |
| `kilix shell` | bash in this pane |
| `kilix screensaver` | the screensaver now; `flames` or `matrix` for that one. In a terminal elsewhere, as over SSH, it runs in that terminal, and `q` ends it |

These control the running Kilix, so they need "Let commands control Kilix panes"
under Add-ons in `kilix-os config`, which is off by default: `kilix ls`, `focus`,
`split`, `new-tab`, `pane`, `tab`, `watch`, `fullscreen`, `switch` (pick, rename
or close a pane from a list) and `@`. Without it, `font-size` applies at the next
login.

Recording keeps everything a pane shows, including anything secret a program
prints, up to 4 MB a pane and 64 MB in all, in `~/.local/gpu_terminal/kilix/state/transcripts`.
It is off until you turn it on. A backup holds no passwords.

`kilix help` lists them all. This is a small command written for kilix-os. Full
Kilix has many more, and `install.sh` leaves its `kilix` alone if it is already
in `/usr/bin`.

## Notifications

Programs send notifications the usual way, such as `notify-send` or a browser,
and so does `kilix notify "title" "text"`. The newest one shows in blue in the
top bar, beside the widgets, for a few seconds; urgent ones are red and stay
until you look. Then a bell shows how many you have not seen. Click it for the
list, where Enter opens a message or the program that sent it. Nothing pops up
over your work or takes the keyboard.

kilix-os also tells you about a low battery, a lost Wi-Fi connection, and a
command that took over 30 seconds in a pane you are not looking at.

```sh
kilix ask "remind me in 10 minutes to check the oven"
kilix remind at 7:30 to leave       # kilix remind alone lists and cancels them
kilix notifications                 # the list; also the bell
```

Reminders are user timers in systemd and do not survive a restart. The service
starts with the first message, keeps the last 50 in memory only, and exits a
few seconds after it was last used. The settings, such as showing only urgent
messages and the battery level to warn at, are in `kilix-os config`,
Notifications; `KILIX_CHROME_NOTICES=0` in `chrome.conf` turns it all off.
The locked screen shows no messages.

## Widgets

| Widget | Click | Double-click |
|---|---|---|
| Volume | a small volume card | the full mixer |
| Speaking head | read the current pane aloud, or stop | |
| Microphone | start or stop dictation | |
| Wi-Fi | the current connection | NetworkManager, to join a network |
| Battery | charge and state | show or hide the percentage |
| Clock | date, then calendar | |

**Dictation:** allow the microphone once by running `kilix-stt --grant-consent`
in Kilix. After that, click the microphone and speak. The text appears at the
prompt when you pause, and Enter is never pressed for you. Nothing you say leaves
the computer.

Vosk is loaded when you start and unloaded when you stop. On a 2014 Celeron
laptop that takes about two seconds, recognition keeps up with speech, and memory
use peaks near 260 MB. `idle_seconds` in `/etc/kilix-os/voice.json` sets how long
the voice service waits before it exits.

**Reading aloud:** click the speaking head. `espeak-ng "text"` reads any text.
`KILIX_VOICE_TTS_VOICE` (such as `en-gb`) and `KILIX_VOICE_TTS_RATE` (120, 150, 170,
200 or 240) in `chrome.conf` set the voice and speed.

A right-click on any widget but volume opens `kilix-os config`. Hide a widget in `chrome.conf`.

## Settings

| File | Purpose |
|---|---|
| `/etc/kilix-os/kilix.conf` | engine settings and key bindings |
| `/etc/kilix-os/chrome.conf` | which buttons and status items are shown |
| `/etc/kilix-os/voice.json` | how long the voice service stays after use |
| `/etc/kilix-os/session.conf` | persistent panes and their memory limit |
| `/etc/default/keyboard` (Debian), `/etc/vconsole.conf` (Fedora) | the keyboard layout, read when Kilix starts; `kilix-os config` changes it |
| `~/.local/gpu_terminal/kilix-os/kilix.conf` | your own engine settings, read last |
| `~/.local/gpu_terminal/kilix-os/power.conf` | your screensaver, lock and sleep times, written by `kilix-os power-management` |
| `~/.local/gpu_terminal/kilix-os/font-size` | the text size, written by `kilix font-size` |

| Keys | Action |
|---|---|
| `Ctrl+Alt+R` / `Ctrl+Alt+D` | split right / split down |
| `Alt+Arrows` | move between panes |
| `Ctrl+Alt+Z` | maximize or restore the pane |
| `Ctrl+Alt+W` | close the pane and end its shell |
| `Ctrl+Alt+L` | lock the screen |
| `Ctrl+Shift+T` | new page |
| `Ctrl+PageUp` / `Ctrl+PageDown` | previous / next page |
| Volume and brightness keys | louder, softer, mute; brighter, darker |

## Troubleshooting

Press `Ctrl+Alt+F2`, log in, and read the session's log:

```sh
journalctl -b -t kilix-os
```

Edits to the settings files apply at the next login, or with `Ctrl+Shift+F5`.

## Development

`sh tests/run.sh` runs the offline tests. They need no root, display or Kilix.
The boot picture's sources are in [art/](art/README.md).

`packaging/build.sh OUTDIR` rebuilds the ten packages and their source packages in a Debian 13 container, from the public commits in
[packaging/pins.env](packaging/pins.env). It adds one
[engine patch](packaging/patches/drawn-symbols.patch).

`packaging/fedora/build.sh RELEASEDIR OUTDIR` builds the Fedora 45 packages in a
Fedora container. It takes the source packages of a Debian build or release from
`RELEASEDIR`, after checking them against its `SHA256SUMS`, so both systems run
the same code. The spec files are in [packaging/fedora/specs](packaging/fedora/specs).

The widget symbols are finished drawings in `assets/widgets.ksym`, made once by
[Neuronte](https://github.com/itsmygithubacct/neuronte-v2) with
`art/symbols/draw.py`. Neuronte itself is not installed.

## License

[MIT](LICENSE). Kilix and its engine, a kitty fork, are separate programs under
the GPL version 3, and so are the voice service and the direct answers of `kilix ask`. kilix-os starts them and does not
include their code, apart from the engine patch in `packaging/patches` and
`packaging/kilix-ask/answer.py`, which are under the GPL version 3. Each release carries the matching source packages.
The Vosk library and speech model, by Alpha Cephei, are under the Apache license
2.0. eSpeak NG comes from Debian or Fedora. The Fedora build of `physlock` is
under the GPL version 2 or later. The boot picture is original artwork under the MIT license.
