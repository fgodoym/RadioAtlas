#!/bin/bash
# Reloj DS3231. "leer": al arrancar, pasa la hora del RTC al sistema (solo si es
# creíble, año ≥ 2026). "guardar": si la hora del sistema viene de internet,
# la escribe en el RTC. Sin RTC conectado no hace nada.
[ -e /dev/rtc0 ] || exit 0
case "$1" in
  leer)
    A=$(hwclock -r --utc 2>/dev/null | cut -c1-4)
    if [ -n "$A" ] && [ "$A" -ge 2026 ] 2>/dev/null; then
        hwclock -s --utc && echo "$(date '+%F %T') hora tomada del RTC" >> /tmp/radioatlas_vigia.log
    else
        echo "$(date '+%F %T') RTC con hora no creíble ($A): no se usa" >> /tmp/radioatlas_vigia.log
    fi ;;
  guardar)
    [ "$(timedatectl show -p NTPSynchronized --value)" = yes ] && hwclock -w --utc ;;
esac
