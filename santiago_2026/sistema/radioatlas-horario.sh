#!/bin/bash
# Uso: radioatlas-horario.sh [margen_min]  → sale 0 si estamos en horario (± margen)
# Lee /home/qzzk/horario_radioatlas.conf (INICIO/FIN, y excepciones del día
# INICIO_AAAA-MM-DD / FIN_AAAA-MM-DD). Si falta o está mal: "abierto" (0).
CONF=${RADIOATLAS_HORARIO:-/home/qzzk/horario_radioatlas.conf}
M=${1:-0}
HOY=${RADIOATLAS_HOY:-$(date +%F)}
AHORA_HM=${RADIOATLAS_AHORA:-$(date +%H:%M)}
val() { sed -n "s/^$1=\([0-9]*:[0-9]*\).*/\1/p" "$CONF" 2>/dev/null | tail -1; }
# Días cerrados: CERRADO_DIAS=lun,mar (lun mar mie jue vie sab dom) y
# CERRADO_FECHAS=2026-12-25,2027-01-01. Un día cerrado no tiene horario.
DIAS=(x lun mar mie jue vie sab dom)
DIA=${DIAS[$(date -d "$HOY" +%u)]}
CD=$(sed -n 's/^CERRADO_DIAS=//p' "$CONF" 2>/dev/null | tail -1 | tr -d ' ')
CF=$(sed -n 's/^CERRADO_FECHAS=//p' "$CONF" 2>/dev/null | tail -1 | tr -d ' ')
case ",$CD," in *",$DIA,"*) exit 1 ;; esac
case ",$CF," in *",$HOY,"*) exit 1 ;; esac
INI=$(val "INICIO_$HOY"); [ -n "$INI" ] || INI=$(val INICIO)
FIN=$(val "FIN_$HOY");    [ -n "$FIN" ] || FIN=$(val FIN)
[ -n "$INI" ] && [ -n "$FIN" ] || exit 0
min() { echo $(( 10#${1%:*} * 60 + 10#${1#*:} )); }
AHORA=$(min "$AHORA_HM")
[ "$AHORA" -ge $(( $(min "$INI") - M )) ] && [ "$AHORA" -le $(( $(min "$FIN") + M )) ]
