"""
28/11 — ESTROFA: cada tira es una estrofa breve, no una frase repetida.

  1. LLAMADA  — el texto recibido por radio, una sola vez, completo y legible.
  2. ECO      — un verso tomado de las mismas entrevistas (frases.txt), nunca
                inventado: una frase entera o una de sus cláusulas (lo que hay
                entre comas, o a cada lado de una "y").
  3. RESONANCIA (a veces) — solo la palabra que une llamada y eco, en escalera.

Cómo se elige el eco (enlace, como en el renga japonés: cada verso se engancha
del anterior por una sola cosa compartida):
  · PUENTE: comparte exactamente UNA palabra con carga con la llamada (misma
    raíz: trabajo/trabajar, calle/calles). Esa palabra se marca en negrita en
    ambos versos — el ojo ve el hilo.
  · TEMA: si no hay puente, un verso del mismo campo de las entrevistas (la
    calle, el tiempo, la plata, la mirada de los otros, los compañeros, lo que
    quedó lejos, el cuerpo, la aplicación) que no repita ninguna palabra.
  · El eco nunca está contenido en la llamada (no repite lo ya dicho) y no se
    usa de nuevo hasta pasadas ~30 tiras.
"""
import re
import unicodedata

VACIAS = set("""a al algo allá aquí así cada como con cuando de del desde donde el
ella ellos en entre era es esa ese eso esta este esto estos estoy fue ha hay
la las le les lo los me mi mis muy más nada ni no nos o para pero por qué que
se si sí sin son su sus te tiene tu tú un una uno unos y ya yo
veces mucha mucho todos todo tengo tener hacer hace están estar estamos va van vas
dijo dice pueden podemos tenía quien cualquier""".split())

# Campos de las entrevistas (raíces de 5 letras sin tildes)
TEMAS = {
    "calle": "bicic calle semaf matta estac centr lugar pobla kilom lado conoc lluev mojab",
    "tiempo": "tiempo minut horas lunes feria domin seman termi mañan diari dias",
    "plata": "lucas luca luqui sueld minim diner ganan propi pagan viaje pedid alcan recol entre",
    "mirada": "xenof venec feo extra afuer terri manda paran esper clien discu",
    "compañeros": "compa herma circu ayuda apaga malos recup",
    "lejos": "venez pais famil cero metas casa volvi vuelv vino bonda santi",
    "cuerpo": "pacie enfer llora fuert emoci fosfo miedo levan dios",
    "aplicacion": "aplic gps escal exige",
}
_TEMA_DE = {r: t for t, rs in TEMAS.items() for r in rs.split()}


def _limpia(p):
    return re.sub(r"[^\wáéíóúñü]", "", p.lower())


def raiz(p):
    w = _limpia(p)
    if len(w) < 3 or w in VACIAS or w.isdigit():
        return None
    w = unicodedata.normalize("NFD", w).encode("ascii", "ignore").decode()
    return w[:5]


def raices(texto):
    return {r for r in (raiz(p) for p in texto.split()) if r}


def temas(texto):
    return {_TEMA_DE[r] for r in raices(texto) if r in _TEMA_DE}


def _bigramas(texto):
    w = [_limpia(p) for p in texto.split()]
    w = [x for x in w if x]
    return {(a, b) for a, b in zip(w, w[1:])}


def unidades(frases):
    """Versos disponibles para el eco: frases enteras y sus cláusulas."""
    us = []
    for f in frases:
        f = f.strip().rstrip(".")
        if not f:
            continue
        us.append(f)
        partes = [p.strip() for p in f.split(",") if p.strip()]
        if len(partes) > 1 and all(len(p.split()) >= 2 for p in partes):
            us += partes
        for p in partes:
            m = p.split(" y ")
            if len(m) == 2 and all(len(x.split()) >= 3 for x in m):
                us += m
    vistos, salida = set(), []
    for u in us:
        k = u.lower()
        if k not in vistos:
            vistos.add(k)
            salida.append(u)
    return salida


def elegir_eco(texto, frases, recientes, rng, puentes_recientes=None):
    """Devuelve (eco, raiz_puente o None, modo)."""
    us = unidades(frases)
    tl = " ".join(texto.lower().split())
    ra = raices(texto)
    cand = [u for u in us
            if u.lower() not in tl and tl not in u.lower()
            and u.lower() not in recientes and len(u.split()) >= 2]
    # nada de ecos que empiecen igual o repitan un tramo: ningún par de palabras
    # seguidas en común con la llamada ("tú vas conociendo..." / "tú vas...")
    bt = _bigramas(texto)
    cand = [u for u in cand if not (_bigramas(u) & bt)]
    if not cand:
        cand = [u for u in us if u.lower() not in tl] or us
    # versos breves pesan más: el eco responde, no compite con la llamada
    peso = lambda u: 3 if len(u.split()) <= 6 else (2 if len(u.split()) <= 9 else 1)

    def sortear(lista):
        bolsa = [u for u in lista for _ in range(peso(u))]
        return rng.choice(bolsa)

    # puente: una sola palabra en común, de al menos 4 letras, y que no sea la
    # misma palabra puente de las últimas tiras (si no, "trabajo" lo une todo)
    usados = set(puentes_recientes or [])
    puente = [u for u in cand if len(ra & raices(u)) == 1
              and len(next(iter(ra & raices(u)))) >= 4
              and next(iter(ra & raices(u))) not in usados]
    if puente and rng.random() < 0.8:
        u = sortear(puente)
        return u, next(iter(ra & raices(u))), "PUENTE"
    ta = temas(texto)
    tema = [u for u in cand if temas(u) & ta and not (raices(u) & ra)]
    if tema:
        return sortear(tema), None, "TEMA"
    libres = [u for u in cand if not (raices(u) & ra)] or cand
    return sortear(libres), None, "LIBRE"


def eco_poetico(texto, frases, recientes, rng, puentes_recientes=None, cosa_previa=None):
    """28/11 (2): el eco es una línea NUEVA de la gramática de las entrevistas
    (poetica.py). Si la llamada nombra una cosa (la bicicleta, el GPS, mi país…),
    esa cosa pasa al eco dentro de otro molde — el hilo se ve y el sentido se
    desplaza. 20 % de las veces el eco es un verso tal cual de las entrevistas.
    Devuelve (eco, raiz_puente o None, modo)."""
    import poetica
    if rng.random() < 0.2:
        return elegir_eco(texto, frases, recientes, rng, puentes_recientes)
    bt = _bigramas(texto)
    cosas = [c for c in poetica.cosas_en(texto)
             if raiz(c.split()[-1]) not in (puentes_recientes or [])]
    # 28/11: si lo recibido no nombra ninguna cosa, a veces el eco recoge la
    # cosa de la tira anterior: el hilo sigue por el rollo
    if not cosas and cosa_previa and rng.random() < 0.6:
        cosas = [cosa_previa]
    for _ in range(25):
        forzar = rng.choice(cosas) if cosas else None
        eco, _, usadas = poetica.generar(rng, forzar=forzar, tipo="MOLDE")
        if eco.lower() in recientes:
            continue
        # sin tramos en común con la llamada, salvo la cosa que viaja
        hilo = _bigramas(forzar) if forzar and forzar in usadas else set()
        if (_bigramas(eco) & bt) - hilo:
            continue
        if forzar and forzar in usadas:
            return eco, raiz(forzar.split()[-1]), ("HILO" if forzar.lower() in texto.lower() else "HILO_PREVIO")
        return eco, None, "NUEVO"
    return elegir_eco(texto, frases, recientes, rng, puentes_recientes)
