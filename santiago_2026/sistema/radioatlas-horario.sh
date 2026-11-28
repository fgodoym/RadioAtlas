#!/bin/bash
# Uso: radioatlas-horario.sh [margen_min]  → sale 0 si estamos en horario (± margen)
# Lee /home/qzzk/horario_radioatlas.conf (INICIO/FIN, y excepciones del día
# INICIO_AAAA-MM-DD / FIN_AAAA-MM-DD). Si falta o está mal: "abierto" (0).
CONF=${RADIOATLAS_HORARIO:-/home/qzzk/horario_radioatlas.conf}
M=${1:-0}
HOY=${RADIOATLAS_HOY:-$(date +%F)}
AHORA_HM=${RADIOATLAS_AHORA:-$(date +%H:%M)}
val() { sed -n "s/^$1=\([0-9]*:[0-9]*\).*/\1/p" "$CONF" 2>/dev/null | tail -1; }
INI=$(val "INICIO_$HOY"); [ -n "$INI" ] || INI=$(val INICIO)
FIN=$(val "FIN_$HOY");    [ -n "$FIN" ] || FIN=$(val FIN)
[ -n "$INI" ] && [ -n "$FIN" ] || exit 0
min() { echo $(( 10#${1%:*} * 60 + 10#${1#*:} )); }
AHORA=$(min "$AHORA_HM")
[ "$AHORA" -ge $(( $(min "$INI") - M )) ] && [ "$AHORA" -le $(( $(min "$FIN") + M )) ]
