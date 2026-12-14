"""Intérprete por reglas (sin IA) con los borradores reales de pronosticadores."""

import json
from pathlib import Path

from core import catalogo, interpretar, reglas, render, validar

CAT = catalogo.cargar()
DIR = Path(__file__).parent / "borradores"


def boletin(nombre, fecha):
    texto = interpretar.leer_archivo((DIR / nombre).read_bytes(), nombre)
    datos = reglas.interpretar(CAT, texto)
    b, dudas = interpretar.a_boletin(CAT, datos, {"fecha": fecha, "corrida": "12", "hielos": ""})
    return b, dudas, render.generar(CAT, b, "es")


def test_24_7_igual_a_lo_esperado():
    b, dudas, es = boletin("navegante_24-7.docx", "2026-07-24")
    esperado = json.loads((DIR / "navegante_24-7_esperado_ia.json").read_text(encoding="utf-8"))
    b2, _ = interpretar.a_boletin(CAT, esperado, {"fecha": "2026-07-24", "corrida": "12", "hielos": ""})
    assert es == render.generar(CAT, b2, "es")
    assert [d["motivo"] for d in dudas] == ["No se encontró la visibilidad."]


def test_01_7_avisos_copias_y_sinopsis():
    b, dudas, es = boletin("navegante_01-07.docx", "2026-07-01")
    assert any(a["numero"] == "298" and a["estado"] == "cese" for a in b["avisos"])  # queda en los datos…
    assert "AVISO 298" not in es  # …pero no se escribe
    for linea in [
        "AVISO 300: FUERA DEL AREA",
        "AVISO 302: DEPRESION 997HPA 52S 43W PROVOCA VIENTO FUERZA 8 DEL SECTOR W CON RAFAGAS ENTRE 45S-50S 40W-30W HASTA EL 01/1800",
        "DEPRESION 997HPA 52S 43W MOV SE WKN EXP 57S 21W EL 02/1200 EXTIENDE CFNT EN 48S 42W 41S 51W 36S 62W MOV E "
        "EXP 38S 44W 48S 24W 52S 20W EL 02/1200",
        "ANTICICLON 1040HPA 42S 65W INTSF",
        "COSTA SUDESTE DEL URUGUAY: SECTOR S 4 CON RAFAGAS PROB DE NEBLINAS BANCOS DE NIEBLA PROB DE LLUVIAS SH VIS REGULAR",
        "AREA PASAJE DE DRAKE (55S- 60S Y 60W- 67W): SECTOR W 8 CON RAFAGAS TEMPO DECR 6 CON RAFAGAS PROB DE LLUVIA Y "
        "NIEVE MEZCLADA VIS MALA OCNL REGULAR",
        "AREA SUDOESTE (50S- 60S Y 40W- 60W): SECTOR S 7 RAFAGAS CON INTENSIDAD 8 BACK SECTOR W 8 EL 01/1500",
        "AREA CENTRO ESTE (40S- 50S Y 20W- 40W) S DE 45S - E DE 30W: NW 8 CON RAFAGAS DECR 6 CON RAFAGAS EL 01/1800",
    ]:
        assert linea in es, linea
    motivos = " ".join(d["motivo"] for d in dudas)
    assert "horario o antihorario" in motivos  # «en el sentido que su corazón diga»
    assert "45S-50S" in motivos  # área del aviso 302
    assert validar.validar(CAT, b)[0] == []


def test_05_7_sin_proba_ciclogenesis_y_copia_explicita():
    b, dudas, es = boletin("navegante_05-07.docx", "2026-07-05")
    for linea in [
        "AVISO 308: FUERTE GRADIENTE BARICO PROVOCARA VIENTO FUERZA 9 DEL SECTOR W CON RAFAGAS EN COSTA FIN DEL MUNDO",
        "CICLOGENESIS EXP 38S 51W EL 06/1200",
        "ANTICICLON 1028HPA 44S 41W MOV NE WKN EXP 41S 34W EL 06/1200",
        "NEBLINAS BANCOS DE NIEBLA PROB DE LLUVIAS LLOVIZNAS VIS REGULAR OCNL MALA",
        "AREA NORTE (35S- 40S Y 20W- 55W) E DE 40W: SE 7/6 CON RAFAGAS VEER SECTOR E 4 PROB DE LLOVIZNAS",
        "AREA PASAJE DE DRAKE (55S- 60S Y 60W- 67W): NW 6/8 CON RAFAGAS PROB DE LLUVIAS VIS REGULAR A MALA",
    ]:
        assert linea in es, linea
    errores, advertencias = validar.validar(CAT, b)
    assert errores == []
    assert any("16/0000" in a for a in advertencias)  # «el 16 a las 0», fuera de validez


def test_19_9_plantilla_vacia():
    b, dudas, es = boletin("navegante_19-09-12utc.txt", "2026-09-19")
    assert (
        "AVISO 427 ACTUALIZADO: FUERTE GRADIENTE BARICO PROVOCA VIENTO FUERZA 8 DEL SECTOR N CON RAFAGAS "
        "EN AREA SUDOESTE (50S- 60S Y 40W- 60W) HASTA EL 19/1800" in es
    )
    assert "No hay pronóstico para ninguna zona." in validar.validar(CAT, b)[0]


def test_pronosticador_f_letras_y_sinopsis_en_un_renglon():
    """Borrador escrito con letras (M, R, F, MF, T; VIS B/R/M; CON R) y la sinopsis amontonada."""
    b, dudas, es = boletin("pronosticador_f.docx", "2026-11-27")
    for linea in [
        "ANTICICLON 1022HPA 32S 45W MOV E NC",
        "CFNT LINEA 53S 38W 40S 46W MOV E NC",
        "DEPRESION 1010HPA 45S 59W MOV E WKN",
        "AVISO 491: FUERTE GRADIENTE BARICO MOV E PROVOCARA VIENTO FUERZA 8 DEL SECTOR W CON RAFAGAS ENTRE 45S-50S 30W-40W "
        "A PARTIR DEL 28/0000",
        "RIO DE LA PLATA EXTERIOR: SECTOR N 4/5 CON RAFAGAS VIS BUENA",
        "GOLFO DE SAN JORGE(45ºS - 48ºS): VRB 5 CON RAFAGAS BACK SECTOR S VIS BUENA",
        "PROB DE LLUVIAS AISLADAS Y SH MEJORAMIENTOS TEMPORARIOS VIS MALA OCNL REGULAR",
        "AREA CENTRO ESTE (40S- 50S Y 20W- 40W) S DE 45S - W DE 30W: SECTOR W 7 CON RAFAGAS INCR 8 EL 28/0000",
        "E DE 50W: SECTOR W 7/6 CON RAFAGAS PROB DE LLUVIAS AISLADAS INTERMITENTES VIS MALA A REGULAR",
        "RESTO DEL AREA: VRB 5 BACK SECTOR N BAJA PROB DE LLUVIAS AISLADAS VIS REGULAR",
    ]:
        assert linea in es, linea
    assert [(s["tipo"], s["navtex"]) for s in b["sinopsis"]] == [
        ("ANTICICLON", True),
        ("CFNT", False),
        ("DEPRESION", True),
    ]
    motivos = [d["motivo"] for d in dudas]
    assert len(motivos) == 3, motivos
    assert "No se encontró la visibilidad." in motivos  # Malvinas no la trae
    assert any("«ENTERA»" in m for m in motivos)  # «ENTERA» suelta en el área norte


def test_eje_de_cuna_como_sistema():
    """Modelo del 30/11: «EJE DE CUÑA 48S 70W 47S 64W 44S 59W MOV E» va como sistema propio."""
    texto = (
        "SINOPSIS:\nDEP 998 EN 53/36 SE MUEVE AL E, SE DEBILITA, EXTIENDE FF EN 53/36 45/53 39/64 "
        "EJE DE CUÑA EN 48/70 47/64 44/59 SE MUEVE AL E\n"
    )
    sis = reglas.interpretar(CAT, texto)["sinopsis"]
    assert [s["tipo"] for s in sis] == ["DEPRESION", "CUNA"]
    assert sis[1]["pos"] == "48S 70W 47S 64W 44S 59W" and sis[1]["mov"] == "MOV E"
    assert render.linea_sistema(CAT, sis[1], "es") == "EJE DE CUÑA 48S 70W 47S 64W 44S 59W MOV E"
    assert render.linea_sistema(CAT, sis[1], "en") == "RIDGE 48S 70W 47S 64W 44S 59W MOV E"


def test_durante_el_final_del_periodo():
    """Modelo del 30/11: «DURANTE EL FINAL DEL PERIODO» / «DURING THE END OF THE PERIOD»."""
    items = []
    reglas.fenomenos(reglas.normalizar("prob de lluvias y tormentas durante el final del período"), items, [], "")
    assert items[0]["momento"] == "DURANTE_FINAL_PERIODO"
    items = []
    reglas.fenomenos(reglas.normalizar("prob de lluvias hacia el final del periodo"), items, [], "")
    assert items[0]["momento"] == "FINAL_PERIODO"


def test_aviso_con_zonas_y_coordenadas_juntas():
    """«en Mar del Plata, Bahía Blanca y entre 35S-40S, 20W-40W»: van las zonas y el área por
    coordenadas (antes se perdían las coordenadas; pedido del 10/12/2026)."""
    from core import modelo

    for donde in (
        "en Mar del Plata, Bahía Blanca y entre 35S- 40S, 20W-40W",
        "en Mar del Plata, Bahia Blanca, etc... y entre 35S-40S, 20W-40W",
    ):
        txt = f"Avisos:\nAviso de temporal: vientos muy fuertes del sector sur con ráfagas {donde}"
        b, _ = interpretar.a_boletin(CAT, interpretar.interpretar_texto(CAT, txt), modelo.nuevo_boletin(CAT))
        a = b["avisos"][0]
        assert (a["zonas"], a["coords"]) == (["mdp", "bblanca"], "35S-40S 20W-40W")
        b["avisos"][0]["numero"] = "500"
        assert "BAHIA BLANCA Y ENTRE 35S-40S 20W-40W" in render.generar(CAT, b, "es")
        assert "BAHIA BLANCA COASTS AND BETWEEN 35S-40S 20W-40W" in render.generar(CAT, b, "en")
    # con zonas, una hora no se toma como coordenadas
    txt = "Avisos:\nAviso de temporal: vientos muy fuertes del sector sur en Mar del Plata a partir del 11 a las 12"
    b, _ = interpretar.a_boletin(CAT, interpretar.interpretar_texto(CAT, txt), modelo.nuevo_boletin(CAT))
    assert (b["avisos"][0]["zonas"], b["avisos"][0]["coords"]) == (["mdp"], "")


def _costa(linea):
    """Interpreta un renglón de la parte costera y devuelve el renglón de Golfo San Jorge y las dudas."""
    from core import modelo

    datos = interpretar.interpretar_texto(CAT, "Pronósticos costeros\n" + linea)
    b, dudas = interpretar.a_boletin(CAT, datos, modelo.nuevo_boletin(CAT))
    renglon = next((x for x in render.generar(CAT, b, "es").splitlines() if "SAN JORGE" in x), "")
    return renglon, [d["motivo"] for d in dudas]


def test_comas_entre_las_partes():
    """Borrador con comas entre las oraciones (pedido del 14/12/2026): la visibilidad no se pierde."""
    esperado = "GOLFO DE SAN JORGE(45ºS - 48ºS): SE 4/3 BACK NE 3/4 PROB DE LLUVIAS LLOVIZNAS VIS REGULAR OCNL BUENA"
    for linea in (
        "GOLFO DE SAN JORGE(45ºS - 48ºS): MOD A LEVES SE CAMB ANTIHORARIO A LEVES A MOD NE PROB LLUVIAS Y "
        "LLOVIZNAS VIS REG OCNL BUENA",
        "GOLFO DE SAN JORGE(45ºS - 48ºS): MOD A LEVES SE, CAMB ANTIHORARIO A LEVES A MOD NE, PROB LLUVIAS Y "
        "LLOVIZNAS, VIS REG, OCNL BUENA",
    ):
        assert _costa(linea) == (esperado, [])
    renglon, dudas = _costa(
        "Golfo San Jorge: moderados del SE, prob de lluvias, visibilidad buena, a regular, ocasionalmente mala"
    )
    assert renglon.endswith(": SE 4 PROB DE LLUVIAS VIS BUENA A REGULAR OCNL MALA") and dudas == []
    # lo que viene después de la visibilidad, separado por coma, se interpreta aparte
    assert _costa("Golfo San Jorge: moderados del SE, vis regular, prob de lluvias")[0].endswith(
        ": SE 4 PROB DE LLUVIAS VIS REGULAR"
    )
    assert _costa("Golfo San Jorge: moderados del SE, visibilidad: buena, ocasionalmente regular")[0].endswith(
        ": SE 4 VIS BUENA OCNL REGULAR"
    )


def test_signo_de_grados_en_la_zona():
    """«GOLFO DE SAN JORGE(45ºS - 48ºS)» sin «:» no se tomaba (pedido del 14/12/2026): los º se ignoran."""
    for cabecera in (
        "GOLFO DE SAN JORGE(45ºS - 48ºS)",
        "GOLFO DE SAN JORGE (45ºS-48ºS)",
        "GOLFO DE SAN JORGE(45ºS - 48ºS) -",
        "GOLFO DE SAN JORGE (45° S – 48° S):",
        "GOLFO DE SAN JORGE (45ª S - 48ª S):",
        "GOLFO SAN JORGE 45ºS - 48ºS:",
    ):
        assert _costa(f"{cabecera} MOD A LEVES SE VIS BUENA") == (
            "GOLFO DE SAN JORGE(45ºS - 48ºS): SE 4/3 VIS BUENA",
            [],
        )
    # en un aviso, las coordenadas con º también se toman
    from core import modelo

    txt = "Avisos:\nAviso de temporal: vientos muy fuertes del sector sur con ráfagas entre 45ºS-50ºS 40ºW-30ºW"
    b, _ = interpretar.a_boletin(CAT, interpretar.interpretar_texto(CAT, txt), modelo.nuevo_boletin(CAT))
    assert b["avisos"][0]["coords"] == "45S-50S 40W-30W"
