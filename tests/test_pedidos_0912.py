"""Pedidos del 09/12/2026 y borradores reales de la noche (tests/borradores/):
metarea_25-10_00z.doc, metarea_31-10_00z.doc, metarea_07-11_00z.doc (en realidad .docx renombrados)
y pronosticador_b_dictado.docx (dictado, 08/12/2026 00 UTC).

- «tormentas, algunas fuertes», «aisladas, algunas fuertes», «ocasionalmente fuertes» y lo mismo con
  «intensas»: se perdía el «algunas» o se omitía la palabra;
- «depre» / «dep» / «dep.» para depresión;
- coordenadas «35 Sur», «31 Sur 43 oeste»;
- vicios de la noche: sección «ALERTAS», «vientos de temporal fuerza 8», «cambia hor», «vis reg ocas mala»,
  «AREA CENTRO ESTE (40S- 50S Y 20W- 40W» sin cerrar, «PASAJE DRAKE», «07/12z», erratas…;
- horas fuera del período 00 a 00 (corrida de 00) o 12 a 12;
- hielos: coordenadas con «°» y «'» y aviso cuando no se pueden dibujar.
"""

import zipfile
from io import BytesIO
from pathlib import Path

import pytest
from core import catalogo, interpretar, mapa, registro, reglas, render, validar

CAT = catalogo.cargar()
B = Path(__file__).parent / "borradores"
NOCHE = {
    "metarea_25-10_00z.doc": "2026-10-25",
    "metarea_31-10_00z.doc": "2026-10-31",
    "metarea_07-11_00z.doc": "2026-11-07",
    "pronosticador_b_dictado.docx": "2026-12-08",
}


def generar(nombre):
    p = B / nombre
    texto = interpretar.leer_archivo(p.read_bytes(), p.name)
    b, dudas = interpretar.a_boletin(
        CAT, interpretar.interpretar_texto(CAT, texto), {"fecha": NOCHE[nombre], "corrida": "00", "hielos": ""}
    )
    # registro como si las corridas anteriores hubieran pasado por la app: vigentes los avisos que se actualizan
    vigentes = [int(a["numero"]) for a in b["avisos"] if a["numero"] and a["estado"] != "nuevo"]
    registro.numerar(
        CAT,
        b,
        {"arranque": {"anio": int(NOCHE[nombre][:4]), "viento": max(vigentes, default=0), "vigentes_viento": vigentes}},
    )
    return b, dudas


def zona(texto):
    d = reglas.interpretar(CAT, "COSTAS\nMAR DEL PLATA: " + texto)
    return d["zonas"][0]["subzonas"][0], [x["motivo"] for x in d["dudas"]]


# ---------------------------------------------------------------- borradores reales
@pytest.mark.parametrize("nombre", list(NOCHE))
def test_borradores_de_la_noche_sin_errores(nombre):
    b, dudas = generar(nombre)
    errores, _ = validar.validar(CAT, b)
    assert errores == []
    assert len(b["zonas"]) == 16  # las 10 costas y las 6 áreas
    # única duda que queda: el pronosticador escribió «cambiando … sw» sin sentido de giro
    assert [d["motivo"][:40] for d in dudas] == (
        ["El cambio de dirección no dice si es hor"] if nombre == "pronosticador_b_dictado.docx" else []
    )


def test_doc_que_es_docx_y_doc_viejo():
    datos = (B / "metarea_25-10_00z.doc").read_bytes()
    assert datos[:2] == b"PK"
    assert "ALERTAS" in interpretar.leer_archivo(datos, "METAREA 25 OCTUBRE 00Z.doc")
    with pytest.raises(interpretar.ArchivoIlegible, match="guardalo como .docx"):
        interpretar.leer_archivo(bytes.fromhex("d0cf11e0a1b11ae1") + b"\0" * 100, "viejo.doc")
    assert zipfile.is_zipfile(BytesIO(datos))


def test_noche_25_10():
    b, _ = generar("metarea_25-10_00z.doc")
    es = render.generar(CAT, b, "es")
    assert (
        "DEPRESION 999HPA 37S 37W MOV SE PROVOCA VIENTO FUERZA 8 ALREDEDOR DE LA MISMA CON RAFAGAS ENTRE "
        "35S-45S 20W-30W" in es
    )
    # «asociado a frente cálido en …»
    assert "EXTIENDE CFNT EN 37S 37W 35S 40W MOV E ASOCIADO CON WFNT LINEA 37S 37W 38S 33W 35S 32W" in es
    # «Muy fuertes a vientos de temporal fuerza 8 … cambia hor a vientos de temporal fuerza 8 …»
    assert "AREA NORTE (35S- 40S Y 20W- 55W) E DE 30W: NW 7/8 CON RAFAGAS VEER SECTOR N 8 CON RAFAGAS EL 25/0600" in es
    # «Vis reg a ocas mala», con el paréntesis del título sin cerrar
    assert "AREA CENTRO ESTE (40S- 50S Y 20W- 40W) E DE 30W - N DE 45S" in es
    assert "MEJORANDO HACIA EL FINAL DEL PERIODO VIS REGULAR OCNL MALA" in es
    assert "AREA PASAJE DE DRAKE (55S- 60S Y 60W- 67W): SECTOR W 4/5 CON RAFAGAS VIS BUENA" in es
    _, adv = validar.validar(CAT, b)
    assert any("«26/1200» está fuera del período de validez (25/0000 a 26/0000 UTC)" in a for a in adv)


def test_noche_31_10_y_07_11():
    b, _ = generar("metarea_31-10_00z.doc")
    es = render.generar(CAT, b, "es")
    assert [(a["numero"], a["estado"]) for a in b["avisos"]] == [("461", "actualiza"), ("462", "nuevo")]
    assert (
        "AVISO 461 ACTUALIZADO: FUERTE GRADIENTE BARICO PROVOCA VIENTO FUERZA 8 DEL NW CON RAFAGAS ENTRE 50S-60S 30W-50W"
        in es
    )
    assert "CFNT LINEA 59S 46W 49S 53W 42S 63W MOV NE" in es
    assert [s["navtex"] for s in b["sinopsis"]] == [False, False, True]  # «(navtex)»
    b, _ = generar("metarea_07-11_00z.doc")
    es = render.generar(CAT, b, "es")
    assert "FUERTE GRADIENTE BARICO PROVOCARA VIENTO FUERZA 8 DEL SECTOR W CON RAFAGAS EN AREA PASAJE DE DRAKE" in es
    assert "GOLFO DE SAN JORGE(45ºS - 48ºS): SECTOR N 6/5 CON RAFAGAS BACK SECTOR N 4/3 EL 07/1200 BACK SECTOR E" in es
    assert [s["navtex"] for s in b["sinopsis"]] == [False, False, True, True]  # «(navtex)» y «)navtex)»


def test_pronosticador_b_dictado():
    b, _ = generar("pronosticador_b_dictado.docx")
    es = render.generar(CAT, b, "es")
    assert [(a["numero"], a["estado"]) for a in b["avisos"]][:2] == [("505", "cese"), ("503", "nuevo")]
    assert (
        "DEPRESION 996HPA 31S 43W PROVOCARA VIENTO FUERZA 9 DEL SECTOR N CON RAFAGAS ENTRE 35S-40S 20W-30W "
        "A PARTIR DEL 08/1500" in es
    )
    assert (
        "FUERTE GRADIENTE BARICO PROVOCA VIENTO FUERZA 8 DEL NW CON RAFAGAS ENTRE 40S-50S 20W-35W HASTA EL 08/1500"
        in es
    )
    # «31 Sur 43 oeste … al este», el frente llega a 20S
    assert "DEPRESION 996HPA 31S 43W DPN EXP 41S 25W EL 08/1800 EXTIENDE CFNT EN 31S 42W 20S 44W MOV E" in es
    assert "ANTICICLON 1014HPA 43S 61W MOV NE EXTIENDE EJE DE CUÑA EN 52S 66W 56S 80W MOV E" in es
    # «el ocho a las 9», «moderados noreste», «el 8 las 6», «chaparrones de lluvia y nieve mezclada»
    assert "RIO DE LA PLATA EXTERIOR: SECTOR E 5/4 CON RAFAGAS VEER NE 4/5 CON RAFAGAS EL 08/0900" in es
    assert "SW 7/6 RAFAGAS CON INTENSIDAD 8 DECR 6 CON RAFAGAS EL 08/0600 DECR 5 CON RAFAGAS EL 08/2100" in es
    assert "AREA SUDESTE (50S- 60S Y 20W- 40W): SECTOR W 5 CON RAFAGAS PROB DE SH DE LLUVIA Y NIEVE MEZCLADA" in es
    assert "VEER SW EL 08/2100" in es  # «cambiando el 8 a las 21:00 sw»
    # la sección «NAVTEX:» del final marca los dos sistemas
    assert [s["navtex"] for s in b["sinopsis"]] == [False, True, True]


# ---------------------------------------------------------------- formas nuevas
@pytest.mark.parametrize(
    "texto,cal,es,en",
    [
        (
            "tormentas, algunas fuertes",
            "ALGUNAS_FUERTES",
            "PROB DE TORMENTAS, ALGUNAS FUERTES",
            "PROB OF STORMS, SOME HVY",
        ),
        (
            "tormentas aisladas, algunas fuertes",
            "AISLADAS_ALGUNAS_FUERTES",
            "PROB DE TORMENTAS AISLADAS, ALGUNAS FUERTES",
            "PROB OF ISOL STORMS, SOME HVY",
        ),
        (
            "tormentas aisladas algunas intensas",
            "AISLADAS_ALGUNAS_INTENSAS",
            "TORMENTAS AISLADAS, ALGUNAS INTENSAS",
            "ISOL STORMS, SOME HVY",
        ),
        (
            "tormentas aisladas ocasionalmente fuertes",
            "AISLADAS_OCNL_FUERTES",
            "TORMENTAS AISLADAS, OCASIONALMENTE FUERTES",
            "ISOL STORMS, OCNL HVY",
        ),
        (
            "tormentas aisladas ocas intensas",
            "AISLADAS_OCNL_INTENSAS",
            "TORMENTAS AISLADAS, OCASIONALMENTE INTENSAS",
            "ISOL STORMS, OCNL HVY",
        ),
        ("tormentas ocasionalmente intensas", "OCNL_INTENSAS", "TORMENTAS OCASIONALMENTE INTENSAS", "OCNL HVY STORMS"),
        ("tormentas algunas intensas", "ALGUNAS_INTENSAS", "TORMENTAS, ALGUNAS INTENSAS", "STORMS, SOME HVY"),
        ("tormentas intensas", "INTENSAS", "TORMENTAS INTENSAS", "HVY STORMS"),
        ("lluvias y tormentas fuertes", "FUERTES", "LLUVIAS TORMENTAS FUERTES", "HVY RAIN STORMS"),
    ],
)
def test_tormentas_fuertes_e_intensas(texto, cal, es, en):
    sz, dudas = zona(f"Mod del SE. Prob de {texto}. Vis reg.")
    assert dudas == []
    it = sz["fenomenos"]["items"][0]
    assert it["cal"] == cal
    assert es in render._item(CAT, it, "es")
    assert en in render._item(CAT, it, "en")


@pytest.mark.parametrize(
    "causa", ["Depre 990", "Dep 990", "Dep. 990", "Depre. de 990 hpa", "Depr 990", "DEPRESIÓN 990"]
)
def test_depre_y_dep(causa):
    dudas = []
    a = reglas.avisos(
        [reglas.normalizar(f"Nuevo: {causa} 40S 50W provoca temporal del SW con rafagas en area sudoeste")],
        [("sudoeste", "sudoeste")],
        dudas,
    )[0]
    assert (a["causa"], a["detalle"], dudas) == ("DEPRESION", "990HPA 40S 50W", [])
    d = reglas.interpretar(CAT, f"SINOPSIS\n{causa} 40/50 mov E")
    assert [(s["tipo"], s["presion"], s["pos"], s["mov"]) for s in d["sinopsis"]] == [
        ("DEPRESION", "990", "40S 50W", "MOV E")
    ]


def test_coordenadas_habladas():
    assert reglas.normalizar("35 Sur 40 sur 20W 30W") == "35s 40s 20w 30w"
    assert reglas.normalizar("31 Sur 43 oeste") == "31s 43w"
    assert reglas.normalizar("norte 45 oeste de 30") == "norte 45 oeste de 30"  # subdivisión: no se toca
    assert reglas._area_coords("35s 40s 20w 30w") == ("35S-40S 20W-30W", False)
    assert reglas._area_coords("50s- 60s y 30w- 50w") == ("50S-60S 30W-50W", False)


def test_formas_de_la_noche():
    n = reglas.normalizar
    assert n("cambia hor a reg") == "cambia horario a regulares"
    assert n("muy fuertes a vientos de temporal fuerza 8") == "muy fuertes a temporal"
    assert n("temporal fuerza 9") == "temporal fuerte"
    assert n("vis reg ocas mala") == "vis regulares ocasionalmente mala"
    assert n("cambiando horario el ocho a las 15") == "cambiando horario el 8 a las 15"
    assert n("disminuyendo el 8 las 6") == "disminuyendo el 8 a las 6"
    assert n("aviso número 505: cese") == "aviso 505: cese"
    assert (
        n("pob de lluvias, mejroando a partir dfe la mañana. vsi buena")
        == "probabilidad de lluvias, mejorando a partir de la mañana. vis buena"
    )
    assert reglas.horas("del sector norte 07/12z")[0][2] == "07/1200"
    sz, dudas = zona(
        "Vientos regulares ha moderado sector oeste cambiando horario el 8 a las 21 a fuerte regulares "
        "sudoeste. Vis r a m."
    )
    assert dudas == []
    assert (sz["viento"]["dir"], sz["viento"]["fuerza"]) == ("SECTOR W", ["REGULARES", "MODERADOS"])
    assert sz["viento"]["cambios"][0]["dir"] == "SW"
    assert sz["vis"]["v1"] == "REGULAR" and sz["vis"]["hasta"] == "MALA"


def test_hora_fuera_del_periodo_de_0_a_0_y_de_12_a_12():
    def adv(hora, corrida):
        b = {"fecha": "2026-10-25", "corrida": corrida}
        err, adv = [], []
        validar._hora(hora, b, "x", err, adv)
        return err + adv

    assert adv("25/0000", "00") == [] and adv("25/2100", "00") == [] and adv("26/0000", "00") == []
    assert adv("26/0300", "00") and adv("24/2100", "00")
    assert adv("25/1200", "12") == [] and adv("26/1200", "12") == []
    assert adv("25/0900", "12") and adv("26/1500", "12")


def test_hielos_con_grados_y_minutos():
    t = (
        "INFORME DE HIELOS MARINOS Y TEMPANOS 031400 UTC\n1.LIMITE DE HIELO MARINO\n"
        "54°17'S 020°00'W 53 34 S 026 18 W 56 06S 032 17W\n2.TEMPANOS MAYORES A 10MN\nA81 53 34S 036 24W 28X25MN"
    )
    g = mapa.hielos_geo(CAT, t)
    assert len(g["limite"]) == 3 and g["tempanos"][0][0] == "A81"
    assert mapa.hay_hielos(g) and not mapa.hay_hielos(mapa.hielos_geo(CAT, "sin posiciones"))


# ---------------------------------------------------------------- mapa en sector polar (prototipo)
def test_mapa_polar_prototipo():
    b, _ = generar("pronosticador_b_dictado.docx")
    rect, polar = mapa.svg(CAT, b), mapa.svg(CAT, b, tipo="polar")
    assert rect == mapa.svg(CAT, b, tipo="rectangular")  # por defecto, el de siempre
    assert "ANTÁRTIDA" in polar and '<clipPath id="marco"><polygon' in polar
    assert '<clipPath id="marco"><rect' in rect
    # meridiano central vertical; los paralelos son arcos centrados en el polo
    p = mapa.proyeccion(CAT["mapa"]["vista_polar"], "polar")
    (x1, y1), (x2, y2) = p.xy(-44, -40), p.xy(-44, -60)
    assert abs(x1 - x2) < 0.2 and y2 > y1
    _, ya = p.xy(-60, -50)
    _, yc = p.xy(-44, -50)
    assert ya > yc  # el arco de 50S baja hacia los costados (círculo alrededor del polo)
    # la costa polar incluye la Antártida (más al sur que 70S)
    assert min(lat for pol in mapa._costa(True) for _, lat in pol) < -70
