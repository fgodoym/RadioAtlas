#!/bin/bash
# Vigía RadioAtlas: corre cada minuto (cron). Si un proceso está "vivo" pero
# congelado (su log no avanza), lo reinicia. Deja constancia en /tmp/radioatlas_vigia.log
LOG=/tmp/radioatlas_vigia.log
nota() { echo "$(date '+%F %T') $*" >> "$LOG"; logger -t radioatlas-vigia "$*"; }   # también al journal (persiste)
edad() { [ -f "$1" ] && echo $(( $(date +%s) - $(stat -c %Y "$1") )) || echo 99999; }
UP=$(cut -d. -f1 /proc/uptime)
[ "$UP" -lt 300 ] && exit 0                # recién arrancó: dejar que se acomode

if systemctl list-unit-files radioatlas-receptor.service >/dev/null 2>&1 && \
   systemctl is-enabled -q radioatlas-receptor.service 2>/dev/null; then
    # Receptor: escribe telemetría cada 1 s. >3 min sin escribir = congelado.
    E=$(edad /tmp/receptor.log)
    if [ "$E" -gt 180 ]; then
        nota "receptor sin escribir hace ${E}s → reinicio"
        systemctl restart radioatlas-receptor.service
    fi
    # Recepción silenciosa: en horario (desde INICIO+20), si hace >20 min que no
    # llega ningún mensaje, avisar en la pantalla del receptor (vía su log).
    REG=/home/qzzk/registro_recepciones.tsv
    if /usr/local/bin/radioatlas-horario.sh -20 && [ -f "$REG" ]; then
        U=$(edad "$REG")
        if [ "$U" -gt 1200 ] && [ $(( $(date +%M) % 10 )) -eq 0 ]; then
            echo "[$(date +%H:%M:%S)] [AVISO] sin mensajes hace $((U/60)) min: revisar parlante, micrófono y consola" >> /tmp/receptor.log
            nota "sin mensajes hace $((U/60)) min"
        fi
    fi
    systemctl is-active -q radioatlas-display-receptor.service || \
        { nota "display receptor caído → start"; systemctl start radioatlas-display-receptor.service; }
fi

if systemctl is-enabled -q transmisor.service 2>/dev/null; then
    # Emisor: en horario envía cada ~3,2 min. >10 min sin escribir = congelado.
    # Margen −15: solo se vigila de INICIO+15 a FIN−15 (al abrir, el log viene
    # quieto de toda la noche y no hay que confundirlo con un cuelgue).
    if /usr/local/bin/radioatlas-horario.sh -15; then
        E=$(edad /tmp/transmisor.log)
        if [ "$E" -gt 600 ]; then
            nota "transmisor sin escribir hace ${E}s en horario → reinicio"
            systemctl restart transmisor.service
        fi
    fi
    systemctl is-active -q radioatlas-display.service || \
        { nota "display emisor caído → start"; systemctl start radioatlas-display.service; }
fi

# ── Red (solo para acceso remoto: la obra funciona sin red) ──────────────────
# Si no llega al router 5 min seguidos: reinicia el wifi. A los 15 min: recarga
# el driver de la tarjeta (brcmfmac). Nunca reinicia la Pi por esto.
CONT=/run/radioatlas_red_sin_conexion
GW=$(ip -4 route show default 2>/dev/null | awk '{print $3; exit}')
if [ -n "$GW" ] && ping -c1 -W3 "$GW" >/dev/null 2>&1; then
    [ -f "$CONT" ] && nota "red recuperada (tras $(cat "$CONT") min)"
    rm -f "$CONT"
else
    N=$(( $(cat "$CONT" 2>/dev/null || echo 0) + 1 )); echo "$N" > "$CONT"
    if [ "$N" -eq 5 ] || [ "$N" -eq 30 ] || [ "$N" -eq 60 ]; then
        nota "sin red hace ${N} min → reinicio wifi"
        nmcli radio wifi off; sleep 3; nmcli radio wifi on
    elif [ "$N" -eq 15 ] || [ "$N" -eq 45 ]; then
        nota "sin red hace ${N} min → recargo driver wifi"
        modprobe -r brcmfmac 2>/dev/null; sleep 3; modprobe brcmfmac; sleep 5; nmcli radio wifi on
    fi
fi
