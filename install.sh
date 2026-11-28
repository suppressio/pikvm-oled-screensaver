#!/bin/bash
set -e

OLED_DIR="/usr/share/kvmd-oled"
SERVICE_FILE="/etc/systemd/system/oled-manager.service"

echo "Creazione cartelle..."
mkdir -p "$OLED_DIR/animations"

echo "Copia dei file..."
cp oled_ctl.py "$OLED_DIR/"
cp oled_manager.py "$OLED_DIR/"
cp animations/*.py "$OLED_DIR/animations/"

# demo_opts.py (helper dei luma examples) gira come root: scaricato da un commit
# fisso, mai da un branch che può cambiare
LUMA_EXAMPLES_COMMIT=12eab403bac1097757dea7eca5932ab801179ef1
echo "Scarico demo_opts.py..."
wget -q -O "$OLED_DIR/animations/demo_opts.py" \
    "https://raw.githubusercontent.com/sadotn/luma.oled.examples/$LUMA_EXAMPLES_COMMIT/examples/demo_opts.py"

echo "Creazione systemd service..."
cat <<EOF > "$SERVICE_FILE"
[Unit]
Description=PiKVM OLED Manager
After=kvmd.service

[Service]
WorkingDirectory=$OLED_DIR
ExecStart=/usr/bin/python3 -m oled_manager
Restart=always

[Install]
WantedBy=multi-user.target
EOF

echo "Ricarico systemd e abilito il servizio..."
systemctl daemon-reload
systemctl enable oled-manager
systemctl start oled-manager

echo "Installazione completata."

