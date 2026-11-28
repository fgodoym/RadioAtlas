# Mismas estrofas "normales" con distintas alineaciones → alin/<propuesta>_<n>.png
import os, sys, random
sys.argv = ["x"]
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import metodo_berenguer_v2 as mb
T = mb; A = mb.ANCHO
EST = [
    ("Aquí hay que tener mucha, mucha paciencia", ("una hermandad nos exige trabajar día a día", None, "NUEVO"),
     (T.transformacion_0_tension, T.transformacion_3_escalada)),
    ("de mi casa extraño el tiempo", ("si me siento enfermo, que el tiempo me ayude a levantarme", "tiemp", "HILO"),
     (T.transformacion_4_colapso, T.transformacion_0_tension)),
    ("uno va conociendo el miedo", ("el miedo como que alcanzaba más", "miedo", "HILO"),
     (T.transformacion_3_escalada, T.transformacion_4_colapso)),
]
eje = int(A * 0.52)
PROP = {
    "izq": ({"modo": "izq"}, {"modo": "izq"}),
    "der": ({"modo": "der"}, {"modo": "der"}),
    "centro": ({"modo": "centro"}, {"modo": "centro"}),
    "dialogo": ({"modo": "izq"}, {"modo": "der"}),
    "eje": ({"modo": "hasta_eje", "eje": eje}, {"modo": "desde_eje", "eje": eje}),
    "aire": ({"modo": "aire"}, {"modo": "aire"}),
    "tab": ({"modo": "tab"}, {"modo": "tab"}),
    "islas": ({"modo": "isla", "x": mb.MARGEN, "w": int(A * 0.55)},
              {"modo": "isla", "x": int(A * 0.40), "w": int(A * 0.55)}),
}
os.makedirs("alin", exist_ok=True)
for k, al in PROP.items():
    for n, (txt, eco, formas) in enumerate(EST):
        img, _ = mb.generar_estrofa(txt, [], {}, rng=random.Random(3 + n), eco_fijo=eco,
                                    formas=formas, resonancia=False, alineaciones=al)
        img.save(f"alin/{k}_{n}.png")
print("ok")

# --- espacios: mismas estrofas, alineación izquierda
ESP = {
    "esp_actual": {"interlinea": 8, "respira": False, "distancia": 34},
    "esp_respira": {"interlinea": 8, "respira": True, "pausa": 30, "distancia": 34},
    "esp_abierto": {"interlinea": 34, "respira": False, "distancia": 50},
    "esp_vinculo": None,   # se arma por estrofa: hilo cerca, sin vínculo lejos
}
for k, e in ESP.items():
    for n, (txt, eco, formas) in enumerate(EST):
        if e is None:
            e2 = {"interlinea": 8, "distancia": 14 if eco[2] == "HILO" else 110}
        else:
            e2 = e
        img, _ = mb.generar_estrofa(txt, [], {}, rng=random.Random(3 + n), eco_fijo=eco,
                                    formas=formas, resonancia=False,
                                    alineaciones=({"modo": "izq"}, {"modo": "izq"}), espacios=e2)
        img.save(f"alin/{k}_{n}.png")
print("ok espacios")
