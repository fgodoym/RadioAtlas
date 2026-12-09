#!/bin/bash
# Instala el mantenimiento RadioAtlas en esta Pi (emisor o receptor). Correr con sudo
# desde la carpeta donde están estos archivos. Idempotente: se puede correr de nuevo.
set -e
cd "$(dirname "$0")"
F=$(date +%Y%m%d_%H%M%S)
echo "== scripts"
for s in radioatlas-horario.sh radioatlas-pantalla.sh radioatlas-vigia.sh radioatlas-recortar-logs.sh radioatlas-rtc.sh radioatlas-red.sh; do
    install -m 755 "$s" /usr/local/bin/
done
[ -f /home/qzzk/horario_radioatlas.conf ] || install -m 664 -o qzzk -g qzzk horario_radioatlas.conf /home/qzzk/
echo "== cron"
install -m 644 radioatlas.cron /etc/cron.d/radioatlas
rm -f /etc/cron.d/radioatlas-recortar-log          # lo reemplaza radioatlas-recortar-logs.sh
echo "== journal en RAM"
install -d /etc/systemd/journald.conf.d
install -m 644 journald-volatil.conf /etc/systemd/journald.conf.d/radioatlas-volatil.conf
systemctl restart systemd-journald
echo "== RTC DS3231"
install -m 644 radioatlas-rtc.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable radioatlas-rtc.service
C=/boot/firmware/config.txt
if ! grep -q '^dtoverlay=i2c-rtc,ds3231' "$C"; then
    cp -p "$C" "$C.pre_rtc_$F"
    printf '\n[all]\n# RadioAtlas 27/11: reloj DS3231 (VCC pin1, SDA pin3, SCL pin5, GND pin6)\ndtparam=i2c_arm=on\ndtoverlay=i2c-rtc,ds3231\n' >> "$C"
fi
if systemctl list-unit-files radioatlas-receptor.service >/dev/null 2>&1; then
    echo "== receptor: liberar la ZEDi8 antes de arrancar"
    install -d /etc/systemd/system/radioatlas-receptor.service.d
    printf '[Service]\n# 27/11: si quedó un arecord viejo con la ZEDi8 tomada, terminarlo\nExecStartPre=-/usr/bin/pkill -x arecord\n' \
        > /etc/systemd/system/radioatlas-receptor.service.d/liberar-zedi8.conf
    systemctl disable --now receptor.service 2>/dev/null || true   # duplicado viejo (Manizales)
fi
if systemctl list-unit-files transmisor.service >/dev/null 2>&1; then
    echo "== emisor: salida de audio por nombre"
    # El transmisor corre como qzzk → usa /home/qzzk/.asoundrc ("card 0" fijo).
    A=/home/qzzk/.asoundrc
    if [ -f "$A" ] && ! grep -q 'card Headphones' "$A"; then
        cp -p "$A" "$A.pre_nombre_$F"
        sed -i 's/card 0$/card Headphones/' "$A"
    fi
fi
# 28/11: escritura a la SD con los valores normales del sistema (~30 s); se quitó el ajuste a 5 s
rm -f /etc/sysctl.d/90-radioatlas-escritura.conf
echo "== servicios: reiniciar siempre, nunca rendirse"
for u in transmisor radioatlas-display radioatlas-receptor radioatlas-display-receptor; do
    if systemctl list-unit-files "$u.service" --no-legend | grep -q .; then
        install -d "/etc/systemd/system/$u.service.d"
        install -m 644 dropin-reinicio.conf "/etc/systemd/system/$u.service.d/reinicio.conf"
    fi
done
if systemctl list-unit-files radioatlas-receptor.service --no-legend | grep -q .; then
    install -m 644 dropin-esperar-zedi8.conf /etc/systemd/system/radioatlas-receptor.service.d/esperar-zedi8.conf
fi
echo "== sin tareas de fondo innecesarias (apt, man-db) ni autoactualización de Tailscale"
systemctl disable --now apt-daily.timer apt-daily-upgrade.timer man-db.timer 2>/dev/null || true
tailscale set --auto-update=false 2>/dev/null || true
echo "== wifi: sin ahorro de energía y reintentos infinitos (2/12)"
install -m 644 networkmanager-wifi.conf /etc/NetworkManager/conf.d/radioatlas-wifi.conf
nmcli -t -f NAME,TYPE con show | while IFS=: read -r n t; do
    [ "$t" = "802-11-wireless" ] && nmcli con modify "$n" connection.autoconnect-retries 0 802-11-wireless.powersave 2
done
iw dev wlan0 set power_save off 2>/dev/null || true
systemctl daemon-reload
echo "LISTO $(hostname)"
