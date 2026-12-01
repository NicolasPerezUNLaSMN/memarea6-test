"""Template de Word para el borrador: vacío no genera nada; completado se interpreta sin dudas."""
import io

import docx
from docx.enum.text import WD_COLOR_INDEX

from core import catalogo, interpretar, plantilla, reglas, render

CAT = catalogo.cargar()


def leer(datos):
    return interpretar.leer_archivo(datos, "borrador.docx")


def completar(datos: bytes, textos: dict, despues_de: dict, navtex=()) -> bytes:
    """Escribe en el template como lo haría un pronosticador.

    textos: «ZONA:» → lo que se escribe a la derecha. despues_de: «AVISOS:» → renglones que
    se escriben en el renglón vacío que sigue a la sección. navtex: textos a resaltar.
    """
    doc = docx.Document(io.BytesIO(datos))
    pars = doc.paragraphs
    for i, p in enumerate(pars):
        clave = p.text.strip()
        if clave in textos:
            r = p.add_run(textos.pop(clave))
        elif clave in despues_de:
            vacio = next(q for q in pars[i + 1:] if not q.text.strip())
            for j, linea in enumerate(despues_de.pop(clave)):
                destino = vacio if j == 0 else vacio.insert_paragraph_before("")
                if j:      # los renglones siguientes van después del primero
                    destino._p.getparent().remove(destino._p)
                    vacio._p.addnext(destino._p)
                    vacio = destino
                r = destino.add_run(linea)
                if linea in navtex:
                    r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    assert not textos and not despues_de, (textos, despues_de)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_template_trae_todas_las_zonas_y_secciones():
    texto = leer(plantilla.generar(CAT))
    for nombre in plantilla.zonas_del_template(CAT):
        assert f"{nombre}:" in texto
    for titulo in ("AVISOS:", "SINOPSIS:", "PRONOSTICO COSTERO:", "AREAS OCEANICAS:"):
        assert titulo in texto
    assert "(" not in texto.split("PRONOSTICO COSTERO:")[1]          # zonas sin coordenadas


def test_template_vacio_no_genera_nada_ni_dudas_por_la_ayuda():
    datos = reglas.interpretar(CAT, leer(plantilla.generar(CAT)))
    assert datos["avisos"] == [] and datos["sinopsis"] == [] and datos["zonas"] == []
    assert datos["dudas"] == []                       # los renglones «» …» se ignoran


def test_template_completado_se_interpreta_sin_dudas():
    aviso = "494: FGB MOV E, PROVOCARA T SECTOR S CON R EN PENINSULA VALDES Y GOLFO SAN JORGE A PARTIR DEL 01/09"
    dep = "DEP 998 EN 53/36 SE MUEVE AL E, SE DEBILITA, EXTIENDE FF EN 53/36 45/53 39/64"
    lleno = completar(plantilla.generar(CAT), textos={
        "RIO DE LA PLATA INTERIOR:": "M SECTOR N, ROTANDO H A R SECTOR E CON R. PROB DE LLUVIAS Y TORMENTAS. VIS B A R",
        "GOLFO DE SAN JORGE:": "R SECTOR N CON R, ROTANDO AH A F SECTOR S EL 01/15. PROB DE LLUVIAS AISLADAS. VIS B A R",
        "COSTA DE ISLAS MALVINAS:": "F SECTOR W CON R. VIS R",
    }, despues_de={
        "AVISOS:": [aviso],
        "SINOPSIS:": [dep, "ANTICICLON 1020 EN 38/40 SE MUEVE AL E", "FF EN AREA PASAJE DE DRAKE MOV E"],
    }, navtex=(aviso, dep))
    # el área norte dividida: se reemplaza «ENTERA:» por las partes
    doc = docx.Document(io.BytesIO(lleno))
    pars = doc.paragraphs
    i = next(i for i, p in enumerate(pars) if p.text.strip() == "AREA NORTE:")
    pars[i + 1].runs[0].text = "AL ESTE DE 45: R SECTOR W CON R. PROB DE LLUVIAS AISLADAS. VIS B OC R"
    pars[i + 1].insert_paragraph_before("")
    nuevo = pars[i + 1]._p.getprevious()
    pars[i + 1]._p.addnext(nuevo)
    pars = doc.paragraphs
    pars[i + 2].add_run("RESTO: M SECTOR N CON R. VIS B")
    buf = io.BytesIO()
    doc.save(buf)

    datos = reglas.interpretar(CAT, leer(buf.getvalue()))
    assert datos["dudas"] == [], datos["dudas"]
    b, _ = interpretar.a_boletin(CAT, datos, {"fecha": "2026-11-30", "corrida": "12", "hielos": ""})
    es = render.generar(CAT, b, "es")
    for linea in [
        "AVISO 494: FUERTE GRADIENTE BARICO MOV E PROVOCARA VIENTO FUERZA 8 DEL SECTOR S CON RAFAGAS EN COSTA PENINSULA "
        "DE VALDES GOLFO DE SAN JORGE A PARTIR DEL 01/0900",
        "DEPRESION 998HPA 53S 36W MOV E WKN EXTIENDE CFNT EN 53S 36W 45S 53W 39S 64W",
        "CFNT EN AREA PASAJE DE DRAKE (55S- 60S Y 60W- 67W) MOV E",
        "GOLFO DE SAN JORGE(45ºS - 48ºS): SECTOR N 5 CON RAFAGAS BACK SECTOR S 6 EL 01/1500 PROB DE LLUVIAS AISLADAS "
        "VIS BUENA A REGULAR",
        "AREA NORTE (35S- 40S Y 20W- 55W) E DE 45W: SECTOR W 5 CON RAFAGAS PROB DE LLUVIAS AISLADAS VIS BUENA OCNL "
        "REGULAR\n RESTO DEL AREA: SECTOR N 4 CON RAFAGAS VIS BUENA",
    ]:
        assert linea in es, linea
    assert [z["zona"] for z in datos["zonas"]] == ["rdp_int", "sanjorge", "malvinas", "norte"]
    assert [a["navtex"] for a in b["avisos"]] == [True]
    assert [(s["tipo"], s["navtex"]) for s in b["sinopsis"]] == [("DEPRESION", True), ("ANTICICLON", False),
                                                                  ("CFNT", False)]
