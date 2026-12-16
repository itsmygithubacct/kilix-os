# Changelog

## 0.1.0

First version.

- Autologin session for one user on tty1: systemd, cage and the Kilix engine.
- Falls back to a text login after five failed starts in two minutes.
- Persistent panes with a 4 MiB replay journal each.
- A short engine configuration with system monitors and voice controls off.
- Installer with `check`, `install`, `enable`, `disable`, `splash` and
  `uninstall`. Autologin is refused for root and for passwordless sudo users.
- Fire kitten boot picture for Plymouth.
