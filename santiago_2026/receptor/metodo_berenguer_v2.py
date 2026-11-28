#!/usr/bin/env python3
"""
metodo_berenguer.py — poema visual generativo, con memoria/continuidad.

Reescritura del método original con tres cambios de fondo:

1. ESPACIADO DINÁMICO: cada transformación calcula y devuelve cuánto alto
   ocupó de verdad, y la frase siguiente arranca justo después — nunca se
   superponen (a diferencia del original, que repartía el alto en partes
   iguales sin importar qué tan alta saliera cada transformación).
2. TRANSFORMACIONES DIAGONALES nuevas (cascada diagonal + rayas cruzadas).
3. Las frases viven en frases.txt, no en el código.

Dos formas de generar imagen:
  - generar_rollo_por_bloques(): metros de 576x8000px para imprimir
    directo en rollo continuo.
  - generar_segmento_secuencial(): genera UN segmento de 576x400 en
    resolución nativa de la impresora (203dpi, ~50mm de papel), continuando
    exactamente donde quedó el anterior. Lo llama receptor_fsk.py tras
    cada frase decodificada por FSK.

Uso standalone (rollo continuo):
    python3 metodo_berenguer.py --metros 30
    python3 metodo_berenguer.py --metros 5 --frases-archivo mis_frases.txt

Uso como módulo (desde receptor_fsk.py):
    from metodo_berenguer import generar_segmento_secuencial, cargar_frases
    frases = cargar_frases("frases.txt")
    imagen, nuevo_indice, nuevo_offset = generar_segmento_secuencial(
        frases, indice_frase=estado["indice_frase"], offset=estado["offset"]
    )
"""

import argparse
import json
import os
import random
from PIL import Image, ImageDraw, ImageFont
import unicodedata

def _normalizar_char(c):
    """
    Convierte caracteres acentuados a su equivalente sin acento para
    garantizar que se rendericen correctamente incluso con la fuente
    bitmap de fallback de PIL (que no soporta Unicode completo).
    Solo se usa para caracteres individuales en el mesostico y pliegue
    — el texto de las frases completas sí mantiene los acentos.
    """
    return unicodedata.normalize("NFD", c).encode("ascii", "ignore").decode("ascii") or c

# ============================================================
# CONFIGURACIÓN
# ============================================================
# Resolución nativa de la impresora térmica (80mm a 203dpi, margen incluido).
# Generar directamente a este ancho elimina el upscale 320→576 que causaba
# compounding con ESCALA_FUENTE y truncaba frases largas.
ANCHO = 576
# Alto de cada segmento del rollo. 400 dots ≈ 50mm de papel por frase recibida.
ALTO_SEGMENTO = 400
MARGEN = 35          # margen lateral — mantiene texto dentro del área imprimible
COLOR_FONDO = (255, 255, 255)
COLOR_TEXTO = (10, 10, 10)
COLOR_NEGRITA = (0, 0, 0)

# Con ANCHO nativo (576) ya no se necesita amplificar fuentes para compensar
# un canvas pequeño. ESCALA_FUENTE=3.0 da texto claramente legible en papel
# de 80mm a 203dpi. IMPORTANTE: con escala ≠ 1.0 los dobles _e(_e(x)) que
# aparecen en algunas transformaciones componen la escala dos veces; todos
# deben ser un solo _e(). Ver transformaciones 3, 4, 5, 8, 10.
ESCALA_FUENTE = 2.0

ESPACIO_ENTRE_FRASES = 45  # espacio entre transformaciones consecutivas en el rollo

def _e(tamano):
    """Aplica el factor de escala global al tamaño de fuente."""
    return max(12, int(tamano * ESCALA_FUENTE))

PIXELS_POR_METRO = 8000     # para el modo rollo standalone

FRASES_POR_DEFECTO = [
    "El atávico sueño humano de las totalidades",
    "formateando la superficie del mundo",
    "Redes de distribución en movimiento continuo",
]


# ============================================================
# CARGA DE FUENTE Y FRASES
# ============================================================
# ============================================================
# 28/11 — ESTILOS TIPOGRÁFICOS por rol dentro de la estrofa.
# llamada = lo que llega · eco = la respuesta · hilo = la cosa que viaja
# letras = columnas verticales y escalera. Sin negrita falsa (antes se
# dibujaba 3 veces corrida 1 px): el énfasis va por tamaño o por tipografía.
# Archivos en ./fonts (licencia OFL, ver LICENCIA_*.txt).
# ============================================================
ESTILOS = {
    "voz": {"llamada": "IBMPlexSans-Regular.ttf", "eco": "IBMPlexSans-Light.ttf",
            "hilo": "IBMPlexSans-Italic.ttf", "letras": "IBMPlexMono-Regular.ttf"},
    "ticket": {"llamada": "IBMPlexMono-Regular.ttf", "eco": "EBGaramond12-Regular.otf",
               "hilo": "EBGaramond12-Italic.otf", "letras": "IBMPlexMono-Regular.ttf"},
    "entrevista": {"llamada": "IBMPlexSerif-Regular.ttf", "eco": "IBMPlexSans-Light.ttf",
                   "hilo": "IBMPlexMono-Italic.ttf", "letras": "IBMPlexSerif-Regular.ttf"},
    "transcripcion": {"llamada": "CourierPrime-Regular.otf", "eco": "CourierPrime-Regular.otf",
                      "hilo": "CourierPrime-Italic.otf", "letras": "CourierPrime-Regular.otf"},
}
ESTILO = os.environ.get("RADIOATLAS_ESTILO", "ticket")
ROL = None          # lo fija generar_estrofa; None = comportamiento antiguo (DejaVu)

def _archivo_rol(rol):
    e = ESTILOS.get(ESTILO)
    if not e or rol is None:
        return None
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", e.get(rol, ""))
    return ruta if os.path.exists(ruta) else None

def fuente_para(palabra, tamano):
    """Fuente según el rol actual; la palabra hilo va en la tipografía de hilo."""
    if ROL is not None and _es_enfasis(palabra):
        return cargar_fuente(tamano, _archivo_rol("hilo"))
    return cargar_fuente(tamano)

_CACHE_FUENTES = {}

def cargar_fuente(tamano, archivo=None):
    archivo = archivo or _archivo_rol(ROL)
    if archivo and "Garamond" in archivo:
        tamano = tamano * 1.2      # Garamond tiene el ojo chico: se iguala a las otras
    clave = (int(tamano), archivo)
    if clave not in _CACHE_FUENTES:
        _CACHE_FUENTES[clave] = (ImageFont.truetype(archivo, max(1, int(tamano)))
                                 if archivo else _cargar_fuente_base(tamano))
    return _CACHE_FUENTES[clave]


def _cargar_fuente_base(tamano):
    rutas_posibles = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
    ]
    script_dir = os.path.dirname(os.path.abspath(__file__))
    ruta_local = os.path.join(script_dir, "fonts", "DejaVuSans.ttf")
    if os.path.exists(ruta_local):
        rutas_posibles.insert(0, ruta_local)

    for ruta in rutas_posibles:
        if os.path.exists(ruta):
            try:
                return ImageFont.truetype(ruta, max(1, int(tamano)))
            except Exception:
                pass

    # Fallback: fuente bitmap de PIL — NO soporta caracteres acentuados.
    # Los acentos (ó, ú, á, ñ...) aparecen como cajas en la impresión.
    # Solución: sudo apt install -y fonts-dejavu-core
    print("⚠️  FUENTE TTF NO ENCONTRADA — instalar: sudo apt install fonts-dejavu-core")
    try:
        return ImageFont.load_default(size=max(1, int(tamano)))
    except TypeError:
        return ImageFont.load_default()


def cargar_frases(ruta="frases.txt"):
    """Una frase por línea. Si el archivo no existe, usa un set mínimo de respaldo."""
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            frases = [linea.strip() for linea in f if linea.strip()]
        if frases:
            return frases
    print(f"⚠️  No se encontró (o está vacío) '{ruta}' — usando frases de respaldo.")
    return FRASES_POR_DEFECTO


# ============================================================
# DIBUJO DE TEXTO
# ============================================================
def dibujar_texto_con_negrita(draw, texto, x, y, tamano, es_negrita=False, color=COLOR_TEXTO, anchor=None):
    if ROL is not None and ESTILO in ESTILOS:
        draw.text((x, y), texto, fill=COLOR_NEGRITA, font=fuente_para(texto, tamano), anchor=anchor)
        return
    fuente = cargar_fuente(tamano)
    if es_negrita:
        draw.text((x + 1, y), texto, fill=COLOR_NEGRITA, font=fuente)
        draw.text((x, y + 1), texto, fill=COLOR_NEGRITA, font=fuente)
        draw.text((x, y), texto, fill=COLOR_NEGRITA, font=fuente)
    else:
        draw.text((x, y), texto, fill=color, font=fuente)





# ============================================================
# TRANSFORMACIONES — todas top-anchored: reciben y_top, devuelven altura usada
# ============================================================
# ============================================================
# 28/11 — LEGIBILIDAD: las frases ya no se cortan en el borde (antes, en las
# transformaciones en línea, las palabras que no cabían se perdían: de ahí
# muchas frases sin sentido). Ahora fluyen a la línea siguiente.
# ENFASIS: raíces de palabras que se marcan (la palabra puente de la estrofa).
# ============================================================
ENFASIS = set()

def _es_enfasis(palabra):
    from estrofa import raiz
    return raiz(palabra) in ENFASIS if ENFASIS else False

def _palabra_fuerte(palabras, rng):
    """Índice de la palabra a destacar: la puente si está; si no, una con carga."""
    from estrofa import raiz
    for i, p in enumerate(palabras):
        if _es_enfasis(p):
            return i
    llenas = [i for i, p in enumerate(palabras) if raiz(p) and len(p) >= 4]
    return rng.choice(llenas) if llenas else rng.randrange(len(palabras))

# 28/11: alineación de los versos en línea. La fija generar_estrofa por verso.
#   izq · der · centro · aire (justificado a lo ancho)
#   hasta_eje (termina en una vertical) · desde_eje (parte en esa vertical)
#   isla (columna angosta corrida)
ALINEAR = {"modo": "izq"}

def _caja(x0, ancho):
    """Límites izquierdo y derecho disponibles según la alineación."""
    a = ALINEAR
    izq, der = x0, ancho - MARGEN
    if a["modo"] == "hasta_eje":
        der = a["eje"]
    elif a["modo"] == "desde_eje":
        izq = max(x0, a["eje"])
    elif a["modo"] == "isla":
        izq = max(x0, a["x"]); der = min(der, izq + a["w"])
    return izq, der


def _fluir(draw, items, y_top, ancho, x0=MARGEN, interlinea=8):
    """Dibuja (palabra, tamaño, negrita), salta de línea cuando no cabe, alinea
    cada línea por su LÍNEA BASE (antes por arriba: escalerita) y la ubica
    según ALINEAR. Devuelve la altura usada."""
    izq, der = _caja(x0, ancho)
    # si una palabra no cabe en el lado del eje o en la isla, ese verso usa
    # todo el ancho (antes se salía por el borde)
    mas_ancha = max((draw.textlength(p, font=fuente_para(p, t)) for p, t, _ in items), default=0)
    if mas_ancha > der - izq:
        izq, der = x0, ancho - MARGEN
    modo_tab = ALINEAR["modo"] == "tab"
    respira = ALINEAR.get("respira", False)
    interlinea = ALINEAR.get("interlinea", interlinea)
    pausas = set()                 # índices de línea que van después de una coma
    lineas, linea, x = [], [], 0
    for palabra, t, b in items:
        if respira and linea and linea[-1][0].endswith((",", ";", ":")):
            lineas.append(linea); linea, x = [], 0
            pausas.add(len(lineas))
        f = fuente_para(palabra, t)
        w = draw.textlength(palabra, font=f)
        esp = max(14, int(t * 0.38))
        if modo_tab and linea:                 # cada palabra salta a la próxima columna
            paso_tab = (der - izq) / 4
            x = -(-x // paso_tab) * paso_tab
        if linea and x + w > der - izq:
            lineas.append(linea); linea, x = [], 0
        linea.append([palabra, t, b, x, f, w])
        x += w + esp
    if linea:
        lineas.append(linea)
    modo = ALINEAR["modo"]
    y = y_top
    for n_ln, ln in enumerate(lineas):
        if n_ln in pausas:
            y += ALINEAR.get("pausa", 26)
        ancho_ln = ln[-1][3] + ln[-1][5]
        libre = (der - izq) - ancho_ln
        if modo in ("der", "hasta_eje"):
            dx = libre
        elif modo == "centro":
            dx = libre / 2
        else:
            dx = 0
        if modo == "aire" and len(ln) > 1 and (n_ln < len(lineas) - 1 or len(lineas) == 1):
            extra = libre / (len(ln) - 1)
            for k, it in enumerate(ln):
                it[3] += extra * k
        asc = max(it[4].getmetrics()[0] for it in ln)
        desc = max(it[4].getmetrics()[1] for it in ln)
        base = y + asc
        for palabra, t, b, xx, f, w in ln:
            dibujar_texto_con_negrita(draw, palabra, max(MARGEN, int(izq + dx + xx)), base, t, b, anchor="ls")
        y = base + desc + interlinea
    return y - y_top + 4


def transformacion_0_tension(draw, frase, x_centro, y_top, ancho, paso, img=None):
    palabras = frase.split()
    if not palabras:
        return 20
    rng = random.Random(paso * 7)
    k = _palabra_fuerte(palabras, rng)
    # 28/11: dos tamaños, no uno al azar por palabra (la línea "temblaba")
    base, alto = _e(14), _e(23 + rng.randint(0, 3))
    items = [(p, alto if i == k else base, i == k) for i, p in enumerate(palabras)]
    return _fluir(draw, items, y_top, ancho)


def transformacion_1_fragmentacion(draw, frase, x_centro, y_top, ancho, paso, img=None):
    """La frase en 2-3 tramos escalonados, cortada donde respira (comas, "y")."""
    palabras = frase.split()
    if not palabras:
        return 20
    rng = random.Random(paso * 11)
    cortes = [i for i in range(1, len(palabras))
              if palabras[i - 1].endswith(",") or palabras[i].lower() in ("y", "pero", "que", "porque", "cuando")]
    if not cortes and len(palabras) >= 4:
        cortes = [len(palabras) // 2]
    cortes = sorted(rng.sample(cortes, min(2, len(cortes)))) if cortes else []
    tramos, a = [], 0
    for c in cortes + [len(palabras)]:
        if c > a:
            tramos.append(palabras[a:c]); a = c
    y = y_top
    for n, tramo in enumerate(tramos):
        t = _e(18 + rng.randint(0, 4)) if n % 2 == 0 else _e(13 + rng.randint(0, 2))
        x0 = MARGEN + min(n * rng.randint(40, 90), ancho // 3)
        y += _fluir(draw, [(p, t, n % 2 == 0 or _es_enfasis(p)) for p in tramo], y, ancho, x0=x0)
    return y - y_top


def transformacion_2_vertical(draw, frase, x_centro, y_top, ancho, paso, img=None):
    """Letras en columna, ahora legible: todas del mismo tamaño y centradas,
    la primera letra de cada palabra en negrita, y un hueco claro (casi una
    letra entera) entre palabras. Frases largas: varias columnas, que se leen
    de izquierda a derecha."""
    palabras = frase.split()
    if not palabras:
        return 20
    rng = random.Random(paso * 13 + 3)
    t = _e(15)
    paso_y, hueco = int(t * 1.02), int(t * 0.95)
    _rol_previo = globals()["ROL"]
    if _rol_previo is not None:
        globals()["ROL"] = "letras"
    f = cargar_fuente(t)
    columnas, actual, n = [], [], 0
    for p in palabras:
        if actual and n + len(p) > 15:
            columnas.append(actual); actual, n = [], 0
        actual.append(p); n += len(p) + 1
    columnas.append(actual)
    sep = int(t * 2.4)
    ancho_bloque = (len(columnas) - 1) * sep + t
    x0 = rng.randint(MARGEN + 10, max(MARGEN + 10, ancho - MARGEN - ancho_bloque))
    if "ruta" in ALINEAR:                     # 28/11: la columna sigue la ruta del rollo
        x0 = max(MARGEN + 10, min(ancho - MARGEN - ancho_bloque, ALINEAR["ruta"] - ancho_bloque // 2))
    y_max = y_top
    for ci, col in enumerate(columnas):
        xc, y = x0 + ci * sep + t // 2, y_top
        for p in col:
            fuerte = _es_enfasis(p)
            for k, c in enumerate(p):
                fc = cargar_fuente(t, _archivo_rol("hilo")) if (fuerte and _rol_previo is not None) else f
                w = draw.textlength(c, font=fc)
                if _rol_previo is not None:
                    draw.text((xc - w // 2, y), c, fill=COLOR_NEGRITA, font=fc)
                else:
                    dibujar_texto_con_negrita(draw, c, xc - w // 2, y, t, k == 0 or fuerte)
                y += paso_y
            y += hueco
        y_max = max(y_max, y)
    globals()["ROL"] = _rol_previo
    return y_max - y_top


def transformacion_3_escalada(draw, frase, x_centro, y_top, ancho, paso, img=None):
    palabras = frase.split()
    if not palabras:
        return 20
    n = max(1, len(palabras) - 1)
    items = [(p, int(_e(13 + (i / n) * 13)), i > len(palabras) // 2 or _es_enfasis(p))
             for i, p in enumerate(palabras)]
    return _fluir(draw, items, y_top, ancho)


def transformacion_4_colapso(draw, frase, x_centro, y_top, ancho, paso, img=None):
    palabras = frase.split()
    if not palabras:
        return 20
    n = max(1, len(palabras) - 1)
    items = [(p, int(_e(26 - (i / n) * 13)), i < len(palabras) // 3 or _es_enfasis(p))
             for i, p in enumerate(palabras)]
    return _fluir(draw, items, y_top, ancho)


def transformacion_5_pliegue(draw, frase, x_centro, y_top, ancho, paso, img=None):
    """
    No es un espejo (invertir los caracteres es un gesto plano). Es un
    pliegue: la frase sigue leyéndose derecho, pero a la mitad el soporte
    "se da vuelta" — las palabras siguientes se dibujan rotadas 180°, como
    si el papel se doblara sobre sí mismo sin cortarse. Más cerca de la
    cinta de Moebius/botella de Klein de la que habla Berenguer que una
    simple reversión de texto.
    """
    palabras = frase.split()
    if not palabras:
        return 20

    random.seed(paso * 17)
    punto_pliegue = max(1, len(palabras) // 2)

    x_actual = MARGEN
    y_actual = y_top
    y_fin = y_top + 20

    for i, palabra in enumerate(palabras):
        tamano = _e(14 + random.randint(0, 8))
        es_negrita = i < punto_pliegue

        fuente = cargar_fuente(tamano)
        bbox = draw.textbbox((0, 0), palabra, font=fuente)
        ancho_palabra = bbox[2] - bbox[0]
        alto_palabra = bbox[3] - bbox[1]

        if x_actual + ancho_palabra > ancho - MARGEN:
            x_actual = MARGEN
            y_actual += tamano + 6

        if i < punto_pliegue or img is None:
            # antes del pliegue: derecho, normal
            dibujar_texto_con_negrita(draw, palabra, x_actual, y_actual, tamano, es_negrita)
        else:
            # después del pliegue: rotado 180°.
            # El canvas temporal lleva padding extra para que PIL no clipe
            # letras con ascendentes/descendentes al rotar. La posición de
            # pegado se ajusta para compensar el padding y mantener la
            # palabra en la misma posición visual.
            pad = 12
            tmp_w = ancho_palabra + pad * 2
            tmp_h = tamano + pad * 2
            tmp = Image.new("RGBA", (tmp_w, tmp_h), (0, 0, 0, 0))
            ImageDraw.Draw(tmp).text((pad, pad), palabra, fill=COLOR_NEGRITA, font=fuente)
            rotated = tmp.rotate(180)
            paste_x = max(0, x_actual - pad)
            paste_y = max(0, y_actual - pad)
            img.paste(rotated, (paste_x, paste_y), rotated)

        x_actual += ancho_palabra + random.randint(4, 12)
        y_fin = y_actual + tamano + 6

    return y_fin - y_top


def transformacion_7_cascada_diagonal(draw, frase, x_centro, y_top, ancho, paso, img=None):
    """
    Las palabras siguen una línea diagonal real que cruza el plano —
    no una escalera con indentación, sino un ángulo sostenido de arriba
    a abajo, de izquierda a derecha o al revés. El ojo tiene que seguir
    la diagonal para leer. Como Berenguer disponía el texto sobre la
    superficie del papel, siguiendo líneas invisibles que cruzan el espacio.
    """
    palabras = frase.split()
    if not palabras:
        return 20

    random.seed(paso * 23)
    n = len(palabras)
    sentido = random.choice([-1, 1])  # -1: de derecha a izquierda; 1: de izquierda a derecha

    # Definir los dos extremos de la diagonal en el espacio del lienzo
    if sentido == 1:
        x_inicio = MARGEN
        x_fin = ancho - MARGEN - 60
    else:
        x_inicio = ancho - MARGEN - 60
        x_fin = MARGEN

    tamano_base = _e(12 + random.randint(0, 6))
    alto_palabra = tamano_base + 6
    alto_total = n * alto_palabra

    for i, palabra in enumerate(palabras):
        t = i / max(1, n - 1)
        x = int(x_inicio + t * (x_fin - x_inicio))
        y = y_top + i * alto_palabra

        tamano = tamano_base + random.randint(-2, 4)
        es_negrita = _es_enfasis(palabra) or random.random() < 0.2

        fuente = cargar_fuente(tamano)
        bbox = draw.textbbox((0, 0), palabra, font=fuente)
        ancho_palabra = bbox[2] - bbox[0]
        x_dibujo = max(MARGEN, min(ancho - MARGEN - ancho_palabra, x))
        dibujar_texto_con_negrita(draw, palabra, x_dibujo, y, tamano, es_negrita)

    return alto_total


def transformacion_8_palabras_dispersas(draw, frase, x_centro, y_top, ancho, paso, img=None):
    """
    Palabras sueltas distribuidas en el espacio blanco sin línea horizontal
    que las organice — como si hubieran caído o flotado, cada una en su
    posición propia. Solo texto, solo blanco alrededor. Más silencio que
    las otras transformaciones — una pausa en el poema.
    """
    palabras = frase.split()
    if not palabras:
        return 30

    random.seed(paso * 29)

    # altura_zona debe ser proporcional al tamaño de fuente máximo para que
    # las 4 palabras no se pisen. Con _e(14..24) el máximo es ~48px por línea.
    tamano_estimado = _e(20)
    altura_zona = max(tamano_estimado * 4 + 30, 90) + random.randint(0, 20)

    n = min(4, len(palabras))
    seleccion = random.sample(palabras, n)
    zonas_x = [MARGEN, ancho // 3, ancho * 2 // 3, ancho - 100]
    # Offsets Y estrictamente crecientes — antes [0, 1/3, 2/3, 1/2] causaba
    # que la 4ª palabra cayera ENTRE la 2ª y la 3ª, produciendo superposición.
    zonas_y_offset = [
        0,
        altura_zona // 4,
        altura_zona // 2,
        3 * altura_zona // 4,
    ]

    for i, palabra in enumerate(seleccion):
        tamano = _e(14 + random.randint(0, 10))
        es_negrita = random.random() < 0.4
        x = zonas_x[i % len(zonas_x)] + random.randint(-10, 10)
        y = y_top + zonas_y_offset[i % len(zonas_y_offset)] + random.randint(0, 12)
        fuente = cargar_fuente(tamano)
        bbox = draw.textbbox((0, 0), palabra, font=fuente)
        x = max(MARGEN, min(ancho - MARGEN - (bbox[2] - bbox[0]), x))
        dibujar_texto_con_negrita(draw, palabra, x, y, tamano, es_negrita)

    return altura_zona


def transformacion_9_mesostico(draw, frase, x_centro, y_top, ancho, paso, img=None):
    """
    El mesostico de John Cage — técnica que Berenguer conocía y que encaja
    con su interés en la topología del texto y el espacio:

    Una palabra "espina" corre verticalmente por una columna fija. Cada
    línea horizontal contiene esa letra de la espina en esa columna exacta,
    con el resto de la palabra desplegándose a los lados. La letra de la
    espina se enfatiza (negrita, tamaño mayor).

    Ejemplo con espina "RÍO":
        fo  R  mateando
        d   Í  stribución
      región O  cidental

    La espina se elige como la palabra más larga de la frase fuente, y las
    líneas horizontales son palabras del mismo texto buscando esa letra.
    """
    palabras = frase.split()
    if len(palabras) < 2:
        return 20

    random.seed(paso * 37)
    # Elegir la espina: la palabra más larga de la frase
    espina = max(palabras, key=len).upper()
    if len(espina) < 2:
        espina = frase[:4].upper().replace(" ", "")

    # Normalizar caracteres acentuados — la espina usa letras individuales
    # que deben renderizarse correctamente con cualquier fuente, incluyendo
    # el fallback bitmap de PIL que no soporta Unicode completo.
    espina = "".join(_normalizar_char(c) for c in espina) or espina

    # Usar solo una porción aleatoria de la espina — no todas las letras,
    # como hacía Berenguer: a veces 2 letras, a veces 4, rara vez más.
    n_letras_disponibles = len(espina)
    n_letras_usar = random.randint(2, min(5, n_letras_disponibles))
    inicio_espina = random.randint(0, max(0, n_letras_disponibles - n_letras_usar))
    espina = espina[inicio_espina:inicio_espina + n_letras_usar]

    # Columna fija donde cae la letra de la espina
    col_espina = ancho // 3 + random.randint(-20, 20)

    tamano_normal = _e(16 + random.randint(0, 4))
    tamano_espina = tamano_normal + 8
    alto_linea = tamano_espina + 6

    y_actual = y_top
    palabras_pool = palabras * 3  # repetir para tener suficiente material

    for i_letra, letra in enumerate(espina):
        # Buscar una palabra del pool que contenga esta letra
        palabra_linea = None
        for pw in palabras_pool:
            if letra.lower() in pw.lower() or letra in pw.upper():
                palabra_linea = pw
                palabras_pool.remove(pw)
                break
        if palabra_linea is None:
            palabra_linea = letra

        # Encontrar la posición de la letra dentro de la palabra
        idx_en_palabra = next(
            (j for j, c in enumerate(palabra_linea.upper()) if c == letra),
            0
        )

        # Dibujar la parte de la palabra ANTES de la letra de la espina
        parte_antes = palabra_linea[:idx_en_palabra]
        parte_despues = palabra_linea[idx_en_palabra + 1:]

        fuente_normal = cargar_fuente(tamano_normal)
        fuente_espina = cargar_fuente(tamano_espina)

        if parte_antes:
            bbox = draw.textbbox((0, 0), parte_antes, font=fuente_normal)
            ancho_antes = bbox[2] - bbox[0]
            x_antes = col_espina - ancho_antes - 2
            if x_antes >= MARGEN:
                draw.text((x_antes, y_actual + (tamano_espina - tamano_normal) // 2),
                          parte_antes, fill=COLOR_TEXTO, font=fuente_normal)

        # Dibujar la letra de la espina, enfatizada
        draw.text((col_espina, y_actual), letra, fill=COLOR_NEGRITA, font=fuente_espina)
        bbox_espina = draw.textbbox((0, 0), letra, font=fuente_espina)
        x_despues = col_espina + (bbox_espina[2] - bbox_espina[0]) + 2

        if parte_despues:
            bbox_despues = draw.textbbox((0, 0), parte_despues, font=fuente_normal)
            ancho_despues = bbox_despues[2] - bbox_despues[0]
            if x_despues + ancho_despues <= ancho - MARGEN:
                draw.text((x_despues, y_actual + (tamano_espina - tamano_normal) // 2),
                          parte_despues, fill=COLOR_TEXTO, font=fuente_normal)

        y_actual += alto_linea

    return y_actual - y_top


def transformacion_10_escalera_letras(draw, frase, x_centro, y_top, ancho, paso, img=None):
    """
    Las letras de una o dos palabras bajan o suben en diagonal letra por letra
    — no palabras enteras en ángulo, sino cada letra individual desplazada un
    paso respecto a la anterior, formando una escalera de signos. El tamaño
    puede variar levemente entre letras para que la escalera respire.
    Como los poemas visuales de Berenguer donde los caracteres se distribuyen
    en el espacio siguiendo una trayectoria, no una línea horizontal.
    """
    palabras = frase.split()
    if not palabras:
        return 20

    random.seed(paso * 41)

    # Elegir 1 o 2 palabras para la escalera
    n_palabras = random.randint(1, min(2, len(palabras)))
    seleccion = random.sample(palabras, n_palabras)
    texto = " ".join(seleccion)

    sentido = random.choice([-1, 1])   # -1 sube, 1 baja
    # 28/11: pasos mayores que la letra — antes se montaban unas sobre otras
    paso_x = random.randint(26, 34)    # cuánto avanza horizontalmente cada letra
    paso_y = random.randint(16, 26) * sentido  # cuánto sube/baja cada letra

    n_chars = max(1, len(texto.replace(' ', '')))

    # Punto de arranque: si baja empezamos arriba-izquierda; si sube,
    # calculamos el y de inicio para que el extremo superior no supere y_top
    # (antes con y_start = y_top+60 fijo, las letras podían subir por ENCIMA
    # de y_top solapándose con la transformación anterior).
    if sentido == 1:
        x = MARGEN + random.randint(0, 30)
        y = y_top + random.randint(5, 20)
    else:
        # sentido==-1: y decrece, necesitamos y_start suficientemente abajo
        desplazamiento_total = abs(paso_y) * n_chars
        y_start_minimo = y_top + desplazamiento_total + 20
        x = MARGEN + random.randint(0, 30)
        y = y_start_minimo + random.randint(0, 20)

    y_min, y_max = y, y
    for char in texto:
        tamano = _e(15 + random.randint(-1, 2))
        es_negrita = random.random() < 0.3
        if x > ancho - MARGEN - 10:
            break
        if char != ' ':
            char_safe = _normalizar_char(char) or char
            dibujar_texto_con_negrita(draw, char_safe, int(x), int(y), tamano, es_negrita)
        x += paso_x
        y += paso_y
        y_min = min(y_min, y)
        y_max = max(y_max, y)

    return int(y_max - y_top) + 30


TRANSFORMACIONES = [
    transformacion_0_tension,
    transformacion_1_fragmentacion,
    transformacion_2_vertical,
    transformacion_3_escalada,
    transformacion_4_colapso,
    # transformacion_5_pliegue,   # 27/11: fuera — la mitad de la frase quedaba boca abajo
    transformacion_7_cascada_diagonal,
    transformacion_8_palabras_dispersas,
    transformacion_9_mesostico,
    transformacion_10_escalera_letras,
]
N_TRANSFORMACIONES = len(TRANSFORMACIONES)



def dibujar_frase(draw, frase, y_top, ancho, paso, img=None):
    """Dibuja una frase con la transformación que le toca según `paso`,
    top-anchored en y_top. Devuelve la altura real que ocupó."""
    transformacion = TRANSFORMACIONES[paso % N_TRANSFORMACIONES]
    x_centro = ancho // 2
    altura = transformacion(draw, frase, x_centro, y_top, ancho, paso, img=img)
    return max(15, int(altura))


# ============================================================
# GENERADOR DE SEGMENTOS SECUENCIALES (320x256) — para el transmisor
# ============================================================
def generar_segmento_secuencial(frases, indice_frase=0, offset=0,
                                 alto_objetivo=ALTO_SEGMENTO, ancho=ANCHO,
                                 separador=True, registro=None):
    """
    Genera UN segmento de (ancho × alto_objetivo) en resolución nativa de
    la impresora (ancho=576 dots por defecto), continuando exactamente donde
    quedó el segmento anterior.  Devuelve (imagen, nuevo_indice_frase,
    nuevo_offset) para persistir y pasar a la siguiente llamada.

    separador=True dibuja una línea gris tenue al pie del segmento para
    delimitar visualmente cada frase recibida en el rollo continuo.

    IMPORTANTE: `indice_frase` cumple doble función — decide qué frase tocar
    (`frases[idx % len(frases)]`) Y alimenta la semilla aleatoria de cada
    transformación (idx crudo, sin módulo).  El valor que se devuelve y
    persiste NUNCA se le aplica % len(frases) para que la aleatoriedad no
    se repita al completar una vuelta del pool.
    """
    # Mayor que la altura máxima posible de una sola frase. La transformación
    # 2 (letras en columna vertical) es la más alta: apila una letra por
    # línea, así que con las frases más largas del pool (~55 caracteres)
    # puede llegar a ~1900px. 900px no alcanzaba para ese caso y volvía a
    # activar el resguardo de recorte (el mismo bug que se está corrigiendo).
    buffer_extra = 3000
    canvas_alto = alto_objetivo + buffer_extra

    # Padding vertical: 20px en blanco arriba y abajo de cada segmento impreso.
    # Garantiza separación visible entre prints consecutivos sin depender del
    # avance de papel del receptor, y aleja el contenido del borde superior.
    PAD_V = 20

    img = Image.new("RGB", (ancho, canvas_alto), COLOR_FONDO)
    draw = ImageDraw.Draw(img)

    # 27/11: archivo para publicación — si se pasa una lista en `registro`, se
    # anota cada texto dibujado con su posición (x, y en puntos) y tamaño.
    if registro is not None:
        _text_original = draw.text
        def _text_registrado(xy, text, *a, **k):
            fuente = k.get("font")
            registro.append((int(xy[0]), int(xy[1]), str(text),
                             getattr(fuente, "size", None)))
            return _text_original(xy, text, *a, **k)
        draw.text = _text_registrado

    y_cursor = PAD_V - offset   # el contenido arranca 20px desde arriba
    idx = indice_frase
    dibujadas = []  # (idx, y_start, altura)

    # ── Ruptura de regularidad visual ───────────────────────────────────
    # Sin jitter, la transformación 2 (letras en columna vertical) siempre
    # cae en las posiciones globales 2, 12, 22, 32… del índice — completamente
    # predecible. El rollo empieza a leerse como: bloque diverso → columna →
    # bloque diverso → columna, con una regularidad casi tipográfica.
    #
    # Dos mecanismos para romperla:
    #
    # 1. JITTER DE INICIO: al comenzar cada segmento se elige un desplazamiento
    #    aleatorio 0..N-1 que se suma al índice de transformación (pero NO al
    #    índice de frase ni al estado guardado). Cada segmento empieza en un
    #    punto distinto del ciclo de 10 transformaciones.
    #
    # 2. PASO VARIABLE: dentro del segmento, el índice de transformación no
    #    siempre avanza de 1 en 1 — a veces salta 2 o 3 posiciones. El ciclo
    #    de 10 se recorre a velocidad irregular: la columna vertical aparece
    #    más o menos según el ritmo del salto, nunca en un compás fijo.
    #    PROB_SALTO controla con qué frecuencia se produce un salto.
    PROB_SALTO = 0.35   # 35% de las transformaciones dan un salto extra de 1-2
    jitter = random.randint(0, N_TRANSFORMACIONES - 1)
    paso_transf = idx + jitter   # índice para seleccionar transformación
    # ────────────────────────────────────────────────────────────────────

    while y_cursor < (alto_objetivo - PAD_V):
        frase = frases[idx % len(frases)]
        y_start = y_cursor
        altura = dibujar_frase(draw, frase, y_cursor, ancho, paso_transf, img=img)
        dibujadas.append((idx, y_start, altura))
        y_cursor = y_start + altura + ESPACIO_ENTRE_FRASES
        idx += 1
        # Paso variable: avanzar 1 posición extra en el ciclo de transformaciones
        # con probabilidad PROB_SALTO, para que la columna vertical no aparezca
        # siempre en el mismo compás del bloque.
        paso_transf += 1 + (random.randint(1, 2) if random.random() < PROB_SALTO else 0)

    # ------------------------------------------------------------------
    # ALTO REAL DEL SEGMENTO: nunca se recorta a mitad de una transformación.
    #
    # Antes: se recortaba siempre a `alto_objetivo` fijo (400px). Si la
    # última transformación dibujada quedaba a medio camino en ese punto,
    # se cortaba en seco (palabras/letras cortadas al FINAL de la
    # impresión) y se guardaba un `offset` para "continuar" esa misma
    # transformación en la próxima llamada.
    #
    # Ese `offset` solo tiene sentido si la próxima llamada dibuja la
    # MISMA lista de frases en el mismo punto de continuidad (como en el
    # modo rollo standalone). Pero receptor_fsk.py arma una lista nueva
    # de una sola frase (el texto recién decodificado) en cada llamada,
    # así que el offset heredado terminaba aplicándose a un texto
    # distinto: el resultado era que las primeras palabras del texto
    # NUEVO se dibujaban desplazadas fuera del área visible — cortadas
    # al INICIO de la impresión siguiente.
    #
    # Ahora: se deja que la última transformación termine completa
    # (el alto del segmento pasa a ser "~alto_objetivo o un poco más",
    # nunca menos) y nunca se devuelve un offset fraccional. Como el
    # rollo se imprime sin cortes entre segmentos, un segmento un poco
    # más alto no afecta nada — solo evita cortar texto a la mitad.
    # ------------------------------------------------------------------
    if dibujadas:
        _, ultimo_y_start, ultima_altura = dibujadas[-1]
        alto_real = ultimo_y_start + ultima_altura + PAD_V
    else:
        alto_real = alto_objetivo
    # Resguardo: no exceder el canvas interno (buffer_extra ya cubre con
    # margen la altura máxima esperada de una transformación).
    alto_real = min(alto_real, canvas_alto)

    img_final = img.crop((0, 0, ancho, alto_real))

    # Línea separadora al pie del segmento (delimita frases en el rollo)
    if separador:
        d_sep = ImageDraw.Draw(img_final)
        d_sep.line([(0, alto_real - 2), (ancho - 1, alto_real - 2)],
                   fill=(200, 200, 200), width=1)

    # Como ninguna transformación queda a medias, siempre se continúa
    # limpio desde la próxima frase/índice, sin offset fraccional.
    nuevo_indice = idx
    nuevo_offset = 0

    return img_final, nuevo_indice, nuevo_offset


# ============================================================
# 28/11 — ESTROFA (ver estrofa.py): llamada (lo recibido) + eco (otro verso de
# las entrevistas, enlazado por una palabra o un tema) + a veces resonancia.
# Reemplaza la tira que repetía la misma frase 4-5 veces.
# ============================================================
# Transformaciones que mantienen la frase entera y en orden (se puede leer):
LEGIBLES = [transformacion_0_tension, transformacion_1_fragmentacion,
            transformacion_2_vertical, transformacion_3_escalada,
            transformacion_4_colapso, transformacion_7_cascada_diagonal]
PROB_RESONANCIA = 0.2
ESPACIO_VERSOS = 34

def elegir_alineaciones(rng, ancho=ANCHO):
    """28/11: alineación de cada estrofa, al azar entre varias maneras de
    ubicar llamada y eco en el papel."""
    eje = int(ancho * rng.uniform(0.42, 0.62))
    w = int(ancho * 0.55)
    opciones = [
        (20, ({"modo": "izq"}, {"modo": "izq"})),
        (10, ({"modo": "der"}, {"modo": "der"})),
        (18, ({"modo": "izq"}, {"modo": "der"})),                       # diálogo
        (18, ({"modo": "hasta_eje", "eje": eje}, {"modo": "desde_eje", "eje": eje})),
        (14, ({"modo": "isla", "x": MARGEN, "w": w}, {"modo": "isla", "x": int(ancho * 0.40), "w": w})),
        (10, ({"modo": "tab"}, {"modo": "tab"})),
        (6, ({"modo": "centro"}, {"modo": "centro"})),
    ]
    total = sum(p for p, _ in opciones)
    r = rng.uniform(0, total)
    for p, al in opciones:
        r -= p
        if r <= 0:
            return al
    return opciones[0][1]

ALINEACION_AUTOMATICA = True

def elegir_espacios(rng, modo_eco):
    """28/11: espacios con sentido.
    · interlineado: junto / normal / abierto (lectura lenta)
    · respira: corte de línea y pausa después de cada coma (donde se respira)
    · distancia entre llamada y eco según el vínculo: con hilo, cerca (responde
      enseguida); sin vínculo, lejos (llega de otra parte)
    · silencio: a veces papel en blanco antes de la estrofa"""
    # 28/11: sin interlineado "normal" — o junto o abierto
    inter = rng.randint(0, 4) if rng.random() < 0.5 else rng.randint(26, 40)
    respira = rng.random() < 0.45
    if modo_eco == "HILO":
        dist = rng.randint(10, 26)
    elif modo_eco in ("PUENTE", "TEMA", "HILO_PREVIO"):
        dist = rng.randint(30, 50)
    else:
        dist = rng.randint(60, 120)
    silencio = rng.randint(60, 150) if rng.random() < 0.1 else 0
    return {"interlinea": inter, "respira": respira, "pausa": rng.randint(18, 40),
            "distancia": dist, "silencio": silencio}

ESPACIOS_AUTOMATICOS = True

# ============================================================
# 28/11 — FLUJO DEL ROLLO: las tiras no se deciden cada una por su cuenta.
#  · RUTA: la posición del texto deriva por el papel de tira en tira, como un
#    repartidor por la ciudad, con algún giro brusco. El rollo es un recorrido.
#  · RESPIRACIÓN según la jornada: tras una racha de estrofas densas viene una
#    con aire (papel en blanco antes, interlineado abierto). En hora punta
#    (almuerzo 12:30–14:30 y desde las 18:00) todo se aprieta y no hay aire.
# El estado (ruta, racha) se guarda en estado_poema.json.
# ============================================================
FLUJO = True

def es_hora_punta(hora):
    m = hora.hour * 60 + hora.minute
    return 750 <= m < 870 or m >= 1080

def planificar_flujo(estado, rng, hora, modo_eco, ancho=ANCHO):
    punta = es_hora_punta(hora)
    lo, hi = MARGEN + 60, ancho - MARGEN - 60
    ruta = estado.get("ruta", ancho // 2)
    if rng.random() < 0.15:                       # giro: dobla en una esquina
        ruta = rng.randint(lo, hi)
    else:
        ruta += int(rng.gauss(0, 70))
    ruta = max(lo, min(hi, ruta))
    estado["ruta"] = ruta
    # respiración
    racha = estado.get("racha", 0) + 1
    umbral = rng.randint(7, 10) if punta else rng.randint(3, 5)
    aire = racha >= umbral and not punta
    estado["racha"] = 0 if aire else racha
    esp = elegir_espacios(rng, modo_eco)
    if punta:
        esp.update(interlinea=rng.randint(0, 6), silencio=0,
                   distancia=int(esp["distancia"] * 0.55), respira=rng.random() < 0.25)
    elif aire:
        esp.update(interlinea=rng.randint(28, 42), respira=True, pausa=rng.randint(34, 56),
                   distancia=esp["distancia"] + rng.randint(50, 110),
                   silencio=rng.randint(90, 240))
    else:
        esp["silencio"] = 0
    # alineación que sigue la ruta
    r = ruta / ancho
    w = int(ancho * (0.62 if punta else 0.5))
    isla = {"modo": "isla", "x": max(MARGEN, min(ancho - MARGEN - w, ruta - w // 2)), "w": w}
    eje = {"eje": ruta}
    tirada = rng.random()
    if tirada < 0.12:
        al = ({"modo": "izq"}, {"modo": "der"})                  # diálogo
    elif tirada < 0.2:
        al = ({"modo": "tab"}, {"modo": "tab"})
    elif r < 0.33:
        al = (dict(isla), dict(isla)) if rng.random() < 0.5 else ({"modo": "izq"}, dict(isla))
    elif r > 0.67:
        al = ({"modo": "der"}, {"modo": "hasta_eje", **eje}) if rng.random() < 0.5 else \
             ({"modo": "hasta_eje", **eje}, {"modo": "hasta_eje", **eje})
    else:
        al = ({"modo": "hasta_eje", **eje}, {"modo": "desde_eje", **eje}) if rng.random() < 0.6 \
             else (dict(isla), dict(isla))
    for a_ in al:
        a_["ruta"] = ruta
    return al, esp, {"ruta": ruta, "punta": punta, "aire": aire}


def generar_estrofa(texto, frases, estado, ancho=ANCHO, registro=None, rng=None,
                    eco_fijo=None, formas=None, resonancia=None, alineaciones=None,
                    espacios=None):
    """Devuelve (imagen, info) con info = dict(eco, puente, modo, versos)."""
    from estrofa import eco_poetico
    rng = rng or random.Random()
    recientes = [e.lower() for e in estado.get("ecos", [])]
    if eco_fijo:
        eco, puente, modo = eco_fijo
    else:
        eco, puente, modo = eco_poetico(texto, frases, recientes, rng,
                                        estado.get("puentes", [])[-6:],
                                        cosa_previa=estado.get("cosa_texto"))
    ENFASIS.clear()
    if puente:
        ENFASIS.add(puente)

    img = Image.new("RGB", (ancho, 4000), COLOR_FONDO)
    draw = ImageDraw.Draw(img)
    if registro is not None:
        _orig = draw.text
        def _reg(xy, text, *a, **k):
            registro.append((int(xy[0]), int(xy[1]), str(text), getattr(k.get("font"), "size", None)))
            return _orig(xy, text, *a, **k)
        draw.text = _reg

    def elegir_forma(frase, evitar):
        opciones = [f for f in LEGIBLES if f is not evitar
                    and not (f is transformacion_2_vertical and len(frase) > 45)
                    and not (f is transformacion_7_cascada_diagonal and len(frase.split()) > 9)]
        return rng.choice(opciones)

    global ROL
    from datetime import datetime as _dt
    hora = estado.pop("_hora", None) or _dt.now()
    flujo = None
    if FLUJO and alineaciones is None and espacios is None:
        alineaciones, espacios, flujo = planificar_flujo(estado, rng, hora, modo, ancho)
    esp = espacios if espacios is not None else (
        elegir_espacios(rng, modo) if ESPACIOS_AUTOMATICOS else {})
    extra = {k: esp[k] for k in ("interlinea", "respira", "pausa") if k in esp}
    y = 20 + esp.get("silencio", 0)
    semilla = rng.randrange(10**6)
    f1 = formas[0] if formas else elegir_forma(texto, None)
    al = alineaciones or (elegir_alineaciones(rng, ancho) if ALINEACION_AUTOMATICA
                          else ({"modo": "izq"}, {"modo": "izq"}))
    ALINEAR.clear(); ALINEAR.update(al[0]); ALINEAR.update(extra)
    ROL = "llamada"
    y += f1(draw, texto, ancho // 2, y, ancho, semilla, img=img) + esp.get("distancia", ESPACIO_VERSOS)
    f2 = formas[1] if formas else elegir_forma(eco, f1)
    ALINEAR.clear(); ALINEAR.update(al[1]); ALINEAR.update(extra)
    ROL = "eco"
    y += f2(draw, eco, ancho // 2, y, ancho, semilla + 1, img=img)
    versos = [texto, eco]
    if puente and (rng.random() < PROB_RESONANCIA if resonancia is None else resonancia):
        palabra = next((p for p in texto.split() if _es_enfasis(p)), None)
        if palabra:
            palabra = palabra.strip(",.;:!?¡¿")
            y += ESPACIO_VERSOS
            ROL = "letras"
            y += transformacion_10_escalera_letras(draw, palabra, ancho // 2, y, ancho, semilla + 2, img=img)
            versos.append(palabra)
    ROL = None
    ALINEAR.clear(); ALINEAR.update({"modo": "izq"})
    ENFASIS.clear()
    alto = min(y + 20, img.height)
    img = img.crop((0, 0, ancho, alto))
    ImageDraw.Draw(img).line([(0, alto - 2), (ancho - 1, alto - 2)], fill=(200, 200, 200), width=1)
    estado["ecos"] = (estado.get("ecos", []) + [eco])[-30:]
    if puente:
        estado["puentes"] = (estado.get("puentes", []) + [puente])[-6:]
    if puente:
        estado["cosa"] = puente
        from estrofa import raiz as _raiz
        import poetica as _po
        c = [x for x in _po.cosas_en(eco) if _raiz(x.split()[-1]) == puente]
        if c:
            estado["cosa_texto"] = c[0]
    return img, {"eco": eco, "puente": puente, "modo": modo, "versos": versos, "flujo": flujo}


def cargar_o_crear_estado_poema(ruta_estado="estado_poema.json"):
    # 27/11: tolerante a cortes de luz — si el archivo quedó vacío o a medias,
    # usar la copia anterior (.bak) en vez de caerse en cada arranque.
    for ruta in (ruta_estado, ruta_estado + ".bak"):
        try:
            with open(ruta) as f:
                estado = json.load(f)
            if isinstance(estado, dict):
                return estado
        except (OSError, ValueError):
            pass
    return {"indice_frase": 0, "offset": 0}


def guardar_estado_poema(estado, ruta_estado="estado_poema.json"):
    # 27/11: escritura atómica (tmp + fsync + replace) y copia .bak de la anterior.
    tmp = ruta_estado + ".tmp"
    with open(tmp, "w") as f:
        json.dump(estado, f)
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(ruta_estado):
        try:
            os.replace(ruta_estado, ruta_estado + ".bak")
        except OSError:
            pass
    os.replace(tmp, ruta_estado)


# ============================================================
# MODO ROLLO STANDALONE (320 x N metros) — para imprimir directo
# ============================================================
def generar_rollo_por_bloques(frases, metros=30, carpeta_salida="rio_30m"):
    os.makedirs(carpeta_salida, exist_ok=True)

    estado = {"indice_frase": 0, "offset": 0}
    ruta_estado_local = os.path.join(carpeta_salida, "_estado_generacion.json")
    if os.path.exists(ruta_estado_local):
        with open(ruta_estado_local) as f:
            estado = json.load(f)

    metro_inicial = estado.get("metro_actual", 0)

    for m in range(metro_inicial, metros):
        print(f"📦 Generando metro {m + 1}/{metros}...", end=" ", flush=True)

        img_metro = Image.new("RGB", (ANCHO, PIXELS_POR_METRO), COLOR_FONDO)
        draw = ImageDraw.Draw(img_metro)
        y_cursor = 0
        idx = estado["indice_frase"]
        y_cursor = -estado["offset"]

        dibujadas = []
        while y_cursor < PIXELS_POR_METRO:
            frase = frases[idx % len(frases)]
            y_start = y_cursor
            altura = dibujar_frase(draw, frase, y_cursor, ANCHO, idx, img=img_metro)
            dibujadas.append((idx, y_start, altura))
            y_cursor = y_start + altura + ESPACIO_ENTRE_FRASES
            idx += 1

        # borde de metro
        draw.line([(0, 0), (ANCHO, 0)], fill=(180, 180, 180), width=3)
        draw.line([(0, PIXELS_POR_METRO - 1), (ANCHO, PIXELS_POR_METRO - 1)], fill=(180, 180, 180), width=3)
        fuente_metro = cargar_fuente(14)
        draw.text((5, 5), f"METRO {m + 1}", fill=(150, 150, 150), font=fuente_metro)

        nombre = f"metro_{m + 1:03d}_de_{metros:03d}.png"
        img_metro.save(os.path.join(carpeta_salida, nombre))
        print(f"✅ {nombre}")

        # continuar exactamente donde quedó, para el próximo metro
        nuevo_indice, nuevo_offset = None, 0
        for idx_d, y_start, altura in dibujadas:
            if y_start <= PIXELS_POR_METRO < y_start + altura:
                nuevo_indice, nuevo_offset = idx_d, PIXELS_POR_METRO - y_start
                break
        if nuevo_indice is None:
            nuevo_indice = dibujadas[-1][0] + 1 if dibujadas else idx
            nuevo_offset = 0

        estado = {"indice_frase": nuevo_indice, "offset": nuevo_offset, "metro_actual": m + 1}
        with open(ruta_estado_local, "w") as f:
            json.dump(estado, f)

    print(f"\n✅ {metros} metros generados en: {carpeta_salida}/")


# ============================================================
# MAIN
# ============================================================
def main():
    parser = argparse.ArgumentParser(description="Método Berenguer — poema visual generativo")
    parser.add_argument("--metros", type=int, default=30)
    parser.add_argument("--frases-archivo", default="frases.txt")
    parser.add_argument("--out", default="rio_30m")
    parser.add_argument("--prueba-segmento", action="store_true",
                         help="Genera un solo segmento de 320x256 de prueba (segmento_prueba.png)")
    args = parser.parse_args()

    frases = cargar_frases(args.frases_archivo)
    print(f"🎨 {len(frases)} frases cargadas desde '{args.frases_archivo}'")
    print(f"🔄 {N_TRANSFORMACIONES} transformaciones (incluye 2 diagonales nuevas)")

    if args.prueba_segmento:
        estado = cargar_o_crear_estado_poema()
        img, nuevo_idx, nuevo_off = generar_segmento_secuencial(
            frases, estado["indice_frase"], estado["offset"]
        )
        img.save("segmento_prueba.png")
        guardar_estado_poema({"indice_frase": nuevo_idx, "offset": nuevo_off})
        print(f"✅ segmento_prueba.png generado ({ANCHO}×{ALTO_SEGMENTO})")
        print(f"   próximo estado: frase {nuevo_idx}, offset {nuevo_off}px")
        return

    generar_rollo_por_bloques(frases, metros=args.metros, carpeta_salida=args.out)


if __name__ == "__main__":
    main()
