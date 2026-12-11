"""Formato de referencia: boletines del 30/11/2026 12 UTC (tests/ejemplos/modelo_*).

Los va a leer otro programa para transmitirlos, así que encabezados, renglones
en blanco, separadores, espacios y nombres de zonas tienen que ser idénticos.
Sin ninguna diferencia de vocabulario ni de formato (el espaciado pedido el
01/12/2026 se sacó: los modelos finales del 02/12 no lo tienen).
"""

from pathlib import Path

from ayudas import COND, RESTO, SZ, C, F, V, W, hielos_al_final
from core import catalogo, modelo, render

CAT = catalogo.cargar()
EJ = Path(__file__).parent / "ejemplos"

HIELOS = (
    "\n".join(l for l in (EJ / "modelo_WWST01_301200.txt").read_text(encoding="utf-8").split("\n")[13:41])
    + "\n"
    + "\n".join((EJ / "modelo_WWST02_301200.txt").read_text(encoding="utf-8").split("\n")[14:42])
)


def modelo_ref(nombre):
    # Pedido del 04/12/2026: el encabezado dice que las olas también las da el SHN.
    # Pedido del 10/12/2026: los hielos van después de los sistemas de la parte 2.
    return hielos_al_final(
        (EJ / nombre)
        .read_text(encoding="utf-8")
        .replace(
            "INFORMACION DE HIELOS MARINOS Y TEMPANOS SUMINISTRADA POR EL SHN,",
            "INFORMACION DE OLAS, HIELOS MARINOS Y TEMPANOS SUMINISTRADA POR EL SHN,",
        )
        .replace("SEA ICE AND ICEBERGS ISSUED BY SHN", "WAVES, SEA ICE AND ICEBERGS ISSUED BY SHN")
    )


def sistema(tipo, pos, presion="", mov="", evol=(), ext_tipo="", ext_pos="", navtex=False):
    s = modelo.nuevo_sistema()
    s.update(
        tipo=tipo, pos=pos, presion=presion, mov=mov, evol=list(evol), ext_tipo=ext_tipo, ext_pos=ext_pos, navtex=navtex
    )
    return s


def boletin_301200():
    b = modelo.nuevo_boletin(CAT)
    a = modelo.nuevo_aviso()
    a.update(
        numero="494",
        causa="GRADIENTE",
        detalle="MOV E",
        verbo="futuro",
        fuerza="8",
        dir="SECTOR S",
        rafagas=True,
        zonas=["valdes", "sanjorge"],
        desde="01/0900",
    )
    b.update(
        fecha="2026-11-30",
        corrida="12",
        hielos=HIELOS,
        avisos=[a],
        sinopsis=[
            sistema("DEPRESION", "53S 36W", "998", "MOV E", ["WKN"], "CFNT", "53S 36W 45S 53W 39S 64W", navtex=True),
            sistema("ANTICICLON", "38S 40W", "1020", "MOV E", ["WKN"]),
            sistema("CUNA", "48S 70W 47S 64W 44S 59W", mov="MOV E", navtex=True),
        ],
    )
    tormentas = dict(cal="AISLADAS")
    viento_sur = W("SECTOR W", "4/6", "CON", cambios=[C("BACK", "SECTOR S", "6", "CON")])
    valdes = lambda h: W(
        "SECTOR E", "4", cambios=[C("BACK", "SECTOR N", "5/4", "CON"), C("BACK", "SECTOR S", "5/8", "CON", h)]
    )
    zonas = {
        "rdp_int": [
            SZ(
                W("SECTOR N", "3/4", cambios=[C("VEER", "SECTOR E", "3/5", "CON", tempo=True)]),
                [F("LLUVIAS", "TORMENTAS", mom="DURANTE_FINAL_PERIODO")],
                V("BUENA", "REGULAR"),
            )
        ],
        "uruguay": [
            SZ(W("SECTOR N", "4/5", "CON", cambios=[C("DECR", "", "4")]), [], V("BUENA", ocnl="REGULAR"), sin=True)
        ],
        "mdp": [
            SZ(W("SECTOR N", "4/3"), [F("SH", "LLUVIAS", cal="AISLADAS", mom="FINAL_PERIODO")], V("BUENA", "REGULAR"))
        ],
        "bblanca": [
            SZ(
                W("SECTOR N", "3", cambios=[C("BACK", "SECTOR S", "4"), C("BACK", "SECTOR E", "4/3")]),
                [F("LLUVIAS", "TORMENTAS", evol="MEJ_TEMP", **tormentas)],
                V("REGULAR", ocnl="BUENA"),
            )
        ],
        "valdes": [
            SZ(valdes("1/1200"), [F("LLUVIAS", "TORMENTAS", evol="MEJ_TEMP", **tormentas)], V("REGULAR", "MALA"))
        ],
        "sanjorge": [
            SZ(valdes("1/0900"), [F("LLUVIAS", "TORMENTAS", mom="DESDE_MADRUGADA", **tormentas)], V("REGULAR", "MALA"))
        ],
        "patsur": [SZ(viento_sur, [F("LLUVIAS")], V("REGULAR"))],
        "findm": [SZ(viento_sur, [F("LLUVIAS", mom="DESDE_NOCHE")], V("REGULAR"))],
        "malvinas": [SZ(viento_sur, [F("LLUVIAS", mom="DESDE_TARDE")], V("REGULAR"))],
        "norte": [
            SZ(
                W("SECTOR W", "3/5", "CON"),
                [F("LLUVIAS", cal="AISLADAS")],
                V("BUENA", ocnl="REGULAR"),
                div=COND(("E", "45W")),
            ),
            SZ(
                W("SECTOR N", "4", "CON"),
                [F("LLUVIAS", "TORMENTAS", mom="FINAL_PERIODO", **tormentas)],
                V("BUENA", ocnl="REGULAR"),
                div=RESTO,
            ),
        ],
        "cestre": [SZ(W("SECTOR W", "6/5", "CON"), [F("LLUVIAS", evol="MEJ_TEMP")], V("REGULAR"))],
        "coeste": [
            SZ(
                W("SECTOR N", "5/4", "CON", cambios=[C("BACK", "SECTOR W", "4/3")]),
                [F("LLUVIAS", "TORMENTAS", mom="DESDE_TARDE", **tormentas)],
                V("REGULAR"),
                div=COND(("N", "45"), ("E", "50W")),
            ),
            SZ(
                W("SECTOR N", "5/4", "CON", cambios=[C("BACK", "SECTOR S", "4/3")]),
                [F("LLUVIAS", "TORMENTAS", mom="DESDE_TARDE", **tormentas)],
                V("REGULAR"),
                div=COND(("S", "45"), ("E", "50W")),
            ),
            SZ(
                W("SECTOR W", "4", cambios=[C("BACK", "SECTOR S"), C("BACK", "SECTOR E", "3/4")]),
                [F("SH", "LLUVIAS", evol="MEJ_TEMP", **tormentas)],
                V("REGULAR"),
                div=COND(("N", "45"), ("W", "50W")),
            ),
            SZ(
                W("SECTOR S", "4/3", cambios=[C("VEER", "W", "3/4")]),
                [F("LLUVIAS", mom="FINAL_PERIODO")],
                V("BUENA", "REGULAR"),
                div=RESTO,
            ),
        ],
        "sudeste": [SZ(W("SECTOR W", "6", "CON"), [F("LLUVIAS", "AGUANIEVE", cal="AISLADAS")], V("REGULAR"))],
        "sudoeste": [
            SZ(
                W("SECTOR S", "4/3", cambios=[C("VEER", "SECTOR N", "4/6", "CON")]),
                [F("LLUVIAS", mom="DESDE_NOCHE")],
                V("BUENA"),
                div=COND(("N", "55S")),
            ),
            SZ(
                W("SECTOR W", "5/6", "CON", cambios=[C("VEER", "SECTOR N", "4", tempo=True)]),
                [F("LLUVIAS", "AGUANIEVE", mom="DESDE_NOCHE")],
                V("REGULAR", ocnl="MALA"),
                div=RESTO,
            ),
        ],
        "drake": [
            SZ(W("SECTOR W", "5/6", "CON"), [F("LLUVIAS", "AGUANIEVE", evol="MEJ_TEMP")], V("REGULAR", ocnl="MALA"))
        ],
    }
    for zid in b["zonas"]:
        b["zonas"][zid] = {"incluir": zid in zonas, "subzonas": zonas.get(zid, [SZ(W(""), [], V(""))])}
    return b


def test_wwst01_identico_al_modelo():
    assert render.generar(CAT, boletin_301200(), "es") == modelo_ref("modelo_WWST01_301200.txt")


def test_wwst02_identico_al_modelo():
    assert render.generar(CAT, boletin_301200(), "en") == modelo_ref("modelo_WWST02_301200.txt")


def test_wwst03_identico_al_modelo():
    assert render.generar_navtex(CAT, boletin_301200()) == modelo_ref("modelo_WWST03_301200.txt")
