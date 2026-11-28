🌐 [English](README.md) | **Italiano**

# PiKVM OLED screensaver

Uno screensaver per il piccolo display OLED di un [PiKVM](https://pikvm.org): alterna la solita schermata informativa di PiKVM a un'animazione casuale, così non restano accesi tutto il giorno gli stessi pixel, e di notte spegne il display o continua il ciclo, molto attenuato.

- Alterna la schermata info di PiKVM (60 s) e un'animazione casuale (30 s); entrambi i tempi si possono cambiare.
- Ore notturne (di default dalle 23:00 alle 07:00) con il display spento, oppure con il solito ciclo a luminosità notturna.
- Tre animazioni incluse (quadrati che rimbalzano, punti in orbita, pioggia su griglia); altre si possono scaricare dagli [esempi di luma.oled](https://github.com/sadotn/luma.oled.examples).
- Rotazione facoltativa per ogni animazione.

## Installazione

Sul PiKVM, da root. Il file system di PiKVM è in sola lettura: rendilo scrivibile con `rw` prima, e torna indietro con `ro` alla fine.

```bash
rw
git clone https://github.com/suppressio/pikvm-oled-screensaver.git
cd pikvm-oled-screensaver
./install.sh
ro
```

`install.sh` copia il programma e le animazioni incluse in `/usr/share/kvmd-oled/`, scarica `demo_opts.py` (l'aiuto per il display degli esempi luma, da un commit fisso), poi crea, abilita e avvia il servizio `oled-manager`.

Per aggiungere altre animazioni (prima `rw`): `./fetch_animations.sh` chiede se scaricare solo quelle di base (`matrix`, `game_of_life`) o tutti gli esempi luma.

## Configurazione

File facoltativo `/etc/oled-screensaver.conf`, una `chiave = valore` per riga (`#` per i commenti, anche in fondo alla riga, dopo uno spazio). Le chiavi assenti mantengono il default; un valore non valido viene segnalato nel journal all'avvio e si usa il default.

| Chiave | Default | Significato |
|---|---|---|
| `info_time` | `60` | secondi di schermata info di PiKVM |
| `screensaver_time` | `30` | secondi di animazione |
| `night_off` | `23:00` | inizio della notte |
| `night_on` | `07:00` | fine della notte (uguale a `night_off`: niente notte) |
| `night_mode` | `off` | di notte: `off` spegne il display, `dim` continua il ciclo a luminosità notturna |
| `contrast_night` | `0` | contrasto di notte con `night_mode = dim` (0–255) |

Di giorno la luminosità è quella di PiKVM (`oled.contrast` nella configurazione di kvmd, vedi `kvmd -m`). Fino alla v0.3 c'era una chiave `contrast_day`: non aveva effetto ed è stata tolta.

Con `night_mode = dim` il solo contrasto abbassa pochissimo un display SSD130x, quindi di notte il programma abbassa anche i suoi registri di pre-charge e VCOMH. La schermata informativa di PiKVM reimposta il suo contrasto a ogni ridisegno: di notte `kvmd-oled` viene riavviato con `--contrast <contrast_night>` tramite un drop-in temporaneo in `/run/systemd/system/kvmd-oled.service.d/`, tolto al mattino (e a ogni avvio del servizio). Il drop-in nasce dall'`ExecStart` attuale, quindi le personalizzazioni semplici (opzioni in più) restano valide; i prefissi di systemd come `-` e gli argomenti con spazi o `%` no. All'inizio di ogni fase il display può restare luminoso fino a mezzo secondo: `kvmd-oled` e ogni animazione lo reimpostano quando partono.

Queste chiavi vanno in cima al file o in una sezione `[general]`. La rotazione di ogni animazione va in una sezione `[rotate]`, in gradi (`0`, `90`, `180`, `270`; ogni altro valore finisce nel log e vale `0`):

```ini
[general]
night_off = 23:00

[rotate]
matrix = 180
```

La chiave in `[rotate]` è il nome del file dell'animazione senza `.py`. Fino alla v0.2 la rotazione era `<animazione>_rotate = 0..3`: quella sintassi e le sezioni sconosciute ora vengono ignorate, con un avviso nel journal all'avvio.

Il file viene letto all'avvio del servizio (`[rotate]` a ogni animazione): dopo una modifica, `systemctl restart oled-manager`.

## Disinstallazione

```bash
rw
systemctl disable --now oled-manager
rm /etc/systemd/system/oled-manager.service
rm -r /usr/share/kvmd-oled/oled_ctl.py /usr/share/kvmd-oled/oled_manager.py /usr/share/kvmd-oled/animations
systemctl daemon-reload
systemctl start kvmd-oled
ro
```
