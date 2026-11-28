#!/bin/bash
# Simulación de 100 envíos sin las Pi (en radio100al o cualquier Linux con el entorno).
# Uso: ./simular_local.sh [archivo_de_frases]   → resultado en ~/radioatlas_fsk/sim_local/
set -e
R=$(cd "$(dirname "$0")/.." && pwd)
FR=${1:-$HOME/radioatlas_fsk/textos/frases_supervivencia_cartografia.txt}
D=$HOME/radioatlas_fsk/sim_local
rm -rf "$D"; mkdir -p "$D"
cp "$R"/emisor/transmisor_fsk_v2.py "$R"/receptor/receptor_fsk_v2.py "$R"/receptor/metodo_berenguer_v2.py "$R"/receptor/estrofa.py "$R"/receptor/poetica.py "$R"/analisis/simular_100.py "$D"/
MO=$HOME/radioatlas_fsk/textos/recombinaciones_supervivencia.txt
[ -f "$MO" ] && cp "$MO" "$D"/recombinaciones.txt
cp -r "$R"/receptor/fonts "$D"/
cp "$FR" "$D"/frases_supervivencia_cartografia.txt
cd "$D" && nice "$HOME/radioatlas_fsk/entorno_sim/bin/python" simular_100.py
ls -la "$D"/simulacion_100.pdf
