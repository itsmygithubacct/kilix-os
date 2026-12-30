# Changelog

## 0.9.1

- Both screensavers need far less of the computer. They send the terminal one
  small picture a frame instead of a screen full of changing characters. On a
  laptop with a Celeron N2930 the terminal takes 10% of one core for either,
  instead of 22% for the Matrix rain and 35% for the flames. Without a graphics
  chip, as in many virtual machines, it stays as it was.
- The Matrix rain stops at any key, as the flames did, also when it was started
  by hand in a terminal, and it ends when its terminal goes away.
- Both are built from the Kilix source, from its branch `work/screensavers`.
  Needs the new `kilix-native`.

## 0.9.0

- A screensaver after 5 minutes without key or pointer use: at random the flames
  of hell, in which the Kilix fire kitten now and then takes shape and bursts, or
  the Matrix rain. Any key or pointer movement ends it, and it waits while sound
  is playing. `kilix-os power-management` sets the time and which one, or turns
  it off; `kilix screensaver` starts it now. Needs the new `kilix-native`, and a
  small Japanese font for the Matrix rain.

## 0.8.0

- Fedora 45: packages, `install.sh`, the boot picture and the settings screens
  work there too, with SELinux enforcing.
- Kilix uses the keyboard layout of the system, whether the installer or
  `kilix-os config` set it. Until now it always had a US layout.
- The first dictation after a start works with PipeWire. It heard nothing,
  because the microphone was not there yet.
- The volume and brightness keys of a laptop work.
- `kilix-os power-management` shows what the lid really does, also when another
  file decides it, and names that file when a change would have no effect.
- The session no longer waits up to 20 seconds to restart after an engine crash
  when `/bin/sh` is bash.
- The source package of `kilix-dictation` holds the Vosk library, which was
  missing. The other Debian packages are the same as in 0.7.2.

## 0.7.2

- The terminal type `xterm-kitty` is installed for the whole system, so `tmux`
  and other full-screen programs start when you connect with SSH from Kilix.

## 0.7.1

- `kilix fullscreen` works: it failed with "Remote control is allowed over a
  socket only".

## 0.7.0

- More of Kilix's commands: `kilix ls`, `focus`, `split`, `new-tab`, `pane`,
  `tab`, `watch`, `fullscreen` and `switch` for panes and pages, once control of
  panes is allowed; `font-size`; `temps` and `memory`; and all of `kilix pty`.
- `kilix transcript`: recording of what panes show, off until turned on.
- `kilix backup`: save and restore the kilix-os settings.
- `kilix help-search` and `kilix shell`.
- New package `kilix-tools`.

## 0.6.1

- `kilix pty`: the pane broker's session manager, and its list, status,
  observe, attach and kill commands.

## 0.6.0

- Notifications: programs that send them, `kilix notify` and Kilix itself show
  in the top bar, then as a bell with a count; a click opens the list. A small
  service starts with the first message and exits when idle.
- Messages for a low battery, lost Wi-Fi and a long command finished in
  another pane.
- Reminders, timers and alarms with `kilix remind` or `kilix ask "remind me…"`.
- Needs `python3-gi`.

## 0.5.0

- New `kilix` command. `kilix ask` answers questions about the machine, the
  time, sums, units and the weather, and runs plain requests after showing a
  plan. It is included, in the new `kilix-ask` and `kilix-needle` packages, and
  no longer an add-on.
- Tango blue in place of orange for the pages, the active pane and the cursor, with the
  Tango terminal palette.
- A right-click on a widget opens the kilix-os settings.

## 0.4.0

- Dictation uses the Vosk small English model in place of Whistle, and
  keeps up with speech on a slow processor.
- A new widget reads the current pane aloud with eSpeak.
- The voice service leaves memory about two seconds after its last use.
- New settings file `/etc/kilix-os/voice.json`.

## 0.3.0

- New `kilix-os` command. `kilix-os config` manages automatic login, sudo, users,
  passwords, Wi-Fi, region, packages, add-ons and models. `kilix-os
  power-management` sets the lid, power button, lock, sleep, brightness and Wi-Fi
  power saving.
- A screen lock: on request, when idle, or before sleep. `physlock` and
  `swayidle` are now required.
- `kilix-os size` and the new `plebian-model-sizer` package show what the machine
  can run.
- Add-ons from the Kilix catalog, with the new `kilix-content` package.

## 0.2.1

- tmux, `tb` and `nmtui` are required. `install.sh check` reports them when they
  are missing, and `enable` refuses to continue.
- New `tmux-cli` package with the `tb` command.

## 0.2.0

- Volume, microphone and Wi-Fi widgets beside the battery and the clock.
- Offline dictation with the Whistle model, in the new `kilix-dictation` package.
- Widget symbols drawn ahead of time by Neuronte, in one 45 KB file.
- Pages fill the top bar up to the widgets.
- A normal mouse pointer in place of a grey block.
- Upgrades replace settings files you have not edited.
- Downloadable packages with their sources, and the script that builds them.

## 0.1.0

First version.

- Autologin session for one user on tty1: systemd, cage and the Kilix engine.
- Falls back to a text login after five failed starts in two minutes.
- Persistent panes with a 4 MiB replay journal each.
- A short engine configuration with system monitors and voice controls off.
- Installer with `check`, `install`, `enable`, `disable`, `splash` and
  `uninstall`. Autologin is refused for root and for passwordless sudo users.
- Fire kitten boot picture for Plymouth.
