#!/bin/bash
set -eo pipefail

OLED_DIR="/usr/share/kvmd-oled/animations"
# Le animazioni girano come root: sempre da un commit fisso, mai da un branch
LUMA_EXAMPLES_COMMIT=12eab403bac1097757dea7eca5932ab801179ef1
RAW_BASE="https://raw.githubusercontent.com/sadotn/luma.oled.examples/$LUMA_EXAMPLES_COMMIT/examples"
TARBALL="https://codeload.github.com/sadotn/luma.oled.examples/tar.gz/$LUMA_EXAMPLES_COMMIT"

mkdir -p "$OLED_DIR"

echo "Seleziona cosa scaricare:"
echo "1) Demo base (consigliato)"
echo "2) Tutte le demo (richiede risorse aggiuntive)"
read -rp "Scelta [1/2]: " CHOICE

if [ "$CHOICE" == "1" ]; then
    echo "Scarico demo base..."
    # whitelist dei file base verificati
    WHITELIST=("matrix.py" "game_of_life.py")
    for f in "${WHITELIST[@]}"; do
        echo "  -> $f"
        wget -q -O "$OLED_DIR/$f" "$RAW_BASE/$f"
    done
elif [ "$CHOICE" == "2" ]; then
    echo "Scarico tutte le demo (anche sottocartelle)..."
    TMPDIR=$(mktemp -d)
    wget -q -O - "$TARBALL" | tar -xz -C "$TMPDIR" --strip-components=1
    rsync -a --exclude demo_opts.py "$TMPDIR/examples/" "$OLED_DIR/"
    rm -rf "$TMPDIR"
else
    echo "Scelta non valida. Esco."
    exit 1
fi

echo "Download completato."

