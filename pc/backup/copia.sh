#!/bin/bash
# Copia l'ultimo backup di Home Assistant sul disco da 1 TB. Il vecchio si cancella solo dopo aver controllato quello nuovo.
set -euo pipefail
DA=/home/@@UTENTE_PI@@/homeassistant/backups; A=/mnt/foto/backup-homeassistant
findmnt -n /mnt/foto >/dev/null || { echo "disco da 1 TB non montato"; exit 1; }
nuovo=$(find "$DA" -maxdepth 1 -name '*.tar' -printf '%T@ %p\n' | sort -n | tail -1 | cut -d' ' -f2-)
[ -n "$nuovo" ] || { echo "nessun backup da copiare"; exit 1; }
install -d -m 700 "$A"; nome=$(basename "$nuovo")
if ! cmp -s "$nuovo" "$A/$nome"; then
  cp "$nuovo" "$A/nuovo.parziale"; sync "$A/nuovo.parziale"; cmp "$nuovo" "$A/nuovo.parziale"
  tar tf "$A/nuovo.parziale" | grep -q backup.json; mv "$A/nuovo.parziale" "$A/$nome"
fi
find "$A" -maxdepth 1 -name '*.tar' ! -name "$nome" -delete
echo "copiato: $(du -h "$A/$nome" | cut -f1)"
