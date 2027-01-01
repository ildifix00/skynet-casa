#!/usr/bin/env bash
# Salva la chiave di Groq sul Raspberry. Si scrive qui, senza vederla sullo schermo: mai in chat e mai nei file del progetto.
set -euo pipefail
umask 077; F="$(dirname "$(readlink -f "$0")")/chiave-groq"
read -rsp "Incolla la chiave di Groq e premi Invio: " K; echo; K="$(printf %s "$K" | tr -d '[:space:]')"
[[ $K == gsk_* ]] || { echo "Non sembra una chiave di Groq: inizia con gsk_. Non ho salvato niente."; exit 1; }
C=$(printf 'header = "Authorization: Bearer %s"\n' "$K" | curl -s -o /dev/null -w '%{http_code}' -m 15 -K - https://api.groq.com/openai/v1/models || true)
[ "$C" = 200 ] || { echo "Groq non accetta la chiave (codice $C). Non ho salvato niente."; exit 1; }
printf %s "$K" > "$F"; systemctl --user restart skynet-nuvola 2>/dev/null || true; echo "Chiave salvata e accettata da Groq."
