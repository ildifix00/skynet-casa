#!/bin/bash
# Server di riserva di Skynet (Ubuntu 24.04, Oracle Ampere): Whisper raggiungibile SOLO da Tailscale.
# Uso: bash installa.sh   (chiede di aprire un link per entrare in Tailscale)
set -euo pipefail
MODELLO=${MODELLO:-small}
sudo apt-get update -q && sudo apt-get install -yq curl
command -v tailscale >/dev/null || curl -fsSL https://tailscale.com/install.sh | sudo sh
sudo tailscale status >/dev/null 2>&1 || sudo tailscale up --hostname skynet-riserva
IP=$(tailscale ip -4)
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sudo env UV_INSTALL_DIR=/usr/local/bin sh
id skynet >/dev/null 2>&1 || sudo useradd --system --create-home --home-dir /opt/skynet --shell /usr/sbin/nologin skynet
cd /opt
sudo -u skynet -H uv venv --allow-existing --python 3.12 /opt/skynet/venv
sudo -u skynet -H uv pip install --python /opt/skynet/venv/bin/python wyoming-faster-whisper==3.13.0 faster-whisper==1.2.1
sudo tee /etc/systemd/system/skynet-whisper.service >/dev/null <<S
[Unit]
Description=Whisper di riserva per Skynet, solo su Tailscale
After=network-online.target tailscaled.service
Wants=network-online.target
[Service]
User=skynet
ExecStart=/opt/skynet/venv/bin/python -m wyoming_faster_whisper --uri tcp://$IP:10300 --model $MODELLO --stt-library faster-whisper --device cpu --compute-type int8 --language it --beam-size 1 --data-dir /opt/skynet/modelli
Restart=always
RestartSec=10
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
ReadWritePaths=/opt/skynet
[Install]
WantedBy=multi-user.target
S
sudo systemctl daemon-reload && sudo systemctl enable skynet-whisper && sudo systemctl restart skynet-whisper
echo "Aspetto che scarichi il modello..."
for _ in $(seq 60); do (exec 3<>"/dev/tcp/$IP/10300") 2>/dev/null && { echo "PRONTO. Indirizzo per Skynet: $IP"; exit 0; }; sleep 5; done
echo "NON PARTE. Guarda: journalctl -u skynet-whisper -n 30"; exit 1
