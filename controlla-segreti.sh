#!/usr/bin/env bash
# Da lanciare prima di ogni pubblicazione: si ferma se trova qualcosa che somiglia a una chiave o a un file privato.
cd "$(dirname "$0")" || exit 1
male=0
F=$(git grep -nIE 'eyJ[A-Za-z0-9_-]{20,}|(sk-|gsk_|ghp_|gho_|glpat-|github_pat_|AIza)[-_A-Za-z0-9]{20,}|-----BEGIN|[A-Za-z0-9._%+-]+@(gmail|hotmail|outlook|libero|icloud)\.' -- . ':!controlla-segreti.sh' | cut -d: -f1,2)
[ -n "$F" ] && { echo "Sospetti:"; echo "$F"; male=1; }
C=$(git ls-files | grep -E '(^|/)(token[^/]*|chiave-[^/.]*|\.env|secrets\.yaml|config\.json|firma\.[^/]*)$|\.(log|db|onnx|tflite|apk)$')
[ -n "$C" ] && { echo "File da non pubblicare:"; echo "$C"; male=1; }
[ $male -eq 0 ] && echo "Nessuna chiave trovata." || exit 1
