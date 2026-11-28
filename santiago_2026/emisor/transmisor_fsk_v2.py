#!/usr/bin/env python3
"""
=====================================================================
TRANSMISOR FSK — POEMA VISUAL RADIOATLAS
=====================================================================
Envía el texto del poema como tonos de audio FSK (Frequency Shift
Keying) en vez de imágenes SSTV. Ventajas sobre SSTV:
- El texto sobrevive mucho mejor el canal acústico ruidoso
- Si llegan algunos errores, el receptor igual puede leer el texto
- El Método Berenguer se aplica en el receptor — lo que viaja por
  el aire es el texto crudo, la imagen emerge en la recepción

Protocolo:
  [PREÁMBULO 1s] [SYNC 2bytes] [LEN 2bytes] [CRC 2bytes] [TEXTO]

Parámetros FSK:
  Mark  (bit 1): 1200 Hz
  Space (bit 0): 2200 Hz
  Baud rate:     50 baudios (20ms/símbolo)
  Separación:    1000 Hz — muy distinguible con ruido de sala

Uso:
  python3 transmisor_fsk.py           # bucle continuo
  python3 transmisor_fsk.py --prueba  # un solo envío
  python3 transmisor_fsk.py --texto "Frase de prueba"
=====================================================================
"""

import argparse
import json
import os
import shutil
import struct
import subprocess
import time
from datetime import datetime, time as dtime

import random
import re
import numpy as np
from scipy.io import wavfile

# =====================================================================
# CONFIGURACIÓN
# =====================================================================
FREQ_MARK  = 1200   # Hz — bit 1
FREQ_SPACE = 2200   # Hz — bit 0
FS         = 44100  # Hz — sample rate (debe coincidir con el receptor)
BAUDRATE   = 50     # símbolos/segundo — 20ms por bit
SAMPLES_POR_SIMBOLO = int(FS / BAUDRATE)  # 882 muestras por bit

SYNC_WORD  = b'\xAB\xCD'   # 2 bytes de sync al inicio de cada mensaje
SILENCIO_ENTRE_ENVIOS_SEG = 180  # pausa entre transmisiones
# 27/11: el receptor captura como máximo 17 s → ~75 bytes de texto. Margen: 72.
MAX_BYTES_TEXTO = 72

FRASES_ARCHIVO = "frases.txt"
# 28/11: montajes hechos solo con trozos textuales de las entrevistas (editable)
MONTAJES_ARCHIVO = "recombinaciones.txt"
ESTADO_ARCHIVO = "estado_fsk.json"
OUTPUT_DIR     = "fsk_output_berenguer"

HORA_INICIO = dtime(0, 0)
HORA_FIN    = dtime(23, 59)
REPRODUCTOR = None   # None = detecta paplay/aplay automáticamente


# =====================================================================
# FRASES
# =====================================================================
def cargar_frases(ruta=FRASES_ARCHIVO):
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            frases = [l.strip() for l in f if l.strip()]
        if frases:
            return frases
    return ["El atávico sueño humano de las totalidades"]


def cargar_estado():
    # 27/11: tolerante a cortes de luz — si el archivo quedó vacío o a medias,
    # usar la copia anterior (.bak) en vez de caerse en cada arranque.
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    for ruta in (ESTADO_ARCHIVO, ESTADO_ARCHIVO + ".bak"):
        try:
            with open(ruta) as f:
                estado = json.load(f)
            if isinstance(estado, dict) and "indice_frase" in estado and "envio" in estado:
                return estado
        except (OSError, ValueError):
            pass
    return {"indice_frase": 0, "envio": 0}


def guardar_estado(estado):
    # 27/11: escritura atómica (tmp + fsync + replace) y copia .bak de la anterior.
    tmp = ESTADO_ARCHIVO + ".tmp"
    with open(tmp, "w") as f:
        json.dump(estado, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(ESTADO_ARCHIVO):
        try:
            os.replace(ESTADO_ARCHIVO, ESTADO_ARCHIVO + ".bak")
        except OSError:
            pass
    os.replace(tmp, ESTADO_ARCHIVO)


# =====================================================================
# MODULACIÓN FSK
# =====================================================================
def _tono(freq, n_muestras, fs=FS, fase=0.0):
    """Genera n_muestras de un tono puro a freq Hz."""
    t = np.arange(n_muestras) / fs
    return np.sin(2 * np.pi * freq * t + fase).astype(np.float32)


def _crc16(data: bytes) -> int:
    """CRC-16/CCITT para verificar integridad."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc <<= 1
            crc &= 0xFFFF
    return crc


def texto_a_audio(texto: str) -> np.ndarray:
    """
    Convierte un texto en audio FSK listo para reproducir.

    Estructura del paquete:
    - Preámbulo: 1s de tonos alternantes mark/space (permite al receptor
      calibrar el nivel y sincronizar la fase antes del mensaje real)
    - Sync: 2 bytes 0xAB 0xCD (marcador de inicio)
    - Longitud: 2 bytes (uint16 big-endian, longitud del texto en bytes)
    - CRC: 2 bytes del CRC-16 del payload
    - Payload: texto en UTF-8
    - Cola: 0.5s de silencio
    """
    payload = texto.encode("utf-8")
    crc = _crc16(payload)
    header = SYNC_WORD + struct.pack(">HH", len(payload), crc)
    paquete = header + payload

    muestras = []

    # Preámbulo: 2s de alternancia mark/space — margen extra para el detector
    # de ventana deslizante del receptor en canal acústico con bloques perdidos
    n_preamb = int(FS * 2.0)
    spb = SAMPLES_POR_SIMBOLO
    for i in range(n_preamb // spb):
        freq = FREQ_MARK if i % 2 == 0 else FREQ_SPACE
        muestras.append(_tono(freq, spb))

    # Datos bit a bit (MSB primero en cada byte)
    for byte in paquete:
        for bit_pos in range(7, -1, -1):
            bit = (byte >> bit_pos) & 1
            freq = FREQ_MARK if bit else FREQ_SPACE
            muestras.append(_tono(freq, spb))

    # Cola: silencio
    muestras.append(np.zeros(int(FS * 0.5), dtype=np.float32))

    audio = np.concatenate(muestras)
    # Normalizar a 80% de escala para no saturar
    audio = audio * 0.8
    return audio


# =====================================================================
# GENERACIÓN DE FRASES NUEVAS — DERIVA + CORTE
# =====================================================================
#
# Dos métodos de generación conviven con las frases literales del corpus:
#
#   DERIVA  — cadena de Markov orden 1: una palabra arrastra a la siguiente
#             según cómo se asocian en el poema original. El resultado
#             suena al corpus pero nunca existió en él.
#             Ejemplo: "mutados por una trama de instrucciones por segundo"
#
#   CORTE   — cut-up (Burroughs): primera mitad de una frase + segunda
#             mitad de otra distinta. Más radical, más rupturas.
#             Ejemplo: "un adentro sin afuera — que extraen los biomas"
#
# Probabilidades configurables — deben sumar 1.0:
PROB_LITERAL = 0.40   # frases del corpus tal cual
PROB_DERIVA  = 0.40   # generadas por Markov
PROB_CORTE   = 0.20   # generadas por cut-up


def construir_transiciones(frases):
    """
    Construye tabla de bigrams del corpus: para cada palabra,
    lista de palabras que la siguen en el texto original.
    Se llama una sola vez al arrancar.
    """
    palabras = []
    for frase in frases:
        palabras.extend(frase.split())
    tabla = {}
    for i in range(len(palabras) - 1):
        clave = palabras[i].lower()
        if clave not in tabla:
            tabla[clave] = []
        tabla[clave].append(palabras[i + 1])
    return tabla


# 27/11: DERIVA y CORTE rehechos para que siempre armen sentido sin dejar de ser
# azarosos (antes: Markov palabra a palabra y corte a la mitad exacta → muy incoherentes).

# Palabras que no sirven de puente (demasiado comunes: unirían cualquier cosa)
VACIAS = set("""a al algo allá aquí así cada como con cuando de del desde donde el
ella ellos en entre era es esa ese eso esta este esto estos estoy fue ha hay
la las le les lo los me mi mis muy más nada ni no nos o para pero por qué que
se si sí sin son su sus te tiene tu tú un una uno unos y ya yo""".split())

# Conectores antes de los cuales se puede cortar una frase (inicio de cláusula)
# ("que", "como", "para", "con" quedan fuera: casi siempre están en mitad de una idea:
#  "tengo que", "hay que", "como que", "para mi casa")
CONECTORES = set("y pero porque cuando si hasta donde mientras aunque".split())

def _limpia(p):
    return re.sub(r"[^\wáéíóúñü]", "", p.lower())

def _raiz(p):
    """Raíz simple para que el puente una variantes: trabajo/trabajar/trabajan,
    calle/calles, aplicación/aplicaciones. Palabras vacías o de <4 letras: None."""
    w = _limpia(p)
    if len(w) < 4 or w in VACIAS:
        return None
    w = w.translate(str.maketrans("áéíóú", "aeiou"))
    return w[:5] if len(w) > 5 else w

def _puntos_de_corte(pal):
    """Índices i (1..n-1) donde puede empezar una cláusula: después de una coma
    o antes de un conector."""
    cortes = set()
    for i in range(1, len(pal)):
        if pal[i - 1].endswith((",", ";", ":")) or _limpia(pal[i]) in CONECTORES:
            cortes.add(i)
    return sorted(cortes)

def _cierre(texto):
    return texto.rstrip(" ,;:")

def generar_deriva(frases, max_bytes=MAX_BYTES_TEXTO, intentos=60):
    """DERIVA por palabra puente: frase A hasta una palabra con carga (≥4 letras,
    no vacía) que también aparece en otra frase B; sigue con lo que viene
    después de esa palabra en B. A veces da un segundo salto. Cada tramo es
    texto original, así que la sintaxis se sostiene; el recorrido es azaroso."""
    indice = {}
    for fi, f in enumerate(frases):
        for pi, p in enumerate(f.split()):
            r = _raiz(p)
            if r:
                indice.setdefault(r, []).append((fi, pi))
    originales = {f.lower() for f in frases}
    for _ in range(intentos):
        fa = random.randrange(len(frases))
        pa = frases[fa].split()
        puentes = [(i, _raiz(p)) for i, p in enumerate(pa)
                   if _raiz(p) and len({f for f, _ in indice[_raiz(p)]}) > 1]
        if not puentes:
            continue
        i, w = random.choice(puentes)
        otros = [(fb, pb) for fb, pb in indice[w] if fb != fa]
        if not otros:
            continue
        fb, pb = random.choice(otros)
        resultado = pa[: i + 1] + frases[fb].split()[pb + 1 :]
        # segundo salto ocasional
        if random.random() < 0.4 and len(resultado) > i + 2:
            cola = resultado[i + 1 :]
            p2 = [(j, _raiz(p)) for j, p in enumerate(cola)
                  if _raiz(p) and len({f for f, _ in indice[_raiz(p)]}) > 1]
            if p2:
                j, w2 = random.choice(p2)
                o2 = [(fc, pc) for fc, pc in indice[w2] if fc not in (fa, fb)]
                if o2:
                    fc, pc = random.choice(o2)
                    resultado = resultado[: i + 1 + j + 1] + frases[fc].split()[pc + 1 :]
        texto = _cierre(" ".join(resultado))
        if i < 1:                                   # cabeza con ≥2 palabras
            continue
        if (texto.lower() not in originales and len(resultado) >= 4
                and len(texto.encode()) <= max_bytes and len(resultado) > i + 1):
            return texto
    return None

def generar_corte(frases, max_bytes=MAX_BYTES_TEXTO, intentos=60):
    """CORTE por cláusulas: el comienzo de una frase (hasta una coma o un
    conector) + una cláusula completa de otra frase (desde una coma o un
    conector hasta el final)."""
    originales = {f.lower() for f in frases}
    for _ in range(intentos):
        f1, f2 = random.sample(frases, 2)
        p1, p2 = f1.split(), f2.split()
        c1, c2 = _puntos_de_corte(p1), _puntos_de_corte(p2)
        if not c1 or not c2:
            continue
        c1 = [i for i in c1 if i >= 3]                  # cabeza con ≥3 palabras
        c2 = [j for j in c2 if len(p2) - j >= 3]        # cola con ≥3 palabras
        if not c1 or not c2:
            continue
        i, j = random.choice(c1), random.choice(c2)
        cabeza = _cierre(" ".join(p1[:i]))
        cola = " ".join(p2[j:])
        if p2[j - 1].endswith(","):
            texto = f"{cabeza}, {cola}"
        else:
            texto = f"{cabeza} {cola}"
        if texto.lower() not in originales and len(texto.encode()) <= max_bytes and len(texto.split()) >= 4:
            return texto
    return None


from collections import deque
_RECIENTES = deque(maxlen=300)  # 28/11: líneas enviadas hace poco (~2 días); antes 40
MEMORIA_POETICA = "memoria_poetica.json"   # moldes/cosas/líneas recientes, sobrevive al reinicio


PROB_MONTAJE = 0.55   # 28/11: con recombinaciones.txt, montaje en vez de deriva/corte

def cargar_montajes(ruta=None):
    ruta = ruta or os.path.join(os.path.dirname(os.path.abspath(__file__)), MONTAJES_ARCHIVO)
    try:
        with open(ruta, encoding="utf-8") as f:
            return [l.strip() for l in f
                    if l.strip() and not l.lstrip().startswith("#")
                    and len(l.strip().encode()) <= MAX_BYTES_TEXTO]
    except OSError:
        return []

_MONTAJES = None
PROB_LITERAL_POETICA = 0.25   # el resto: líneas nuevas (MOLDE ~70 % / UNION ~30 %)
try:
    import poetica as _POETICA
except ImportError:
    _POETICA = None

def elegir_frase(frases, transiciones, indice):
    """
    Elige la frase a transmitir segun las probabilidades configuradas.
    Devuelve (frase, tipo): 'LITERAL', 'MONTAJE' (si existe recombinaciones.txt)
    o, sin ese archivo, 'DERIVA' / 'CORTE' automáticos.
    """
    global _MONTAJES
    if _MONTAJES is None:
        _MONTAJES = cargar_montajes()
        if _POETICA:
            d = _POETICA.cargar_memoria(MEMORIA_POETICA)
            _RECIENTES.extend(d.get("lineas", [])[-300:])
    literal = frases[indice % len(frases)]
    r = random.random()
    # 28/11 (2): gramática con huecos de las entrevistas (poetica.py)
    if _POETICA:
        if r < PROB_LITERAL_POETICA:
            return literal, "LITERAL"
        for _ in range(12):
            t, tipo, _ = _POETICA.generar(random, max_bytes=MAX_BYTES_TEXTO)
            if t.lower() not in _RECIENTES:
                _RECIENTES.append(t.lower())
                _POETICA.guardar_memoria(MEMORIA_POETICA, {"lineas": list(_RECIENTES)})
                return t, tipo
        return literal, "LITERAL"
    if _MONTAJES:
        if r < 1 - PROB_MONTAJE:
            return literal, "LITERAL"
        libres = [m for m in _MONTAJES if m.lower() not in _RECIENTES] or _MONTAJES
        m = random.choice(libres)
        _RECIENTES.append(m.lower())
        return m, "MONTAJE"
    if r < PROB_LITERAL:
        return literal, "LITERAL"
    generador, tipo = ((generar_deriva, "DERIVA") if r < PROB_LITERAL + PROB_DERIVA
                       else (generar_corte, "CORTE"))
    # 28/11: no repetir una recombinación de los últimos ~40 envíos (~2 h)
    for _ in range(12):
        f = generador(frases)
        if f and f.lower() not in _RECIENTES:
            _RECIENTES.append(f.lower())
            return f, tipo
    return literal, "LITERAL"


# =====================================================================
# REPRODUCCIÓN
# =====================================================================
def reproducir(audio: np.ndarray, ruta_wav: str):
    """Guarda el audio como WAV y lo reproduce."""
    audio_int = (audio * 32767).astype(np.int16)
    wavfile.write(ruta_wav, FS, audio_int)

    reproductor = REPRODUCTOR or shutil.which("paplay") or shutil.which("aplay")
    if not reproductor:
        raise RuntimeError("No se encontró paplay ni aplay.")
    print(f"[Audio] Reproduciendo con {reproductor} ({len(audio)/FS:.1f}s)")
    # 27/11: tope de tiempo — si la salida de audio se cuelga, el error hace que
    # systemd reinicie el transmisor en vez de quedar esperando para siempre.
    subprocess.run([reproductor, ruta_wav], check=True, timeout=len(audio) / FS + 30)



def recortar_a_bytes(texto: str, maximo: int = MAX_BYTES_TEXTO) -> str:
    """Recorta en el último espacio antes de 'maximo' bytes UTF-8 (las derivas
    pueden armar frases más largas que las del texto base)."""
    if len(texto.encode("utf-8")) <= maximo:
        return texto
    corto = texto.encode("utf-8")[:maximo].decode("utf-8", errors="ignore")
    if " " in corto:
        corto = corto[: corto.rfind(" ")]
    return corto.rstrip(" ,;:")


def enviar_frase(texto: str, numero: int, tipo: str = "LITERAL"):
    """Codifica y envía una frase como audio FSK."""
    texto = recortar_a_bytes(texto)
    print(f"\n[ENVÍO #{numero}] [{tipo}] '{texto[:60]}{'...' if len(texto)>60 else ''}'")
    audio = texto_a_audio(texto)
    duracion = len(audio) / FS
    print(f"[FSK] {len(texto.encode())} bytes → {duracion:.1f}s de audio "
          f"({BAUDRATE} baud, mark={FREQ_MARK}Hz, space={FREQ_SPACE}Hz)")
    ruta_wav = os.path.join(OUTPUT_DIR, "fsk_sonoro.wav")
    reproducir(audio, ruta_wav)
    print("[FSK] Transmisión completada.")


# =====================================================================
# VENTANA HORARIA
# =====================================================================
HORARIO_ARCHIVO = "/home/qzzk/horario_radioatlas.conf"

def _horario():
    """27/11: INICIO/FIN desde HORARIO_ARCHIVO (se relee siempre: se puede
    cambiar sin reiniciar). Si falta o está mal, usa HORA_INICIO/HORA_FIN."""
    try:
        conf = {}
        with open(HORARIO_ARCHIVO) as f:
            for l in f:
                if "=" in l and not l.lstrip().startswith("#"):
                    k, v = l.split("=", 1)
                    conf[k.strip().upper()] = v.strip()
        hoy = datetime.now().strftime("%Y-%m-%d")   # excepciones: FIN_AAAA-MM-DD
        dia = ("lun", "mar", "mie", "jue", "vie", "sab", "dom")[datetime.now().weekday()]
        if dia in conf.get("CERRADO_DIAS", "").replace(" ", "").split(",") or \
           hoy in conf.get("CERRADO_FECHAS", "").replace(" ", "").split(","):
            return None                               # día cerrado
        return (datetime.strptime(conf.get(f"INICIO_{hoy}", conf["INICIO"]), "%H:%M").time(),
                datetime.strptime(conf.get(f"FIN_{hoy}", conf["FIN"]), "%H:%M").time())
    except Exception:
        return HORA_INICIO, HORA_FIN


def dentro_de_ventana():
    h = _horario()
    if h is None:                                     # día cerrado
        return False
    ini, fin = h
    ahora = datetime.now().time()
    return ini <= ahora <= fin


def esperar_ventana():
    if dentro_de_ventana():
        return
    h = _horario()
    ini, fin = h if h else (HORA_INICIO, HORA_INICIO)
    print(f"[{datetime.now().strftime('%H:%M')}] Fuera de ventana{' (día cerrado)' if h is None else ''} "
          f"({ini.strftime('%H:%M')}–{fin.strftime('%H:%M')}). Esperando...", flush=True)
    while not dentro_de_ventana():
        time.sleep(30)


# =====================================================================
# MAIN
# =====================================================================
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prueba", action="store_true",
                        help="Envía una sola frase sin tocar el estado guardado.")
    parser.add_argument("--texto", type=str, default=None,
                        help="Envía este texto específico en vez de las frases.")
    parser.add_argument("--reset", action="store_true",
                        help="Reinicia el estado desde el principio.")
    args = parser.parse_args()

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    frases = cargar_frases()
    transiciones = construir_transiciones(frases)
    print(f"=== TRANSMISOR FSK — POEMA VISUAL RADIOATLAS ===")
    print(f"frases: {len(frases)} | {BAUDRATE} baud | "
          f"mark={FREQ_MARK}Hz  space={FREQ_SPACE}Hz  sep=1000Hz")
    print(f"generacion: {int(PROB_LITERAL*100)}% literal | "
          f"{int(PROB_DERIVA*100)}% deriva | {int(PROB_CORTE*100)}% corte")

    if args.reset:
        if os.path.exists(ESTADO_ARCHIVO):
            os.remove(ESTADO_ARCHIVO)
        print("Estado reiniciado.")

    if args.texto:
        enviar_frase(args.texto, 0, tipo="MANUAL")
        raise SystemExit(0)

    if args.prueba:
        estado = cargar_estado()
        frase, tipo = elegir_frase(frases, transiciones, estado["indice_frase"])
        enviar_frase(frase, estado["envio"], tipo=tipo)
        print("✅ Prueba completada. Estado no modificado.")
        raise SystemExit(0)

    estado = cargar_estado()
    print(f"Retomando en frase {estado['indice_frase']}, envío #{estado['envio']}\n")

    try:
        while True:
            esperar_ventana()
            frase, tipo = elegir_frase(frases, transiciones, estado["indice_frase"])
            enviar_frase(frase, estado["envio"], tipo=tipo)
            estado["indice_frase"] += 1
            estado["envio"] += 1
            guardar_estado(estado)
            print(f"Esperando {SILENCIO_ENTRE_ENVIOS_SEG}s...")
            time.sleep(SILENCIO_ENTRE_ENVIOS_SEG)
    except KeyboardInterrupt:
        print("\nDetenido. Estado guardado.")
