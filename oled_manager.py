#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import subprocess
import time
import signal
import os
import random
from pathlib import Path
from oled_ctl import clear, device, fade
from datetime import datetime

# --- Config ---
CONFIG_FILE = "/etc/oled-screensaver.conf"
ANIM_DIR = Path("/usr/share/kvmd-oled/animations")
INFO_SERVICE = "kvmd-oled"
BLACKLIST = ["demo_opts.py"]

# --- Lettura config ---
def read_config(key, default=None, section="general", path=CONFIG_FILE):
    """Valore di key nella sezione; le chiavi prima di ogni sezione sono "general" """
    if not os.path.exists(path):
        return default
    current = "general"
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if line.startswith("[") and line.endswith("]"):
                current = line[1:-1].strip().lower()
                continue
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if current == section and k.strip() == key:
                return v.strip()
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

SECTIONS = ("general", "rotate")

def check_config(path=CONFIG_FILE):
    """Avvisi per le righe che il programma ignora: sezioni sconosciute, vecchio <nome>_rotate"""
    warnings = []
    if not os.path.exists(path):
        return warnings
    current = "general"
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if line.startswith("[") and line.endswith("]"):
                current = line[1:-1].strip().lower()
                if current not in SECTIONS:
                    warnings.append(f"{path}: section [{current}] is ignored (use [general] or [rotate])")
                continue
            if current == "general" and "=" in line and not line.startswith("#"):
                key = line.split("=", 1)[0].strip()
                if key.endswith("_rotate"):
                    warnings.append(f"{path}: {key} is ignored, rotation now goes in [rotate] in degrees")
    return warnings

INFO_TIME = int(read_config("info_time", 60))
SCREENSAVER_TIME = int(read_config("screensaver_time", 30))
NIGHT_OFF = read_config("night_off", "23:00")
NIGHT_ON = read_config("night_on", "07:00")
CONTRAST_DAY = int(read_config("contrast_day", 110))

# --- Global screensaver process ---
current_screensaver = None

def start_info():
    os.system(f"systemctl start {INFO_SERVICE} 2>/dev/null")
    fade(CONTRAST_DAY)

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
    fade(CONTRAST_DAY)
    exit(0)

def now_hhmm():
    return datetime.now().strftime("%H:%M")

def main():
    for warning in check_config():
        print(warning, flush=True)
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    night = False
    while True:
        if is_night(now_hhmm(), NIGHT_OFF, NIGHT_ON):
            if not night:
                enter_night()
                night = True
            time.sleep(60)
            continue
        if night:
            leave_night()
            night = False
        run_cycle()

def run_cycle():
    """Un giro di giorno: info KVM, poi uno screensaver a caso"""
    # Mostra info KVM
    start_info()
    time.sleep(INFO_TIME)
    stop_info()

    # Sceglie uno screensaver casuale
    scripts = [
        f for f in ANIM_DIR.glob("*.py")
        if f.name not in BLACKLIST
    ]    
    if not scripts:
        return
    #scr = scripts[int(time.time()) % len(scripts)]
    scr = random.choice(scripts)

    # Rotazione opzionale
    rotate_val = rotation(scr.stem)

    # Lancia screensaver
    launch_screensaver(scr, rotate_val)
    time.sleep(SCREENSAVER_TIME)
    stop_screensaver()

if __name__ == "__main__":
    main()
