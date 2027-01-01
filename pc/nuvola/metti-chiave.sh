#!/usr/bin/env bash
# Da lanciare a mano sul PC: chiede la chiave di Groq e la salva solo sul Raspberry.
exec ssh -t -i "$HOME/.ssh/@@CHIAVE_SSH@@" -o ConnectTimeout=10 @@UTENTE_PI@@@@@IP_RASPBERRY@@ 'bash ~/skynet-chiosco/nuvola/chiave.sh'
