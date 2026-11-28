# Simulación de 100 envíos: emisor elige frase → receptor arma la tira (sin imprimir)
import sys, os, random, collections
sys.argv = ["x"]
os.chdir(os.path.dirname(os.path.abspath(__file__)))
try:
    import sounddevice  # noqa: F401  (en la Pi existe; fuera de ella no hace falta audio)
except Exception:
    import types; sys.modules["sounddevice"] = types.ModuleType("sounddevice")
import shutil; shutil.copy("frases_supervivencia_cartografia.txt", "frases.txt")
import transmisor_fsk_v2 as tx
import receptor_fsk_v2 as rx
from PIL import Image, ImageDraw, ImageFont
random.seed(20261128)
rx.IMPRIMIR_AUTOMATICAMENTE = False
# estrofas reproducibles (mismo eco en cada corrida → se pueden comparar estilos)
_ge, _cont = rx.generar_estrofa, [0]
import datetime as _dt
_h0 = _dt.datetime.strptime("2026-12-02 " + os.environ.get("SIM_INICIO", "10:00"), "%Y-%m-%d %H:%M")
def _ge_fijo(*a, **k):
    _cont[0] += 1
    a[2]["_hora"] = _h0 + _dt.timedelta(seconds=189 * (_cont[0] - 1))   # una tira cada ~189 s
    k.setdefault("rng", random.Random(1000 + _cont[0]))
    return _ge(*a, **k)
rx.generar_estrofa = _ge_fijo
rx.OUTPUT_DIR = "png"; rx.ARCHIVO_ROLLO = "archivo"
fr = tx.cargar_frases("frases.txt"); tr = tx.construir_transiciones(fr)
e = {"indice_frase": 0, "offset": 0, "segmento": 0}
# Primero las 100 frases del emisor (en la sala es otra Pi: el azar del receptor,
# que fija semillas por transformación, no debe tocar el del emisor)
envios = []
for i in range(100):
    frase, tipo = tx.elegir_frase(fr, tr, i)
    envios.append((tipo, tx.recortar_a_bytes(frase)))
filas = []
for i, (tipo, frase) in enumerate(envios):
    n = e["segmento"]
    e = rx.procesar_texto(frase, fr, e, True)
    filas.append((i + 1, tipo, frase, f"png/berenguer_{n:04d}.png"))
with open("frases_simuladas.tsv", "w", encoding="utf-8") as f:
    for n, t, fr_, p in filas:
        f.write(f"{n}\t{t}\t{fr_}\n")
print(collections.Counter(t for _, t, _, _ in filas))
# PDF: tiras apiladas con su número, tipo y frase
fuente = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
PAG_H, ANCHO, M = 2600, 576, 30
paginas, pag, y = [], Image.new("RGB", (ANCHO + 2 * M, PAG_H), "white"), M
alturas = []
for n, t, fr_, p in filas:
    tira = Image.open(p).convert("RGB"); alturas.append(tira.height)
    alto = tira.height + 40
    if y + alto > PAG_H - M:
        paginas.append(pag); pag = Image.new("RGB", (ANCHO + 2 * M, PAG_H), "white"); y = M
    d = ImageDraw.Draw(pag)
    d.text((M, y), f"{n:3d} · {t} · {fr_}"[:80], fill=(120, 120, 120), font=fuente)
    pag.paste(tira, (M, y + 22)); y += alto + 10
paginas.append(pag)
paginas[0].save("simulacion_100.pdf", save_all=True, append_images=paginas[1:], resolution=150)
mm = [a / 8 for a in alturas]
print(f"tiras: {len(mm)} · largo promedio {sum(mm)/len(mm):.0f} mm · mín {min(mm):.0f} · máx {max(mm):.0f} · total {sum(mm)/1000:.1f} m")
import os as _os
with open("simulacion_100.pdf", "rb") as _f: _os.fsync(_f.fileno())
_os.sync()
print(f"páginas PDF: {len(paginas)}")
