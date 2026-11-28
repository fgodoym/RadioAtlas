#!/bin/bash
# Lanzador del display RadioAtlas — pantalla 1024x600, vertical (rotate right)
# 27/11: modo fijo + vigía: si la pantalla se conecta después del arranque,
# configura la salida y reinicia la app para que tome el tamaño completo.
export PYTHONUNBUFFERED=1
export SDL_AUDIODRIVER=dummy
export HOME=/home/qzzk
APP=/home/qzzk/display_receptor.py
LOG=/tmp/radioatlas_receptor.log
ESTADO=/sys/class/drm/card0-HDMI-A-1/status
poner_pantalla() {
  xrandr --output HDMI-1 --mode 1024x600 --rotate right 2>/dev/null \
    || xrandr --output HDMI-1 --auto --rotate right
}
(
  prev=$(cat $ESTADO)
  while sleep 3; do
    cur=$(cat $ESTADO)
    if [ "$cur" = connected ] && [ "$prev" != connected ]; then
      sleep 2; poner_pantalla; pkill -f "python3 -u $APP"
    fi
    prev=$cur
  done
) &
poner_pantalla
while true; do
  python3 -u $APP >> $LOG 2>&1
  sleep 2
done
