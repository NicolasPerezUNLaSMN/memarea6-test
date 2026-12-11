"""Formato de referencia con avisos: boletines del 02/12/2026 00 UTC (tests/ejemplos/modelo_*_020000).

Complementa a test_modelo_301200.py (12 UTC, sin avisos en el NAVTEX). Fija lo
que cambia en una corrida de 00 con avisos y lo que lee el programa que transmite:
- encabezado «WWST0n SABM 020000» y fecha «2-12-2026, 00:00 UTC.» / «2026-12-2, …»
  / «DECEMBER 02, 00:00UTC » (antes la corrida de 00 salía «012359 / 23:59»);
- avisos del más nuevo al más viejo en WWST01/02 y al revés en el NAVTEX;
- NAVTEX con avisos: un renglón en blanco, «GALE WARNING: » (con espacio), los
  avisos y tres renglones en blanco antes de «GENERAL SINOPSIS:»;
- sinopsis con segundo frente («ASOCIADO CON …»), «ONDA FRONTAL» y gradiente
  ubicado por zonas, leída con el intérprete desde el mismo texto emitido.
El pronóstico por zonas ya está cubierto por los otros modelos; acá se compara
todo menos esos renglones. Son finales (ya revisados): mandan sobre el espaciado
pedido el 01/12, que se sacó.
"""

from pathlib import Path

from core import catalogo, modelo, reglas, render

CAT = catalogo.cargar()
EJ = Path(__file__).parent / "ejemplos"


# Única diferencia de contenido a propósito: el emitido del 02/12 dice «PROVOCARÁ» y el
# del 30/11 «PROVOCARA»; queda sin tilde (todo el boletín va sin tildes, salvo la Ñ).
CORRECCIONES = [
    ("PROVOCARÁ", "PROVOCARA"),
    # Pedido del 04/12/2026: el encabezado dice que las olas también las da el SHN.
    (
        "INFORMACION DE HIELOS MARINOS Y TEMPANOS SUMINISTRADA POR EL SHN,",
        "INFORMACION DE OLAS, HIELOS MARINOS Y TEMPANOS SUMINISTRADA POR EL SHN,",
    ),
    ("SEA ICE AND ICEBERGS ISSUED BY SHN", "WAVES, SEA ICE AND ICEBERGS ISSUED BY SHN"),
]


def modelo_ref(n):
    txt = (EJ / f"modelo_WWST0{n}_020000.txt").read_text(encoding="utf-8")
    for viejo, nuevo in CORRECCIONES:
        txt = txt.replace(viejo, nuevo)
    return txt


def aviso(n, verbo, dir, zonas, desde=""):
    a = modelo.nuevo_aviso()
    a.update(
        numero=n,
        causa="GRADIENTE",
        detalle="MOV NE",
        verbo=verbo,
        fuerza="8",
        dir=dir,
        rafagas=True,
        zonas=zonas,
        desde=desde,
        navtex=True,
    )
    return a


def sinopsis_del_modelo():
    """La sinopsis del WWST01 emitido, pasada por el intérprete (como si la escribiera el pronosticador)."""
    L = modelo_ref(1).split("\n")
    ini = L.index("2 PARTE SINOPSIS GENERAL A LAS 21:00UTC") + 1
    lineas = [reglas.normalizar(l) for l in L[ini : ini + 4]]
    dudas, al = [], reglas._alias(CAT)
    ss = reglas.sinopsis(lineas, dudas, sorted(al["costeras"] + al["oceanicas"], key=lambda x: -len(x[0])))
    assert dudas == []
    out = []
    for i, s in enumerate(ss):
        sis = modelo.nuevo_sistema()
        sis.update(s, navtex=i in (1, 3))  # en el NAVTEX van la depresión de 985 y el gradiente
        out.append(sis)
    return out


def boletin_020000():
    b = modelo.nuevo_boletin(CAT)
    b.update(
        fecha="2026-12-02",
        corrida="00",
        hielos="",
        sinopsis=sinopsis_del_modelo(),
        avisos=[
            aviso("494", "presente", "SECTOR S", ["valdes"]),
            aviso("495", "presente", "SW", ["findm", "drake"]),
            aviso("496", "futuro", "SECTOR S", ["uruguay", "mdp", "bblanca", "norte", "coeste"], "02/0000"),
        ],
    )
    return b


def sin_pronostico(txt, desde, hasta):
    """El texto sin los renglones del pronóstico por zonas (entre `desde` y `hasta`)."""
    L = txt.split("\n")
    i = next(k for k, l in enumerate(L) if l.startswith(desde)) + 1
    j = next(k for k, l in enumerate(L) if l.startswith(hasta))
    return L[:i] + L[j:]


def test_wwst01_y_wwst02_salvo_pronostico():
    b = boletin_020000()
    for n, lang, desde in ((1, "es", "3 PARTE"), (2, "en", "PART 3")):
        out = render.generar(CAT, b, lang)
        assert sin_pronostico(out, desde, "-----") == sin_pronostico(modelo_ref(n), desde, "-----")


def test_wwst03_salvo_estaciones():
    out = render.generar_navtex(CAT, boletin_020000())
    ref = modelo_ref(3)
    assert sin_pronostico(out, "NAVTEX STATIONS FCST:", "-----") == sin_pronostico(
        ref, "NAVTEX STATIONS FCST:", "-----"
    )
    assert out.split("\n")[2] == "DECEMBER 02, 00:00UTC " and out.split("\n")[8] == "GALE WARNING: "


def test_nombres_de_archivo_de_la_corrida_de_00():
    assert render.nombre_archivos(boletin_020000())["navtex"] == "WWST03_SABM_020000.txt"
