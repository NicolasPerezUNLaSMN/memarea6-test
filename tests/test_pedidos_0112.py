"""Pedidos del 01/12/2026: ceses fuera del texto, espaciado, sinopsis por zona y «a partir 01/15»."""
from core import catalogo, interpretar, modelo, reglas, render

CAT = catalogo.cargar()


def boletin(texto):
    datos = reglas.interpretar(CAT, texto)
    b, dudas = interpretar.a_boletin(CAT, datos, {"fecha": "2026-11-30", "corrida": "12", "hielos": ""})
    return b, dudas


def aviso(numero, estado="nuevo", navtex=True):
    a = modelo.nuevo_aviso()
    a.update(numero=numero, estado=estado, causa="GRADIENTE", dir="SECTOR S", zonas=["drake"], navtex=navtex)
    return a


# ---------------------------------------------------------------- 1. ceses
def test_cese_no_se_escribe_pero_queda_en_los_datos():
    b = modelo.nuevo_boletin(CAT)
    b["avisos"] = [aviso("489", "cese"), aviso("490")]
    es, en, nav = render.generar(CAT, b, "es"), render.generar(CAT, b, "en"), render.generar_navtex(CAT, b)
    assert "489" not in es and "489" not in en and "489" not in nav
    assert "1 PARTE AVISO DE TEMPORAL:\nAVISO 490:" in es and "PART 1 GALE WARNING:\nWARNING 490:" in en
    assert [a["numero"] for a in b["avisos"]] == ["489", "490"]          # la numeración sigue viendo el cese


def test_solo_ceses_dice_que_no_hay_avisos():
    b = modelo.nuevo_boletin(CAT)
    b["avisos"] = [aviso("489", "cese"), aviso("490", "cese")]
    assert "\n1 PARTE\nNO HAY AVISOS\n" in render.generar(CAT, b, "es")
    assert "\nPART 1\nNO WARNINGS\n" in render.generar(CAT, b, "en")
    nav = render.generar_navtex(CAT, b)
    assert "\nNO WARNINGS\n" in nav and "GALE WARNING" not in nav


def test_cese_desde_el_borrador():
    b, _ = boletin("AVISOS:\n489: CESE\n\nPRONOSTICO COSTERO:\nRIO DE LA PLATA INTERIOR: M SECTOR N. VIS B\n")
    assert b["avisos"][0]["estado"] == "cese"
    assert "NO HAY AVISOS" in render.generar(CAT, b, "es") and "489" not in render.generar(CAT, b, "es")


# ---------------------------------------------------------------- 2. espaciado
def test_sin_renglones_en_blanco_entre_sistemas_y_zonas():
    """El espaciado pedido el 01/12 se sacó: los modelos finales del 02/12 van sin él."""
    b, _ = boletin("SINOPSIS:\nANTICICLON 1020 EN 38/40 SE MUEVE AL E\nDEPRESION 998 EN 53/36 SE MUEVE AL E\n\n"
                   "PRONOSTICO COSTERO:\nRIO DE LA PLATA INTERIOR: M SECTOR N. VIS B\n"
                   "GOLFO SAN JORGE: R SECTOR S. VIS R\n\nAREAS OCEANICAS:\nAREA NORTE:\n"
                   "AL ESTE DE 45: R SECTOR W. VIS B\nRESTO: M SECTOR N. VIS B\nAREA SUDESTE: F SECTOR W. VIS R\n")
    b["hielos"] = "221400 UTC 1.LIMITE DE HIELO MARINO 5534S 02000W"
    es = render.generar(CAT, b, "es")
    # los hielos van después de los sistemas (pedido del 10/12/2026), sin renglón en blanco
    assert "ANTICICLON 1020HPA 38S 40W MOV E\nDEPRESION 998HPA 53S 36W MOV E\n221400 UTC 1.LIMITE" in es
    assert "RIO DE LA PLATA INTERIOR: SECTOR N 4 VIS BUENA\nGOLFO DE SAN JORGE" in es
    assert "E DE 45W: SECTOR W 5 VIS BUENA\n RESTO DEL AREA: SECTOR N 4 VIS BUENA\nAREA SUDESTE" in es


# ---------------------------------------------------------------- 3. sinopsis por zona
def test_sistema_ubicado_en_una_zona():
    b, _ = boletin("SINOPSIS:\nFRENTE FRÍO EN ÁREA PASAJE DE DRAKE MOV E\n")
    s = b["sinopsis"][0]
    assert (s["tipo"], s["pos"], s["zonas"]) == ("CFNT", "", ["drake"])
    assert render.linea_sistema(CAT, s, "es") == "CFNT EN AREA PASAJE DE DRAKE (55S- 60S Y 60W- 67W) MOV E"
    assert render.linea_sistema(CAT, s, "en") == "CFNT IN DRAKE AREA (55S- 60S AND 60W- 67W) MOV E"


def test_sistema_en_dos_zonas_y_con_coordenadas():
    b, _ = boletin("SINOPSIS:\nDEPRESION 1000 SOBRE COSTA FIN DEL MUNDO Y MALVINAS SE MUEVE AL NE\n"
                   "ANTICICLON 1020 EN 38/40 SE MUEVE AL E\nVAGUADA EXTENDIDA HACIA EL NORTE SE MUEVE AL E\n")
    dep, anti, vag = b["sinopsis"]
    assert dep["zonas"] == ["findm", "malvinas"]
    assert render.linea_sistema(CAT, dep, "es") == "DEPRESION 1000HPA EN COSTA FIN DEL MUNDO COSTA DE ISLAS MALVINAS MOV NE"
    assert anti["pos"] == "38S 40W" and not anti["zonas"]        # con coordenadas no busca zonas
    assert vag["zonas"] == []                                     # «hacia el norte» no es el área norte


# ---------------------------------------------------------------- 5. «a partir 01/15»
def test_a_partir_sin_del_es_hora_y_no_fuerza():
    b, dudas = boletin("PRONOSTICO COSTERO:\nCOSTA PENINSULA DE VALDES (41ºS - 45ºS): MOD DEL NE ROTANDO HORARIO A MUY "
                       "FUERTES A TEMPORAL CON RAFAGAS DEL SECTOR SUR, A PARTIR 01/15. PROB CHAPARRONES Y TORMENTAS "
                       "AISLADAS MEJORANDO HACIA EL FINAL DEL PERÍODO. VIS REG A MALA.")
    assert dudas == []
    assert render.lineas_grupo(CAT, b, "costeras", "es") == [
        "COSTA PENINSULA DE VALDES(41ºS - 45ºS): NE 4 VEER SECTOR S 7/8 CON RAFAGAS EL 01/1500 PROB DE SH TORMENTAS "
        "AISLADAS MEJORANDO HACIA EL FINAL DEL PERIODO VIS REGULAR A MALA"]
