"""Template en Word para que los pronosticadores escriban el borrador.

Se arma desde el catálogo (los nombres de las zonas nunca quedan desactualizados)
con el orden y la forma que mejor interpreta la app. Los renglones de ayuda
empiezan con «»» y el intérprete los ignora (reglas.separar_secciones), así que
no hace falta borrarlos.
"""
import io
import re

from .catalogo import todas_las_zonas

AYUDA = "»"   # marca de los renglones de ayuda (el intérprete los saltea)

INTRO = [
    "Completá a la derecha de cada zona. Las zonas que no uses, dejalas vacías.",
    "En cada zona, tres oraciones separadas por punto: viento. fenómenos. VIS … "
    "Si no hay fenómenos, solo viento y visibilidad.",
    "Lo que va al NAVTEX (avisos y sistemas), resaltalo con color.",
    "Las formas de escribir que entiende la app están en su pestaña «Palabras habilitadas».",
    "Los renglones que empiezan con » no se tienen en cuenta: no hace falta borrarlos.",
]
SECCIONES = [
    ("AVISOS:", [
        "Uno por renglón: número y texto. «NUEVO:» si todavía no tiene número; «489: CESE» para cesarlo.",
        "Ej.: 494: FGB MOV E, PROVOCARA T SECTOR S CON R EN PENINSULA VALDES Y GOLFO SAN JORGE A PARTIR DEL 01/09",
    ]),
    ("SINOPSIS:", [
        "Un sistema por renglón. Posición como 53/36 o 53S 36W, o la zona: «FF EN AREA PASAJE DE DRAKE».",
        "Ej.: DEP 998 EN 53/36 SE MUEVE AL E, SE DEBILITA, EXTIENDE FF EN 53/36 45/53 39/64",
    ]),
]
EJEMPLO_COSTA = "Ej.: R SECTOR N CON R, ROTANDO AH A F SECTOR S EL 01/15. PROB DE LLUVIAS AISLADAS. VIS B A R"
AYUDA_OCEANICAS = ("Si el área se divide, cambiá «ENTERA:» por las partes, una por renglón: "
                   "«AL ESTE DE 30:», «AL SUR DE 45 Y W DE 30:», «RESTO:».")


def nombre_zona(z: dict) -> str:
    return re.sub(r"\s*\(.*?\)", "", z["es"]).strip()


def generar(cat: dict) -> bytes:
    """El template como .docx."""
    import docx
    from docx.shared import Cm, Pt, RGBColor

    doc = docx.Document()
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2)
        s.top_margin = s.bottom_margin = Cm(1.8)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Arial", Pt(11)
    normal.paragraph_format.space_after = Pt(2)

    def renglon(texto="", negrita=False, tam=None):
        p = doc.add_paragraph()
        if texto:
            r = p.add_run(texto)
            r.bold = negrita
            if tam:
                r.font.size = Pt(tam)
        return p

    def ayuda(texto):
        p = doc.add_paragraph()
        r = p.add_run(f"{AYUDA} {texto}")
        r.italic, r.font.size, r.font.color.rgb = True, Pt(9), RGBColor(0x80, 0x80, 0x80)

    renglon("BOLETIN METEOROLOGICO PARA NAVEGANTES - METAREA VI", negrita=True, tam=13)
    for t in INTRO:
        ayuda(t)

    for titulo, ayudas in SECCIONES:
        renglon()
        renglon(titulo, negrita=True)
        for t in ayudas:
            ayuda(t)
        renglon()

    renglon()
    renglon("PRONOSTICO COSTERO:", negrita=True)
    ayuda(EJEMPLO_COSTA)
    for z in cat["zonas"]["costeras"]:
        renglon(f"{nombre_zona(z)}: ")

    renglon()
    renglon("AREAS OCEANICAS:", negrita=True)
    ayuda(AYUDA_OCEANICAS)
    for z in cat["zonas"]["oceanicas"]:
        renglon(f"{nombre_zona(z)}:", negrita=True)
        renglon("ENTERA: ")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def zonas_del_template(cat: dict) -> list[str]:
    return [nombre_zona(z) for z in todas_las_zonas(cat)]
