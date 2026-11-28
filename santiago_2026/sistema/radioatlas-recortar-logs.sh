#!/bin/bash
# Los logs viven en /tmp (RAM). Si alguno pasa de 1 MB, conserva las últimas 500
# líneas (mismo archivo/inodo: los procesos siguen escribiendo con O_APPEND).
for f in /tmp/receptor.log /tmp/arecord_receptor.log /tmp/radioatlas_receptor.log \
         /tmp/transmisor.log /tmp/radioatlas.log /tmp/radioatlas_vigia.log; do
    [ -f "$f" ] || continue
    [ "$(stat -c %s "$f")" -gt 1000000 ] || continue
    if [ "$f" = /tmp/receptor.log ]; then
        tail -n 500 "$f" | grep -av 'BERENGUER_' > "$f.tmp"
    else
        tail -n 500 "$f" > "$f.tmp"
    fi
    cat "$f.tmp" > "$f" && rm -f "$f.tmp"
done
