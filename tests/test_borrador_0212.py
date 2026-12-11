"""Borrador real del 02/12/2026 12 UTC, en PDF (tests/borradores/navegante_02-12.pdf).

Formas nuevas que trajo, que antes se perdían sin error:
- la sección de avisos titulada solo «TEMPORAL» (salía «NO HAY AVISOS»);
- el nombre del área repetido en cada parte («AREA NORTE O DE 40W: …», «AREA NORTE E DE 30W: …»):
  la segunda pisaba a la primera;
- «RESTO DEL AREA REGULARES …» sin dos puntos;
- «PROB BAJA DE», «PROB» al final del renglón del PDF, «DEPRESIÓN DE 987HP A» en un aviso;
- erratas HROARIO, ANTIHORAIO, DISMINUYENOD.
"""

from pathlib import Path

from core import catalogo, interpretar, render

CAT = catalogo.cargar()
PDF = Path(__file__).parent / "borradores" / "navegante_02-12.pdf"


def generar():
    texto = interpretar.leer_archivo(PDF.read_bytes(), PDF.name)
    b, dudas = interpretar.a_boletin(
        CAT, interpretar.interpretar_texto(CAT, texto), {"fecha": "2026-12-02", "corrida": "12", "hielos": ""}
    )
    return b, dudas, render.generar(CAT, b, "es")


def test_seccion_temporal_y_avisos():
    b, _, es = generar()
    assert [(a["numero"], a["estado"]) for a in b["avisos"]] == [
        ("494", "cese"),
        ("495", "cese"),
        ("496", "nuevo"),
        ("", "nuevo"),
        ("", "nuevo"),
    ]
    assert "NO HAY AVISOS" not in es
    assert (
        "AVISO 496: FUERTE GRADIENTE BARICO MOV NE PROVOCA VIENTO FUERZA 8 DEL SW CON RAFAGAS ENTRE 35S-50S 35W-55W"
        in es
    )
    assert [a["causa"] for a in b["avisos"][3:]] == ["DEPRESION", "DEPRESION"]
    assert (
        "DEPRESION 987HPA 36S 48W MOV SE PROVOCA VIENTO FUERZA 9 DEL SECTOR N CON RAFAGAS ENTRE 35S-50S 20W-40W" in es
    )


def test_partes_con_el_nombre_del_area_repetido():
    _, _, es = generar()
    assert "AREA NORTE (35S- 40S Y 20W- 55W) W DE 40W: SW 8 CON RAFAGAS PROB DE TORMENTAS FUERTES" in es
    assert "\n E DE 30W: NW 5 VEER SECTOR N 8 CON RAFAGAS" in es
    assert "AREA CENTRO ESTE (40S- 50S Y 20W- 40W) N DE 45S - E DE 30W: NW 5 VEER SECTOR N 9" in es
    assert "\n N DE 45S - W DE 30W: NW 5 VEER SECTOR W 9 CON RAFAGAS EL 02/1800" in es
    assert "\n S DE 45S - E DE 30W: NW 4 VEER SECTOR N EL 02/1500 INCR 7/9" in es
    assert "\n RESTO DEL AREA: NW 5 VEER SECTOR W 9 CON RAFAGAS EL 02/2100" in es  # sin «:» en el borrador
    assert "AREA SUDESTE (50S- 60S Y 20W- 40W) N DE 55S - E DE 30W:" in es and "\n N DE 55S - W DE 30W:" in es


def test_probabilidades_y_erratas():
    _, dudas, es = generar()
    assert "RIO DE LA PLATA INTERIOR: SECTOR S 7/6 CON RAFAGAS BACK SE 6/5 CON RAFAGAS EL 02/1800 BAJA PROB DE SH" in es
    assert "COSTA DE ISLAS MALVINAS: SW 7 CON RAFAGAS PROB DE LLUVIAS VIS REGULAR OCNL MALA" in es
    assert "AREA PASAJE DE DRAKE (55S- 60S Y 60W- 67W): SW 7/6 CON RAFAGAS DECR 4 EL 03/0300" in es
    assert not any("No se reconoció" in d.get("motivo", "") for d in dudas)


def test_aviso_sin_direccion_es_valido():
    """«TEMPORAL FUERTE AL REDEDOR DE LA MISMA»: una depresión da temporal de todas las direcciones.
    No es un error ni una duda; se escribe como el sistema anterior (pedido del 02/12/2026)."""
    from core import validar

    b, dudas, es = generar()
    a = b["avisos"][3]
    assert a["dir"] == "ALREDEDOR" and a["fuerza"] in ("TEMPORAL_FUERTE", "9")
    assert (
        "DEPRESION 987HPA 36S 48W MOV SE PROVOCA VIENTO FUERZA 9 ALREDEDOR DE LA MISMA CON RAFAGAS "
        "ENTRE 35S-57S 20W-40W"
    ) in es
    assert "WINDS FORCE 9 AROUND ITSELF WITH GUST BETWEEN 35S-57S 20W-40W" in render.generar(CAT, b, "en")
    # sin decir nada: sin dirección
    a["dir"] = ""
    assert "PROVOCA VIENTO FUERZA 9 CON RAFAGAS ENTRE 35S-57S" in render.generar(CAT, b, "es")
    assert not [d for d in dudas if "direcci" in d["motivo"].lower() or "alrededor" in d["motivo"].lower()]
    errores, _ = validar.validar(CAT, b)
    assert not [e for e in errores if "dirección" in e]


def test_temporal_fuerte_es_una_sola_fuerza():
    """«MUY FUERTES/TEMPORAL FUERTE» son dos fuerzas (7/9), no tres; solo es duda «FUERTES/MUY FUERTES FUERTE»."""
    _, dudas, es = generar()
    assert "\n N DE 55S - W DE 30W: NW 5 VEER SECTOR S 7/9 CON RAFAGAS" in es
    tres = [d for d in dudas if "tres fuerzas" in d["motivo"]]
    assert len(tres) == 2 and all("FUERTES/MUY FUERTES/FUERTES" in d["motivo"] for d in tres)


def test_aviso_alrededor_sin_area_es_advertencia_y_el_mapa_marca_el_centro():
    """Temporal alrededor de la depresión sin área: no bloquea (advertencia) y el mapa marca solo
    el centro de la depresión (pedido del 03/12/2026). Si el aviso tiene área, se pinta el área."""
    from core import mapa, validar

    b, _, _ = generar()
    a = b["avisos"][3]
    a["coords"], a["zonas"] = "", []
    errores, advertencias = validar.validar(CAT, b)
    assert not [e for e in errores if "zonas afectadas" in e]
    assert [x for x in advertencias if "centro de la depresión" in x]
    assert mapa.centros_sin_area(b) == [(-48, -36, a["numero"])]
    assert "Depresión (aviso sin área)" in mapa.svg(CAT, b)
    a["dir"] = "SECTOR N"  # con dirección el área sigue siendo obligatoria
    assert [e for e in validar.validar(CAT, b)[0] if "zonas afectadas" in e]
    a["dir"], a["coords"] = "ALREDEDOR", "35S-57S 20W-40W"
    assert mapa.centros_sin_area(b) == [] and "Depresión (aviso sin área)" not in mapa.svg(CAT, b)


def test_posicion_de_la_depresion_en_el_detalle():
    from core import mapa

    for detalle, esperado in (
        ("987HPA 36S 48W", (-48, -36)),
        ("987HPA EN 4530S 05530W", (-55.5, -45.5)),
        ("990HPA 45 30S 055 30W", (-55.5, -45.5)),
        ("990HPA", None),
    ):
        b = {"avisos": [{"causa": "DEPRESION", "detalle": detalle, "zonas": [], "coords": "", "numero": "1"}]}
        assert [c[:2] for c in mapa.centros_sin_area(b)] == ([esperado] if esperado else [])


def test_mapa_con_la_situacion_sinoptica_y_las_referencias():
    """El mapa suma la sinopsis (centros, frentes, movimiento) y las referencias del mapa de la
    METAREA VI del SMN: letras A-G de las costas, estaciones NAVTEX y grilla (pedido del 03/12/2026)."""
    from core import mapa

    b, _, _ = generar()
    g = mapa.sinopsis_geo(CAT, b)
    assert g["centros"] == [("DEPRESION", -48, -36, "987"), ("DEPRESION", -38, -58, "987")]
    # frentes de una depresión: avanzan con la circulación horaria (hemisferio sur), no con su «MOV»
    assert ("WFNT", [(-48, -36), (-45, -43), (-40, -45)], (-0.89, -0.46)) in g["lineas"]
    assert ("CFNT", [(-38, -58), (-54, -35)], (0.9, 0.43)) in g["lineas"]  # «55S34» sin W se saltea
    assert ((-48, -36), (-33, -50), "03/1200") in g["flechas"]  # a la posición esperada
    assert ((-38, -58), (-35, -58), "") in g["flechas"]  # MOV E, sin posición esperada
    con, sin = mapa.svg(CAT, b), mapa.svg(CAT, b, sinopsis=False)
    assert "Frente cálido" in con and "Frente frío" in con and "987</text>" in con
    assert "Frente cálido" not in sin and "situación sinóptica" not in sin
    for d in (con, sin):  # las referencias, siempre
        assert "Estación NAVTEX" in d and "Comodoro Rivadavia" in d and "40°S" in d and "60°W" in d
        assert '<tspan font-weight="700">A</tspan> Mar del Plata' in d and "36°17'S a 38°30'S" in d


def test_posiciones_de_la_sinopsis():
    from core import mapa

    assert mapa.posiciones("36S 48W 43S45W 4530S 05530W 36º17S 054º30W") == [
        (-48, -36),
        (-45, -43),
        (-55.5, -45.5),
        (-54.5, -(36 + 17 / 60)),
    ]
    assert mapa.posiciones("55S34 35S54W") == [(-54, -35)]  # no inventa 34°35'S


def test_frentes_curvos_con_sus_simbolos():
    """Los frentes se dictan con 2 a 4 puntos pero se trazan curvos y pasando por los puntos; los
    símbolos van del lado hacia donde avanza (hemisferio sur). Los ejes de cuña, rectos."""
    import re

    from core import mapa

    lineas = CAT["mapa"]["sinopsis"]["lineas"]
    pts = [(0, 0), (100, 50), (200, 60)]
    traza = mapa._curva(pts, None)
    assert len(traza) > 20 and all(p in traza for p in pts)  # pasa por los tres puntos
    assert mapa._curva(pts, None, curva=False) == pts  # recta: unión de los puntos
    # dos puntos: se arquea apenas hacia donde avanza (en pantalla y crece hacia abajo: (0, -1) = norte)
    arco = mapa._curva([(0, 100), (200, 100)], (0, -1))
    assert 70 < min(y for _, y in arco) < 90

    def poligonos(svg):
        return [
            [tuple(map(float, p.split(","))) for p in q.split()] for q in re.findall(r'<polygon points="([^"]+)"', svg)
        ]

    recta = [(0, 100), (300, 100)]
    for tipo, vertices in (("CFNT", {3}), ("WFNT", {9}), ("OFNT", {3, 9})):
        figuras = poligonos(mapa._frente({**lineas[tipo], "curva": False}, recta, (0, -1)))
        assert len(figuras) == 10 and {len(f) for f in figuras} == vertices
        assert all(min(y for _, y in f) < 96 and max(y for _, y in f) <= 100.01 for f in figuras)  # del lado norte
    ocluido = poligonos(mapa._frente({**lineas["OFNT"], "curva": False}, recta, (0, -1)))
    assert [len(f) for f in ocluido[:4]] == [3, 9, 3, 9]  # triángulo y semicírculo intercalados
    al_sur = poligonos(mapa._frente({**lineas["CFNT"], "curva": False}, recta, (0, 1)))
    assert all(max(y for _, y in f) > 105 for f in al_sur)  # si avanza al sur, del otro lado
    cuna = mapa._frente(lineas["CUNA"], [(0, 0), (100, 50), (200, 60)], None)
    assert 'points="0,0 100,50 200,60"' in cuna and "<polygon" not in cuna  # eje de cuña: recto, sin símbolos


def test_lado_de_los_frentes_por_la_circulacion():
    """Hemisferio sur: alrededor de la depresión se gira en sentido horario. El cálido al E de la
    depresión avanza al S, el frío al N avanza al E; un frente suelto que arranca en la depresión
    también, y uno lejos de toda depresión usa su «MOV» (pedido del 03/12/2026)."""
    from core import mapa

    b = {
        "sinopsis": [
            {
                "tipo": "DEPRESION",
                "presion": "975",
                "pos": "50S 45W",
                "ext_tipo": "WFNT",
                "ext_pos": "50S 45W 50S 35W",
                "ext_mov": "MOV N",
                "asoc_tipo": "CFNT",
                "asoc_pos": "50S 45W 40S 45W",
            },
            {"tipo": "OFNT", "pos": "51S 46W 55S 45W", "mov": ""},
            {"tipo": "CFNT", "pos": "38S 30W 45S 25W", "mov": "MOV NE"},
            {"tipo": "CFNT", "pos": "50S 36W 45S 33W", "mov": "MOV W"},
        ]
    }  # sale del extremo del cálido
    lineas = mapa.sinopsis_geo(CAT, b)["lineas"]
    assert [(t, a) for t, _, a in lineas] == [
        ("WFNT", (0, -1)),
        ("CFNT", (1, 0)),
        ("OFNT", (-1, 0.1)),
        ("CFNT", (0.71, 0.71)),
        ("CFNT", (0.33, -0.94)),
    ]
    # con dos puntos el arco es marcado: flecha del 22 % del largo
    arco = mapa._curva([(0, 100), (200, 100)], (0, -1))
    assert round(100 - min(y for _, y in arco)) == 22


def test_ocluido_que_rodea_a_la_depresion_lleva_los_simbolos_afuera():
    """Un ocluido en gancho alrededor de la depresión: el lado de los símbolos se decide tramo por
    tramo (giro horario donde sale de ella, afuera donde la rodea), no por la cuerda entre los
    extremos, y no depende del orden de los puntos (pedido del 10/12/2026)."""
    import math

    from core import mapa

    def xy(lon, lat):
        return lon * 7, -lat * 10

    for pos in ("45S 50W 40S 45W 42S 38W 48S 36W", "48S 36W 42S 38W 40S 45W 45S 50W"):
        b = {
            "sinopsis": [{"tipo": "DEPRESION", "presion": "980", "pos": "45S 50W", "ext_tipo": "OFNT", "ext_pos": pos}]
        }
        g = mapa.sinopsis_geo(CAT, b)
        (_tipo, pts, av), centro = g["lineas"][0], g["anclas"][0]
        traza = mapa._curva([xy(*q) for q in pts], (av[0], -av[1]))
        lado = mapa._lado(traza, (av[0], -av[1]), xy(*centro))
        cx, cy = xy(*centro)
        afuera = [
            (-ty * lado) * (x - cx) + (tx * lado) * (y - cy) > 0 for x, y, tx, ty in mapa._a_lo_largo(traza, 30, 15)
        ]
        assert sum(afuera) >= len(afuera) - 1, (pos, afuera)
        assert math.isclose(sum(afuera) / len(afuera), 5 / 6, abs_tol=0.2)
