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
    b, dudas = interpretar.a_boletin(CAT, interpretar.interpretar_texto(CAT, texto),
                                     {"fecha": "2026-12-02", "corrida": "12", "hielos": ""})
    return b, dudas, render.generar(CAT, b, "es")


def test_seccion_temporal_y_avisos():
    b, _, es = generar()
    assert [(a["numero"], a["estado"]) for a in b["avisos"]] == [("494", "cese"), ("495", "cese"), ("496", "nuevo"),
                                                                ("", "nuevo"), ("", "nuevo")]
    assert "NO HAY AVISOS" not in es
    assert "AVISO 496: FUERTE GRADIENTE BARICO MOV NE PROVOCA VIENTO FUERZA 8 DEL SW CON RAFAGAS ENTRE 35S-50S 35W-55W" in es
    assert [a["causa"] for a in b["avisos"][3:]] == ["DEPRESION", "DEPRESION"]
    assert "DEPRESION 987HPA 36S 48W MOV SE PROVOCA VIENTO FUERZA 9 DEL SECTOR N CON RAFAGAS ENTRE 35S-50S 20W-40W" in es


def test_partes_con_el_nombre_del_area_repetido():
    _, _, es = generar()
    assert "AREA NORTE (35S- 40S Y 20W- 55W) W DE 40W: SW 8 CON RAFAGAS PROB DE TORMENTAS FUERTES" in es
    assert "\n E DE 30W: NW 5 VEER SECTOR N 8 CON RAFAGAS" in es
    assert "AREA CENTRO ESTE (40S- 50S Y 20W- 40W) N DE 45S - E DE 30W: NW 5 VEER SECTOR N 9" in es
    assert "\n N DE 45S - W DE 30W: NW 5 VEER SECTOR W 9 CON RAFAGAS EL 02/1800" in es
    assert "\n S DE 45S - E DE 30W: NW 4 VEER SECTOR N EL 02/1500 INCR 7/9" in es
    assert "\n RESTO DEL AREA: NW 5 VEER SECTOR W 9 CON RAFAGAS EL 02/2100" in es          # sin «:» en el borrador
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
    assert ("DEPRESION 987HPA 36S 48W MOV SE PROVOCA VIENTO FUERZA 9 ALREDEDOR DE LA MISMA CON RAFAGAS "
            "ENTRE 35S-57S 20W-40W") in es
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
    a["dir"] = "SECTOR N"                                 # con dirección el área sigue siendo obligatoria
    assert [e for e in validar.validar(CAT, b)[0] if "zonas afectadas" in e]
    a["dir"], a["coords"] = "ALREDEDOR", "35S-57S 20W-40W"
    assert mapa.centros_sin_area(b) == [] and "Depresión (aviso sin área)" not in mapa.svg(CAT, b)


def test_posicion_de_la_depresion_en_el_detalle():
    from core import mapa
    for detalle, esperado in (("987HPA 36S 48W", (-48, -36)), ("987HPA EN 4530S 05530W", (-55.5, -45.5)),
                              ("990HPA 45 30S 055 30W", (-55.5, -45.5)), ("990HPA", None)):
        b = {"avisos": [{"causa": "DEPRESION", "detalle": detalle, "zonas": [], "coords": "", "numero": "1"}]}
        assert [c[:2] for c in mapa.centros_sin_area(b)] == ([esperado] if esperado else [])
