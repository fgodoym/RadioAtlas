# Muestra las mismas estrofas en cada estilo tipográfico → estilos/<estilo>_<n>.png
import os, sys, random
sys.argv = ["x"]
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import metodo_berenguer_v2 as mb
T = mb
ESTROFAS = [
    ("de mi país extraño el GPS", ("si me siento enfermo, que el GPS me ayude a levantarme", "gps", "HILO"),
     (T.transformacion_0_tension, T.transformacion_1_fragmentacion), True),
    ("trabajé amarrando las papas, horneando la xenofobia", ("uno va conociendo la xenofobia", "xenof", "HILO"),
     (T.transformacion_3_escalada, T.transformacion_7_cascada_diagonal), False),
    ("Mi círculo es el miedo", ("es mi trabajo, no le tengo miedo a nada", "miedo", "PUENTE"),
     (T.transformacion_2_vertical, T.transformacion_4_colapso), False),
    ("salgo a la mañana y a las 8 o 9 estoy volviendo a cualquier lado",
     ("yo sé que no puedo dejar mi país en cualquier lado", None, "NUEVO"),
     (T.transformacion_1_fragmentacion, T.transformacion_0_tension), False),
]
os.makedirs("estilos", exist_ok=True)
for est in list(mb.ESTILOS) + ["dejavu"]:
    mb.ESTILO = est
    for n, (txt, eco, formas, res) in enumerate(ESTROFAS):
        img, _ = mb.generar_estrofa(txt, [], {}, rng=random.Random(7 + n), eco_fijo=eco,
                                    formas=formas, resonancia=res)
        img.save(f"estilos/{est}_{n}.png")
print("ok")
