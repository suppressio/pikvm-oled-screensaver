# oled_ctl.py: il display OLED del manager, aperto alla prima richiesta

_device = None

def device():
    """Restituisce l'istanza del dispositivo OLED"""
    global _device
    if _device is None:
        # Import qui: demo_opts esiste solo sul PiKVM (lo scarica install.sh)
        from animations.demo_opts import get_device
        _device = get_device()
    return _device

def clear():
    """Pulisce lo schermo"""
    device().clear()

def set_contrast(value: int):
    """Imposta il contrasto, limitato a 0-255 (luma rifiuta il resto)"""
    device().contrast(max(0, min(255, int(value))))
