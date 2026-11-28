#!/bin/bash
# Uso: radioatlas-horario.sh [margen_min]  → sale 0 si estamos en horario (± margen)
# Lee /home/qzzk/horario_radioatlas.conf. Si falta o está mal: "abierto" (0).
CONF=/home/qzzk/horario_radioatlas.conf
M=${1:-0}
INI=$(sed -n 's/^INICIO=\([0-9]*:[0-9]*\).*/\1/p' "$CONF" 2>/dev/null)
FIN=$(sed -n 's/^FIN=\([0-9]*:[0-9]*\).*/\1/p' "$CONF" 2>/dev/null)
[ -n "$INI" ] && [ -n "$FIN" ] || exit 0
min() { echo $(( 10#${1%:*} * 60 + 10#${1#*:} )); }
AHORA=$(min "$(date +%H:%M)")
[ "$AHORA" -ge $(( $(min "$INI") - M )) ] && [ "$AHORA" -le $(( $(min "$FIN") + M )) ]
