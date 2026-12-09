#!/bin/bash
# Vigía de red RadioAtlas (cron, cada minuto). Solo sirve para el acceso remoto:
# la obra (FSK por aire) funciona sin red. Nunca reinicia la Pi.
#
# 2/12/2026 — causa medida en el emisor: con señal débil falló el saludo de clave
# con el router (4-way handshake) y NetworkManager marcó la red como "clave mala"
# (no-secrets): desde ahí NO vuelve a intentar sola. Apagar/prender el wifi o
# recargar el driver no lo desbloquea (se probó 5 veces en 1 h). Lo que sí lo
# desbloquea es pedir la conexión explícitamente (nmcli con up).
#
# Por eso, sin router:
#   - cada 2 min: busca redes y conecta explícitamente a la mejor red guardada
#     que esté a la vista (prioridad, luego señal). Para siempre, sin rendirse.
#   - cada 30 min: además apaga/prende el wifi (suave).
#   - nunca recarga el driver (podía dejar la Pi sin tarjeta wifi).
#   - si alguien dejó el wifi apagado, lo prende.
LOG=/tmp/radioatlas_vigia.log
nota() { echo "$(date '+%F %T') red: $*" >> "$LOG"; logger -t radioatlas-red "$*"; }
exec 9>/run/radioatlas_red.lock
flock -n 9 || exit 0                       # un intento a la vez (con up puede tardar ~45 s)
UP=$(cut -d. -f1 /proc/uptime)
[ "$UP" -lt 180 ] && exit 0                # recién arrancó: NetworkManager se encarga

CONT=/run/radioatlas_red_sin_conexion

if [ "$(nmcli radio wifi 2>/dev/null)" = "disabled" ]; then
    nota "wifi estaba apagado → prendo"
    nmcli radio wifi on; sleep 5
fi

GW=$(ip -4 route show default 2>/dev/null | awk '{print $3; exit}')
if [ -n "$GW" ] && ping -c1 -W3 "$GW" >/dev/null 2>&1; then
    [ -f "$CONT" ] && nota "red recuperada (tras $(cat "$CONT") min) — $(nmcli -t -f NAME con show --active | grep -v -E '^(lo|tailscale0)$' | head -1), señal $(awk 'NR==3{print $4}' /proc/net/wireless) dBm"
    rm -f "$CONT"
    exit 0
fi

N=$(( $(cat "$CONT" 2>/dev/null || echo 0) + 1 )); echo "$N" > "$CONT"
[ "$N" -lt 2 ] && exit 0                   # un ping perdido no es una caída

if [ $(( N % 30 )) -eq 0 ]; then
    nota "sin red hace ${N} min → apago/prendo wifi"
    nmcli radio wifi off; sleep 3; nmcli radio wifi on; sleep 8
fi

if [ $(( N % 2 )) -eq 0 ]; then
    # Redes a la vista: SSID y señal (máxima por SSID)
    nmcli device wifi rescan ifname wlan0 >/dev/null 2>&1; sleep 4
    VISTAS=$(nmcli -t -f SSID,SIGNAL device wifi list ifname wlan0 2>/dev/null)
    # Redes guardadas: prioridad:nombre, de mayor a menor prioridad
    CANDIDATAS=""
    while IFS=: read -r NOMBRE TIPO; do
        [ "$TIPO" = "802-11-wireless" ] || continue
        SSID=$(nmcli -g 802-11-wireless.ssid con show "$NOMBRE" 2>/dev/null)
        PRIO=$(nmcli -g connection.autoconnect-priority con show "$NOMBRE" 2>/dev/null)
        SEN=$(echo "$VISTAS" | awk -F: -v s="$SSID" '$1==s && $2>m {m=$2} END{print m+0}')
        [ "$SEN" -gt 0 ] && CANDIDATAS+="${PRIO:-0} $SEN $NOMBRE"$'\n'
    done < <(nmcli -t -f NAME,TYPE con show)
    if [ -z "$CANDIDATAS" ]; then
        [ $(( N % 10 )) -eq 0 ] && nota "sin red hace ${N} min: ninguna red guardada a la vista"
        exit 0
    fi
    while read -r PRIO SEN NOMBRE; do
        [ -n "$NOMBRE" ] || continue
        if timeout 60 nmcli --wait 45 con up id "$NOMBRE" ifname wlan0 >/dev/null 2>&1; then
            nota "sin red hace ${N} min → conectado a '$NOMBRE' (señal ${SEN}%)"
            break
        else
            nota "sin red hace ${N} min → falló conectar a '$NOMBRE' (señal ${SEN}%)"
        fi
    done < <(echo "$CANDIDATAS" | sort -k1,1nr -k2,2nr)
fi
