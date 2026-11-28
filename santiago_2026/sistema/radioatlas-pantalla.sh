#!/bin/bash
# Prende/apaga la pantalla según horario. Corre cada 5 min desde cron.
# 28/11: DPMS no servía (la app al redibujar volvía a prender la salida).
# Ahora: fuera de horario se corta la salida HDMI (xrandr --off) y se PAUSA la
# app (no gasta CPU ni calienta). Al volver el horario se reactiva la salida y
# se reinicia la app (el lanzador la vuelve a abrir con el tamaño correcto).
export DISPLAY=:0
xset q >/dev/null 2>&1 || exit 0                     # X aún no está
APP='python3 -u /home/qzzk/(rio_sstv/display_emisor|display_receptor)\.py'
encendida() { xrandr 2>/dev/null | grep -q '^HDMI-1 connected.* [0-9]*x[0-9]*+'; }
xset s off; xset s noblank; xset -dpms
if /usr/local/bin/radioatlas-horario.sh 10; then
    if ! encendida; then
        xrandr --output HDMI-1 --mode 1024x600 --rotate right 2>/dev/null \
            || xrandr --output HDMI-1 --auto --rotate right
        pkill -CONT -f "$APP"; sleep 1; pkill -TERM -f "$APP"
        echo "$(date '+%F %T') pantalla encendida (horario)" >> /tmp/radioatlas_vigia.log
    fi
    pkill -CONT -f "$APP"        # siempre: nunca dejar la app pausada en horario
else
    if encendida; then
        xrandr --output HDMI-1 --off
        echo "$(date '+%F %T') pantalla apagada (fuera de horario)" >> /tmp/radioatlas_vigia.log
    fi
    pkill -STOP -f "$APP"        # siempre: también si la Pi arrancó con la pantalla apagada
fi
