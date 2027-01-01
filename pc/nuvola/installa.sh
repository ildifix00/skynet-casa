#!/usr/bin/env bash
# Dal PC, con Git Bash, nella cartella skynet-pc: bash nuvola/installa.sh   (per tornare indietro: bash nuvola/installa.sh togli)
set -euo pipefail
cd "$(dirname "$0")/.."
OPZ=(-i "$HOME/.ssh/@@CHIAVE_SSH@@" -o ConnectTimeout=10); PI=@@UTENTE_PI@@@@@IP_RASPBERRY@@
AMB='export XDG_RUNTIME_DIR=/run/user/$(id -u); cd ~/skynet-chiosco'
if [ "${1:-}" = togli ]; then
  node installa-nuvola.js togli
  ssh "${OPZ[@]}" $PI "$AMB; systemctl --user disable --now skynet-nuvola; rm -f nuvola/chiave-groq; echo 'Groq spento, chiave cancellata dal Raspberry.'"; exit
fi
tar cf - nuvola/nuvola.py nuvola/chiave.sh nuvola/skynet-nuvola.service orecchio/orecchio.py orecchio/regole.py schermo/server.py | ssh "${OPZ[@]}" $PI "set -e; $AMB
P=prima-di-groq; [ -d \$P ] || { mkdir -p \$P; cp --parents orecchio/orecchio.py orecchio/regole.py schermo/server.py \$P/; }
tar xf -; python3 -m py_compile nuvola/nuvola.py orecchio/orecchio.py orecchio/regole.py schermo/server.py
cp nuvola/skynet-nuvola.service ~/.config/systemd/user/; systemctl --user daemon-reload; systemctl --user enable skynet-nuvola; systemctl --user restart skynet-nuvola"
if ! ssh "${OPZ[@]}" $PI "test -s ~/skynet-chiosco/nuvola/chiave-groq"; then
  echo "Manca la chiave di Groq. La inserisce l'utente, in una finestra di Git Bash sua, con:"
  echo "  bash $(pwd)/nuvola/metti-chiave.sh"
  echo "Poi rilanciare: bash nuvola/installa.sh"; exit 2
fi
node installa-nuvola.js
node aggiungi-nomi.js
ssh "${OPZ[@]}" $PI "$AMB; sudo systemctl restart skynet-orecchio; systemctl --user restart skynet-schermo; sudo docker restart jarvis-speech-to-phrase >/dev/null; sleep 4; curl -s http://127.0.0.1:11435/salute; echo; systemctl --user is-active skynet-nuvola skynet-schermo; systemctl is-active skynet-orecchio"
