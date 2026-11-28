#!/bin/bash
# Prende/apaga la pantalla según horario (DPMS: la imagen queda igual, solo se
# corta la señal; no cambia la resolución). Corre cada 5 min desde cron.
export DISPLAY=:0
xset q >/dev/null 2>&1 || exit 0          # X aún no está
if /usr/local/bin/radioatlas-horario.sh 10; then
    xset -dpms; xset s off; xset s noblank
    xset dpms force on 2>/dev/null; xset -dpms
else
    xset +dpms; xset s off
    xset dpms force off
fi
