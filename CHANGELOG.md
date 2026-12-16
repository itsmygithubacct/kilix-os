# Changelog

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
