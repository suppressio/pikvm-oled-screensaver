🌐 **English** | [Italiano](README.it.md)

# PiKVM OLED screensaver

A screensaver for the small OLED display of a [PiKVM](https://pikvm.org): it alternates the usual PiKVM information screen with a random animation, so the same pixels are not lit all day, and at night turns the display off or keeps the cycle going, very dimmed.

- Alternates the PiKVM info screen (60 s) and a random animation (30 s); both times can be changed.
- Night hours (by default from 23:00 to 07:00) with the display off, or with the usual cycle at night brightness.
- Three animations included (bouncing squares, orbiting dots, rain grid); more can be downloaded from the [luma.oled examples](https://github.com/sadotn/luma.oled.examples).
- Optional rotation per animation.

## Install

On the PiKVM, as root. The PiKVM file system is read-only: make it writable with `rw` first, and go back with `ro` at the end.

```bash
rw
git clone https://github.com/suppressio/pikvm-oled-screensaver.git
cd pikvm-oled-screensaver
./install.sh
ro
```

`install.sh` copies the program and the included animations to `/usr/share/kvmd-oled/`, downloads `demo_opts.py` (the display helper of the luma examples, from a fixed commit), then creates, enables and starts the `oled-manager` service.

To add more animations (`rw` first): `./fetch_animations.sh` asks whether to download only the basic ones (`matrix`, `game_of_life`) or all the luma examples.

## Configuration

Optional file `/etc/oled-screensaver.conf`, one `key = value` per line (`#` for comments, also at the end of a line, after a space). Missing keys keep their default; an invalid value is reported in the journal at start-up and the default is used.

| Key | Default | Meaning |
|---|---|---|
| `info_time` | `60` | seconds of PiKVM info screen |
| `screensaver_time` | `30` | seconds of animation |
| `night_off` | `23:00` | start of the night |
| `night_on` | `07:00` | end of the night (same as `night_off`: no night) |
| `night_mode` | `off` | at night: `off` switches the display off, `dim` keeps the cycle going at night brightness |
| `contrast_night` | `0` | night contrast with `night_mode = dim` (0–255) |

By day the brightness is PiKVM's own (`oled.contrast` in the kvmd config, see `kvmd -m`). Up to v0.3 there was a `contrast_day` key: it had no effect and is gone.

With `night_mode = dim` the contrast alone dims an SSD130x display very little, so at night the program also lowers its pre-charge and VCOMH registers. The PiKVM info screen sets its own contrast at every redraw: at night `kvmd-oled` is restarted with `--contrast <contrast_night>` through a runtime drop-in in `/run/systemd/system/kvmd-oled.service.d/`, removed in the morning (and at every start of the service). It is built from the current `ExecStart`, so simple customisations (extra options) are kept; systemd prefixes such as `-` and arguments with spaces or `%` are not. At the start of every phase the display may stay bright for up to half a second: `kvmd-oled` and every animation reset it when they start.

These keys go at the top of the file or in a `[general]` section. The rotation of each animation goes in a `[rotate]` section, in degrees (`0`, `90`, `180`, `270`; anything else is logged and treated as `0`):

```ini
[general]
night_off = 23:00

[rotate]
matrix = 180
```

The key in `[rotate]` is the animation's file name without `.py`. Up to v0.2 rotation was `<animation>_rotate = 0..3`: that syntax and unknown sections are now ignored, with a warning in the journal at start-up.

The file is read when the service starts (`[rotate]` at every animation): `systemctl restart oled-manager` after a change.

## Uninstall

```bash
rw
systemctl disable --now oled-manager
rm /etc/systemd/system/oled-manager.service
rm -r /usr/share/kvmd-oled/oled_ctl.py /usr/share/kvmd-oled/oled_manager.py /usr/share/kvmd-oled/animations
systemctl daemon-reload
systemctl start kvmd-oled
ro
```
