"""
28/11 — POÉTICA: gramática con huecos hecha con las entrevistas.

Los MOLDES son frases de las entrevistas con huecos donde iba una cosa, un
lugar o un tiempo. Los huecos se llenan con COSAS dichas en otras entrevistas.
La sintaxis es la del habla real (por eso se lee); el desplazamiento viene de
lo que entra en el hueco ("no puedo dejar mi país en cualquier lado").
Las únicas palabras que no están en las entrevistas son uniones mínimas
(y, como, al/del por contracción) y la concordancia (se/la, ayuda/ayudan).

Este archivo depende del texto base: si cambia el texto, hay que rehacer las
tablas (las frases nuevas = moldes nuevos; sus sustantivos = cosas nuevas).

Huecos:  {C}  cosa cualquiera     {C:fs} femenina singular   {C:p} plural
         {L}  lugar               {T} tiempo / duración
Concordancia con la primera cosa: [singular|plural]
"""
import random
import re

# (texto, género, número, tema) — todo dicho en las entrevistas
COSAS = [
    ("mi bicicleta", "f", "s", "calle"), ("la bicicleta", "f", "s", "calle"),
    ("las calles", "f", "p", "calle"), ("la calle", "f", "s", "calle"),
    ("los semáforos", "m", "p", "calle"), ("cuatro kilómetros", "m", "p", "calle"),
    ("un lugar muy poblado", "m", "s", "calle"), ("cualquier descuido", "m", "s", "calle"),
    ("las aplicaciones", "f", "p", "app"), ("la aplicación", "f", "s", "app"),
    ("el GPS", "m", "s", "app"), ("las altas demandas", "f", "p", "app"),
    ("el compañero", "m", "s", "compas"), ("mis compañeros", "m", "p", "compas"),
    ("una hermandad", "f", "s", "compas"), ("mi círculo", "m", "s", "compas"),
    ("la xenofobia", "f", "s", "mirada"), ("los clientes", "m", "p", "mirada"),
    ("las personas territoriales", "f", "p", "mirada"), ("la gente", "f", "s", "mirada"),
    ("un pedido", "m", "s", "plata"), ("los pedidos", "m", "p", "plata"),
    ("un sueldo mínimo", "m", "s", "plata"), ("el dinero", "m", "s", "plata"),
    ("más lucas", "f", "p", "plata"), ("sus luquitas", "f", "p", "plata"),
    ("las propinas", "f", "p", "plata"), ("30 viajes", "m", "p", "plata"),
    ("20 viajecitos", "m", "p", "plata"), ("30 mil", "m", "p", "plata"),
    ("los pollos", "m", "p", "plata"), ("las papas", "f", "p", "plata"),
    ("mi casa", "f", "s", "lejos"), ("mi país", "m", "s", "lejos"),
    ("la familia", "f", "s", "lejos"), ("las metas", "f", "p", "lejos"),
    ("los míos", "m", "p", "lejos"),
    ("la paciencia", "f", "s", "cuerpo"), ("el miedo", "m", "s", "cuerpo"),
    ("el tiempo", "m", "s", "tiempo"), ("los feriados", "m", "p", "tiempo"),
    ("los domingos", "m", "p", "tiempo"), ("la mañana", "f", "s", "tiempo"),
]
LUGARES = ["Matta", "Estación Central", "Venezuela", "Santiago", "la calle",
           "mi casa", "mi país", "cualquier lado", "un lugar muy poblado"]
MOMENTOS = ["a las 8 o 9", "una vez al mes", "día a día", "todos los días",
            "a la mañana", "los domingos"]
DURACIONES = ["12 horas", "de 12 a 12", "todos los días", "día a día"]
# sin artículo, para "mucha, mucha, mucha ___"
ABSTRACTOS = ["paciencia", "xenofobia", "calle", "hermandad", "familia", "gente"]
TIEMPOS = ["15 minutos", "12 horas", "de 12 a 12", "todos los días", "cuatro años",
           "una vez al mes", "una semana", "a las 8 o 9", "desde cero", "día a día"]

# Moldes: (frase con huecos, tema de origen)
MOLDES = [
    "yo sé que no puedo dejar {C} en cualquier lado",
    "Hay gente que se consume {C}",
    "apagamos {C} y fuimos a ayudar al compañero",
    "{C:fs} se la llevaron y la fuimos a recuperar",
    "uno trabaja con {C}",
    "de {L} extraño {C}",
    "estaba por {L} entregando {C@plata} y sentí xenofobia",
    "uno va conociendo {C}",
    "{C:p} te dejan {T} esperando",
    "uno extraña a {C}",
    "no le tengo miedo a {C}",
    "Aquí hay que tener {C}",
    "esperan que uno vuelva con {C}",
    "a veces {C} nos [ayuda|ayudan]",
    "Mi círculo [es|son] {C}",
    "Gracias a Dios tenía {C}",
    "{C} te [va|van] escalando",
    "{C} nos [exige|exigen] trabajar {D}",
    "los días que llueven {C} se [pone mejor|ponen mejores]",
    "lo mandan a uno para {L}",
    "trabajé amarrando {C}, horneando {C}",
    "tenemos como quien dice {C}",
    "Hasta que no termine de hacer {C@plata} no me voy para mi casa",
    "salgo a la mañana y a las 8 o 9 estoy volviendo a {L}",
    "yo me la paso {M} en {L}",
    "cualquier descuido, me pueden robar {C}",
    "uno va a buscar {C}, lo ven feo, lo ven extraño",
    "Nosotros en una semana nos hacemos {C}",
    "es mi trabajo, no le tengo miedo a {C}",
    "allá en {L} la gente es más bondadosa",
    "aquí cada quien piensa en {C}",
    "todos nos apagamos {M}",
    "si me siento enfermo, que {C} me [ayude|ayuden] a levantarme",
    "uno trabaja {D} con {C}",
    "{C} como que [alcanzaba|alcanzaban] más",
    "hace cuatro años {C} como que [alcanzaba|alcanzaban] más",
    "tú vas conociendo {C} y hay más lucas",
    "los que se mojaban se ganaban {C}",
    "De repartidor hay que tener mucha, mucha, mucha {A}",
    "Aquí hay que tener mucha, mucha {A}",
]

# Cláusulas breves de las entrevistas (para uniones de dos tiempos)
BREVES = [
    "todos nos apagamos", "me pueden robar", "estamos desde cero", "Me dijo veneco",
    "lo ven feo", "lo ven extraño", "Mucha xenofobia", "Santiago no me gusta mucho",
    "es mi trabajo", "uno trabaja con el tiempo", "uno extraña a la familia",
    "20 viajecitos diarios", "llegué a Estación Central", "al menos paro una vez al mes",
    "salgo a la mañana", "de mi país extraño todo", "cualquier descuido",
    "todos los míos desde cero", "Todos no podemos ser malos", "te paran por trabajar",
    "uno va conociendo las calles", "a veces lo que provoca es llorar",
    "hay personas que son territoriales", "tenemos como quien dice una hermandad",
    "aquí cada quien piensa en sí mismo", "Gracias a Dios tenía GPS",
]

_HUECO = re.compile(r"\{(C|L|T|D|A|M)(?::(fs|p|s))?(?:@(\w+))?\}")
_CONCORD = re.compile(r"\[([^|\]]+)\|([^\]]+)\]")


def _contraer(t):
    t = re.sub(r"\ba el\b", "al", t)
    t = re.sub(r"\bde el\b", "del", t)
    return t


_PROPIOS = ("GPS", "Matta", "Estación", "Venezuela", "Santiago", "Dios", "Me dijo")

def _minus(t):
    return t if t.startswith(_PROPIOS) else t[:1].lower() + t[1:]


def _mayus(t):
    return t[:1].upper() + t[1:] if t else t


def llenar(molde, rng, forzar=None, evitar=()):
    """Llena los huecos. `forzar`: una cosa (texto) que debe entrar en el primer
    hueco {C} compatible. Devuelve (frase, [cosas usadas])."""
    usadas, primera = [], [None]
    # no meter en el molde una cosa que ya nombra ("al compañero" → no "el compañero")
    evitar = tuple(evitar) + tuple(c[0] for c in COSAS
                                   if c[0].split()[-1].lower() in
                                   [w.strip(",.;:") for w in molde.lower().split()])

    def cosa(restr, tema=None):
        pool = [c for c in COSAS if c[0] not in evitar and c[0] not in usadas]
        frescas = [c for c in pool if c[0] not in _COSAS_RECIENTES]
        if frescas and not forzar:
            pool = frescas
        if tema:
            pool = [c for c in pool if c[3] == tema]
        if restr == "fs":
            pool = [c for c in pool if c[1] == "f" and c[2] == "s"]
        elif restr in ("p", "s"):
            pool = [c for c in pool if c[2] == restr]
        if forzar and not usadas:
            f = [c for c in pool if c[0] == forzar]
            if f:
                return f[0]
        return rng.choice(pool)

    def rep(m):
        tipo, restr, tema = m.group(1), m.group(2), m.group(3)
        if tipo == "C":
            c = cosa(restr, tema)
            usadas.append(c[0])
            _COSAS_RECIENTES.append(c[0])
            if primera[0] is None:
                primera[0] = c
            return c[0]
        if tipo == "L":
            return rng.choice([l for l in LUGARES if l not in evitar])
        if tipo == "M":
            return rng.choice(MOMENTOS)
        if tipo == "D":
            return rng.choice(DURACIONES)
        if tipo == "A":
            return rng.choice(ABSTRACTOS)
        return rng.choice(TIEMPOS)

    t = _HUECO.sub(rep, molde)
    num = primera[0][2] if primera[0] else "s"
    t = _CONCORD.sub(lambda m: m.group(1) if num == "s" else m.group(2), t)
    t = _contraer(t)
    # el molde empieza con la cosa → mayúscula como en el original solo si lo era
    return t, usadas


# ------------------------------------------------------------
# REPARTO (28/11, versión Santiago 2026). Con el texto actual (40 moldes, 43
# cosas) en 3 meses cada molde saldría ~290 veces y algunas líneas >100 veces.
# Como el material es acotado, en vez de sumar variedad real se REPARTE mejor:
#  · un molde no vuelve hasta pasados MEMORIA_MOLDES usos de otros moldes
#  · una cosa no vuelve hasta pasadas MEMORIA_COSAS líneas
#  · la memoria se guarda en disco (sobrevive al reinicio diario)
# En versiones futuras con más texto base estas memorias se pueden achicar.
# Ver docs/NOTAS_VERSION_SANTIAGO_2026.md.
# ------------------------------------------------------------
from collections import deque
import json, os
MEMORIA_MOLDES = 28           # de 40: casi una vuelta completa antes de repetir
MEMORIA_COSAS = 18
_ULTIMOS = deque(maxlen=MEMORIA_MOLDES)
_COSAS_RECIENTES = deque(maxlen=MEMORIA_COSAS)


def cargar_memoria(ruta):
    try:
        with open(ruta) as f:
            d = json.load(f)
        _ULTIMOS.extend(d.get("moldes", [])[-MEMORIA_MOLDES:])
        _COSAS_RECIENTES.extend(d.get("cosas", [])[-MEMORIA_COSAS:])
        return d
    except (OSError, ValueError):
        return {}


def guardar_memoria(ruta, extra=None):
    d = {"moldes": list(_ULTIMOS), "cosas": list(_COSAS_RECIENTES)}
    d.update(extra or {})
    tmp = ruta + ".tmp"
    try:
        with open(tmp, "w") as f:
            json.dump(d, f, ensure_ascii=False)
            f.flush(); os.fsync(f.fileno())
        os.replace(tmp, ruta)
    except OSError:
        pass


def generar(rng, max_bytes=72, forzar=None, tipo=None):
    """Una línea nueva. tipo: 'MOLDE' (un molde lleno) o 'UNION' (molde breve +
    cláusula breve). Devuelve (texto, tipo, cosas)."""
    for _ in range(40):
        tp = tipo or ("MOLDE" if rng.random() < 0.7 else "UNION")
        if tp == "MOLDE":
            ops = [x for x in (MOLDES if not forzar else [x for x in MOLDES if "{C" in x])
                   if x not in _ULTIMOS] or MOLDES
            m = rng.choice(ops)
            _ULTIMOS.append(m)
            t, us = llenar(m, rng, forzar)
        else:
            cortos = [x for x in MOLDES if len(x.split()) <= 8]
            m = rng.choice([x for x in cortos if x not in _ULTIMOS] or cortos)
            _ULTIMOS.append(m)
            a, us = llenar(m, rng, forzar)
            llenas = {w.strip(",").lower() for w in a.split() if len(w.strip(",")) >= 4}
            sin_eco = [x for x in BREVES if x.lower() not in a.lower()
                       and not (llenas & {w.strip(",").lower() for w in x.split()})]
            b = rng.choice(sin_eco or BREVES)
            if rng.random() < 0.5:
                t = f"{a}, {_minus(b)}"
            else:
                t = f"{b}, {_minus(a)}"
        t = re.sub(r"\s+", " ", t).strip()
        if len(t.encode()) <= max_bytes:
            return t, tp, us
    return t, tp, us


def cosas_en(texto):
    tl = texto.lower()
    return [c[0] for c in COSAS if c[0].lower() in tl]


def tema_de(cosa):
    return next((c[3] for c in COSAS if c[0] == cosa), None)
