# Radio Atlas: Supervivencia y Cartografía — notas de versión

CNAC Cerrillos, Santiago, diciembre 2026 – marzo 2027. Texto base: frases de
entrevistas a repartidores de Uber Eats en Santiago (`frases.txt`, 52 frases).

Este documento explica las decisiones de esta versión para que las próximas
versiones del Radio Atlas (otros textos, otras salas) sepan qué se hizo, por qué
y qué conviene cambiar.

## 1. Qué se transmite (emisor)

`emisor/transmisor_fsk_v2.py` + `poetica.py` (misma copia en receptor/).

- 25 % frase original del texto base (en orden, una tras otra).
- 75 % línea nueva hecha con la **gramática con huecos** (`poetica.py`):
  - **MOLDES**: frases de las entrevistas con huecos donde iba una cosa, un
    lugar o un tiempo. La sintaxis es la del habla real, por eso se lee.
  - **COSAS / LUGARES / TIEMPOS**: lo que entra en los huecos, todo dicho en
    otras entrevistas ("no puedo dejar *mi país* en cualquier lado").
  - Lo único que no viene del texto: concordancia (se/la, ayuda/ayudan) y
    uniones mínimas (coma, "y", al/del).
  - ~70 % MOLDE (un molde lleno), ~30 % UNION (molde breve + cláusula breve).
- Antes (descartado): empalmes automáticos por palabra puente o por cláusulas
  ("Hay gente es más bondadosa") — a veces sin sentido; después una lista de
  montajes curados a mano (`recombinaciones.txt`, queda como respaldo si falta
  poetica.py) — demasiado literal.

**Si cambia el texto base hay que rehacer las tablas de `poetica.py`**: cada
frase nueva es un molde posible; sus sustantivos, lugares y tiempos van a las
listas. Hoy se hace a mano (≈1 h para 50–100 frases).

## 2. Qué se imprime (receptor)

`receptor/receptor_fsk_v2.py` → `metodo_berenguer_v2.generar_estrofa()` +
`estrofa.py`.

Cada tira es una **estrofa**:

1. **Llamada** — lo recibido por radio, una sola vez, completo (antes se repetía
   4–5 veces con distintas formas y las frases largas se cortaban en el borde).
2. **Eco** — 80 % una línea nueva de la misma gramática por la que **viaja una
   cosa** nombrada en la llamada (enlace tipo renga, "HILO"); si la llamada no
   nombra nada, a veces recoge la cosa de la tira anterior ("HILO_PREVIO").
   20 % un verso tal cual de las entrevistas (enlazado por palabra o tema).
3. **Resonancia** (20 %) — la palabra que viaja, sola, en escalera de letras.

Formas usadas (todas mantienen la frase entera y en orden): tensión (una
palabra grande), fragmentación (cortes donde se respira), columnas verticales,
escalada, colapso, cascada diagonal, escalera (resonancia). Fuera: mesóstico y
palabras dispersas (sacaban palabras sueltas sin sentido) y el pliegue (texto
boca abajo).

## 3. Tipografía (estilo "ticket", elegido por el usuario)

Fuentes OFL en `receptor/fonts/` (licencias incluidas). Estilos en
`metodo_berenguer_v2.ESTILOS` (variable `RADIOATLAS_ESTILO` para probar otros):

- llamada: IBM Plex Mono (la boleta / el mensaje de máquina)
- eco: EB Garamond (la voz)
- cosa que viaja: EB Garamond cursiva
- columnas y escalera: IBM Plex Mono

Sin negrita falsa (antes se dibujaba 3 veces corrida 1 px). Líneas alineadas por
línea base (antes por arriba: parecía una escalerita). Otros estilos probados y
disponibles: "voz" (Plex Sans), "entrevista" (Plex Serif + Sans + Mono),
"transcripcion" (Courier Prime).

Pendiente: comprobar en la impresora térmica real los trazos finos de Garamond.

## 4. El rollo como flujo

`planificar_flujo()` decide alineación y espacios mirando el rollo entero
(estado en `estado_poema.json`):

- **Ruta**: la posición del texto deriva por el papel de tira en tira (paso
  gaussiano, 15 % "giro" brusco). Las alineaciones siguen la ruta: izquierda,
  derecha, diálogo (llamada izq / eco der), eje (una voz termina en una vertical
  y la otra parte de ella), islas, columnas de boleta.
- **Respiración**: cada 3 a 5 estrofas una con aire (papel en blanco antes,
  interlineado abierto, pausa después de cada coma).
- **Interlineado**: solo junto o abierto (el "normal" se sacó a pedido).
- **Distancia llamada–eco según el vínculo**: con hilo, cerca; sin vínculo, lejos.
- Se probó y se **sacó a pedido** un efecto de "hora punta" (apretar el rollo en
  horas de almuerzo).

Papel: ~9 cm por tira en promedio → ~15 m por día (162 tiras, 10:00–18:30).

## 5. Variedad y reparto (importante para próximas versiones)

Medido con `analisis/` (simulación del emisor), antes del ajuste de reparto:

| | 1 día (162 envíos) | 3 meses (~14.600) |
|---|---|---|
| líneas distintas | 96 % | 32 % |
| veces que sale cada molde | ~3 | ~290 |
| frase más repetida | 3 | >100 |

Con 40 moldes y 43 cosas el material **se agota en una exposición de 3 meses**:
para quien ve un tramo no se nota, pero el archivo completo (publicación) muestra
los mismos esqueletos cientos de veces.

**Ajuste hecho en esta versión (28/11): repartir mejor, no agregar variedad.**

- un molde no vuelve hasta pasados 28 usos de otros (`MEMORIA_MOLDES`)
- una cosa no vuelve hasta pasadas 18 líneas (`MEMORIA_COSAS`)
- el emisor no repite una línea exacta en ~300 envíos (~2 días); el receptor no
  repite un eco en 100 tiras
- esa memoria se guarda en disco (`memoria_poetica.json` en el emisor, dentro de
  `estado_poema.json` en el receptor), así sobrevive al reinicio diario

Resultado: 1 día 99 % distintas (2 repeticiones); 3 meses 35 %. Mejora poco
porque el límite es el material: moldes con pocas opciones (p. ej. 9 lugares)
repiten líneas exactas sí o sí.

**Para la próxima versión**: agrandar el texto base, sobre todo en **formas de
decir** (cada forma = un molde): apuntar a 100–120 moldes (≈1 aparición por día).
Recomendaciones para el texto:

1. frases con cosas concretas y nombradas (objetos, lugares con nombre, cifras,
   herramientas, comida, partes del cuerpo) — son las que viajan;
2. variedad de formas: preguntas, órdenes, recuerdos en pasado, condicionales,
   descripciones sin verbo;
3. variedad de sentidos y escalas (sonido, olor, temperatura, hora, distancia,
   precio), cruzando lo íntimo con lo concreto del oficio;
4. muchas frases cortas (3–7 palabras);
5. preferir la frase rara, la que solo diría esa persona, a la que resume una
   idea general; sacar clichés y repeticiones de una misma idea.

Otra opción: que el texto crezca durante la exposición (agregar una capa de
material cada 2–3 semanas); el rollo cambiaría con el tiempo.

## 6. Simular sin las Pi

```
analisis/simular_local.sh [frases.txt]          # 100 tiras → ~/radioatlas_fsk/sim_local/
SIM_INICIO=11:30 analisis/simular_local.sh      # hora de inicio simulada
RADIOATLAS_ESTILO=voz analisis/simular_local.sh # otro estilo tipográfico
analisis/comparar_estilos.py / comparar_alineaciones.py
```

Necesita un entorno con Pillow, numpy y scipy (`~/radioatlas_fsk/entorno_sim`).
Las estrofas del simulador usan semilla fija (comparables entre corridas).
