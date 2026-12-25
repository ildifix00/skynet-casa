#!/bin/bash
# Apre Home Assistant a schermo intero quando uno schermo HDMI è collegato.
export XDG_RUNTIME_DIR=/run/user/$(id -u) WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-wayland-0}
exec 9>"$XDG_RUNTIME_DIR/skynet-chiosco.lock"; flock -n 9 || exit 0
until grep -qx connected /sys/class/drm/card*-HDMI-A-*/status; do sleep 5; done
until curl -s -o /dev/null -m 3 http://127.0.0.1:8790/dati; do sleep 3; done
while true; do
  # A segnale HDMI spento Chromium si apre in finestra: prima si accende lo schermo
  curl -s -o /dev/null -m 5 -X POST http://127.0.0.1:8790/sveglia; sleep 2
  chromium --ozone-platform=wayland --kiosk --enable-wayland-ime --noerrdialogs --disable-infobars --disable-session-crashed-bubble \
    --password-store=basic --autoplay-policy=no-user-gesture-required --lang=it \
    --user-data-dir="$HOME/skynet-chiosco/profilo" http://127.0.0.1:8790
  sleep 5
done
