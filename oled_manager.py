#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import subprocess
import time
import signal
import os
import random
import re
from pathlib import Path
from oled_ctl import clear, device, set_contrast
from datetime import datetime

# --- Config ---
CONFIG_FILE = "/etc/oled-screensaver.conf"
ANIM_DIR = Path("/usr/share/kvmd-oled/animations")
INFO_SERVICE = "kvmd-oled"
BLACKLIST = ["demo_opts.py"]
# Drop-in che di notte passa il contrasto a kvmd-oled ("zz": dopo gli override dell'utente)
DROPIN = Path(f"/run/systemd/system/{INFO_SERVICE}.service.d/zz-oled-screensaver-night.conf")
NIGHT_MODES = ("off", "dim")
# Registri SSD130x: il solo contrasto abbassa poco, pre-charge e VCOMH scuriscono davvero
DIM_PRECHARGE = 0x22
DIM_VCOMH = 0x20
# kvmd-oled e ogni animazione all'avvio reinizializzano il display (registri di default):
# nei primi DIM_WINDOW secondi di ogni fase i valori notturni si riscrivono ogni DIM_STEP
DIM_WINDOW = 6
DIM_STEP = 0.5

# --- Lettura config ---
SECTIONS = ("general", "rotate")

def parse_config(path=CONFIG_FILE):
    """{sezione: {chiave: valore}}; le chiavi prima di ogni sezione sono "general",
    a parità di chiave vale la prima"""
    sections = {"general": {}}
    if not os.path.exists(path):
        return sections
    current = "general"
    with open(path, "r") as f:
        for line in f:
            # commento in fondo alla riga: "15  # secondi", "[rotate]  # gradi"
            line = re.split(r"\s#", line.strip(), maxsplit=1)[0].strip()
            if line.startswith("[") and line.endswith("]"):
                current = line[1:-1].strip().lower()
                sections.setdefault(current, {})
                continue
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            sections[current].setdefault(k.strip(), v.strip())
    return sections

def read_config(key, default=None, section="general", path=CONFIG_FILE):
    """Valore di key nella sezione, o default"""
    return parse_config(path).get(section, {}).get(key, default)

def config_int(key, default, lo, hi, path=CONFIG_FILE):
    """Intero fra lo e hi; un valore non valido va nel log e vale il default"""
    value = read_config(key, None, path=path)
    if value is None:
        return default
    try:
        number = int(value)
    except ValueError:
        number = None
    if number is None or not lo <= number <= hi:
        print(f"{key} = {value}: use a number from {lo} to {hi}; using {default}", flush=True)
        return default
    return number

def config_time(key, default, path=CONFIG_FILE):
    """Orario "H:MM"; un valore non valido va nel log e vale il default"""
    value = read_config(key, None, path=path)
    if value is None:
        return default
    if re.fullmatch(r"([01]?[0-9]|2[0-3]):[0-5][0-9]", value):
        return value
    print(f"{key} = {value}: use a time like 23:00; using {default}", flush=True)
    return default

def rotation(name, path=CONFIG_FILE):
    """Rotazione dell'animazione da [rotate] in gradi -> passo luma 0..3"""
    value = read_config(name, "0", section="rotate", path=path)
    try:
        degrees = int(value)
    except ValueError:
        degrees = -1
    if degrees not in (0, 90, 180, 270):
        print(f"[rotate] {name} = {value}: use 0, 90, 180 or 270; using 0", flush=True)
        return 0
    return degrees // 90

def check_config(path=CONFIG_FILE):
    """Avvisi per le righe che il programma ignora o non capisce"""
    sections = parse_config(path)
    warnings = []
    for key, value in sections["general"].items():
        if key.endswith("_rotate"):
            warnings.append(f"{path}: {key} is ignored, rotation now goes in [rotate] in degrees")
        if key == "night_mode" and value not in NIGHT_MODES:
            warnings.append(f"{path}: night_mode = {value} is not off or dim, using off")
    for name in sections:
        if name not in SECTIONS:
            warnings.append(f"{path}: section [{name}] is ignored (use [general] or [rotate])")
    return warnings

INFO_TIME = config_int("info_time", 60, 1, 86400)
SCREENSAVER_TIME = config_int("screensaver_time", 30, 1, 86400)
NIGHT_OFF = config_time("night_off", "23:00")
NIGHT_ON = config_time("night_on", "07:00")
CONTRAST_DAY = config_int("contrast_day", 110, 0, 255)
CONTRAST_NIGHT = config_int("contrast_night", 0, 0, 255)
NIGHT_MODE = read_config("night_mode", "off")

# --- Global screensaver process ---
current_screensaver = None

def start_info(dim=False):
    os.system(f"systemctl start {INFO_SERVICE} 2>/dev/null")
    if dim:
        dim_phase_start()
    else:
        set_contrast(CONTRAST_DAY)

def stop_info():
    os.system(f"systemctl stop {INFO_SERVICE} 2>/dev/null")

def launch_screensaver(script_path, rotate=0):
    global current_screensaver
    current_screensaver = subprocess.Popen(
        ["python3", str(script_path), "--rotate", str(rotate)]
    )

def stop_screensaver():
    global current_screensaver
    if current_screensaver:
        current_screensaver.terminate()
        try:
            current_screensaver.wait(timeout=5)
        except subprocess.TimeoutExpired:
            current_screensaver.kill()
        current_screensaver = None
    # SIGTERM salta l'atexit di luma: senza clear() resta acceso l'ultimo frame
    clear()

def apply_dim():
    """Luminosità notturna: pre-charge e VCOMH bassi, poi contrast_night"""
    d = device()
    d.command(0xD9, DIM_PRECHARGE)
    d.command(0xDB, DIM_VCOMH)
    d.contrast(max(0, min(255, CONTRAST_NIGHT)))

def dim_phase_start():
    """Riscrive i valori notturni finché l'init di kvmd-oled o dell'animazione è passato"""
    for _ in range(int(DIM_WINDOW / DIM_STEP)):
        time.sleep(DIM_STEP)
        apply_dim()

def exec_start_argv(show_output):
    """argv[] dall'output di `systemctl show -p ExecStart --value`"""
    if "argv[]=" not in show_output:
        return None
    return show_output.split("argv[]=", 1)[1].split(" ;", 1)[0].strip()

def systemctl_show_exec_start():
    result = subprocess.run(
        ["systemctl", "show", INFO_SERVICE, "-p", "ExecStart", "--value"],
        capture_output=True, text=True,
    )
    return result.stdout

def install_night_dropin(contrast):
    """kvmd-oled reimposta il suo contrasto a ogni ridisegno: di notte gli si passa contrast_night"""
    remove_night_dropin()  # l'ExecStart va letto senza il nostro drop-in
    argv = exec_start_argv(systemctl_show_exec_start())
    if not argv:
        print(f"{INFO_SERVICE}: ExecStart not found, info screen keeps its contrast", flush=True)
        return
    DROPIN.parent.mkdir(parents=True, exist_ok=True)
    DROPIN.write_text(
        "[Service]\nExecStart=\n"
        f"ExecStart={argv} --contrast {contrast} --low-contrast {contrast}\n"
    )
    os.system("systemctl daemon-reload")

def remove_night_dropin():
    """Al mattino pre-charge e VCOMH tornano di default con l'init della fase successiva"""
    if DROPIN.exists():
        DROPIN.unlink()
        os.system("systemctl daemon-reload")
        return True
    return False

def clean_stale_dropin():
    """Drop-in rimasto da un'uscita brusca: kvmd-oled potrebbe girare ancora col contrasto notturno"""
    if remove_night_dropin():
        stop_info()

def minutes(hhmm):
    """ "7:00" o "07:00" -> minuti dalla mezzanotte"""
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)

def is_night(now, night_off, night_on):
    """Orari "H:MM"; la notte va da night_off a night_on, uguali = nessuna notte"""
    now, off, on = minutes(now), minutes(night_off), minutes(night_on)
    if off <= on:
        return off <= now < on
    return now >= off or now < on

def enter_night():
    """Pulisce e spegne il display (contrasto 0 non basta: i pixel restano accesi)"""
    stop_info()
    stop_screensaver()
    device().hide()

def leave_night():
    device().show()

def signal_handler(sig, frame):
    stop_info()
    stop_screensaver()
    remove_night_dropin()
    set_contrast(CONTRAST_DAY)
    exit(0)

def now_hhmm():
    return datetime.now().strftime("%H:%M")

def main():
    for warning in check_config():
        print(warning, flush=True)
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    dim = NIGHT_MODE == "dim"
    clean_stale_dropin()
    night = False
    while True:
        if is_night(now_hhmm(), NIGHT_OFF, NIGHT_ON):
            if not night:
                if dim:
                    stop_info()  # riparte con il drop-in
                    install_night_dropin(CONTRAST_NIGHT)
                else:
                    enter_night()
                night = True
            if dim:
                run_cycle(dim=True)
            else:
                time.sleep(60)
            continue
        if night:
            if dim:
                remove_night_dropin()
            else:
                leave_night()
            night = False
        run_cycle()

def run_cycle(dim=False):
    """Un giro: info KVM, poi uno screensaver a caso; dim = luminosità notturna"""
    # Mostra info KVM
    start_info(dim)
    time.sleep(max(0, INFO_TIME - DIM_WINDOW) if dim else INFO_TIME)
    stop_info()

    # Sceglie uno screensaver casuale
    scripts = [
        f for f in ANIM_DIR.glob("*.py")
        if f.name not in BLACKLIST
    ]
    if not scripts:
        return
    scr = random.choice(scripts)

    # Rotazione opzionale
    rotate_val = rotation(scr.stem)

    # Lancia screensaver
    launch_screensaver(scr, rotate_val)
    if dim:
        dim_phase_start()
    time.sleep(max(0, SCREENSAVER_TIME - DIM_WINDOW) if dim else SCREENSAVER_TIME)
    stop_screensaver()

if __name__ == "__main__":
    main()
