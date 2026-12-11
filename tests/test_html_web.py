"""Páginas web navegae.htm / navegai.htm: el formato del sistema anterior (el de uso) y el opcional por secciones.

Modelos: lo que generó el sistema anterior el 02/12/2026 12 UTC (tests/ejemplos/modelo_navega*_021200.htm).
Se compara solo la forma (prefijo, <p> por renglón, encabezado juntado, renglón vacío antes del separador,
final); el contenido sale del texto final del boletín, que es el que manda.
"""
from pathlib import Path

from core import catalogo, envio, render

CAT = catalogo.cargar()
EJ = Path(__file__).parent / "ejemplos"


def _texto_desde(modelo: str, lang: str) -> str:
    """Texto plano del boletín que hay dentro de un HTML del sistema anterior."""
    hc = CAT["html"][lang]
    cuerpo = modelo[len(hc["prefijo"]):-len(hc["sufijo"])].replace("<p></p>", "<p><p>")
    return "\n".join(cuerpo.split("<p>")[1:]) + "\n"


def test_reproduce_los_html_del_sistema_anterior():
    for nombre, lang in (("modelo_navegae_021200.htm", "es"), ("modelo_navegai_021200.htm", "en")):
        modelo = (EJ / nombre).read_text(encoding="utf-8")
        assert render.html(CAT, _texto_desde(modelo, lang), lang, "anterior") == modelo, nombre


def test_html_desde_los_modelos_finales():
    es = render.html(CAT, (EJ / "modelo_WWST01_020000.txt").read_text(encoding="utf-8"), "es", "anterior")
    assert es.startswith("<html><head /><body><p>WWST01 SABM 020000<p>1:31:06:01:00<p>SEGURIDAD<p>")
    assert "<p>INFORMACION DE HIELOS MARINOS Y TEMPANOS SUMINISTRADA POR EL SHN,\nPRESION EN HPA, " in es
    assert es.endswith("<p><p>-----------------------------------------------------------------<p>NNNN=<p>\n")
    en = render.html(CAT, (EJ / "modelo_WWST02_020000.txt").read_text(encoding="utf-8"), "en", "anterior")
    assert en.startswith("<p><p>WWST02 SABM 020000<p>")
    assert "<p>SEA ICE AND ICEBERGS ISSUED BY SHN\nPRESSURE HPA\nBEAUFORT SCALE WINDS.<p>PART 1 GALE WARNING:" in en
    assert en.endswith("<p></p>-----------------------------------------------------------------<p>NNNN=<p>\n")
    assert " <p>" not in en and "\x01" not in render.html(CAT, "\x01" + "WWST02 X\n", "en")   # sin espacios finales ni SOH


def test_envio_arma_los_html(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from core import almacen
    d = almacen.carpeta()
    d.mkdir(parents=True, exist_ok=True)
    for k, f in (("WWST01", "modelo_WWST01_020000.txt"), ("WWST02", "modelo_WWST02_020000.txt")):
        (d / f"20261202_00Z_{k}_SABM_020000.txt").write_bytes((EJ / f).read_bytes())
    conf = envio.cargar()
    destino = next(n for n, x in conf["destinos"].items() if "navegae.htm" in x["archivos"])
    arch = {a["nombre"]: a for a in envio.paquete(conf, destino, "20261202_00Z")}
    # formato del sistema anterior (11/12/2026: el de secciones rompió un proceso que lee estos archivos)
    assert CAT["html"]["formato"] == "anterior"
    assert arch["navegae.htm"]["datos"] and arch["navegae.htm"]["datos"].startswith(b"<html><head /><body><p>WWST01")
    assert arch["navegai.htm"]["datos"].startswith(b"<p><p>WWST02")
    es = render.html(CAT, (EJ / "modelo_WWST01_020000.txt").read_text(encoding="utf-8"), "es")
    assert arch["navegae.htm"]["datos"] == es.encode("utf-8")


# ------------------------------------- formato por secciones (10/12/2026; opcional desde el 11/12/2026)
def test_secciones_estructura_y_mismo_texto():
    import html as h
    import re

    from ayudas import hielos_al_final
    txt = hielos_al_final((EJ / "modelo_WWST01_301200.txt").read_text(encoding="utf-8"))
    es = render.html(CAT, txt, "es", "secciones")
    assert es.startswith('<!DOCTYPE html>\n<html lang="es">') and es.endswith("</html>\n")
    assert "<h1>BOLETIN METEOROLOGICO PARA NAVEGANTES - METAREA 6</h1>" in es
    assert re.findall(r"<h2>(.*?)</h2>", es) == [
        "1 PARTE AVISO DE TEMPORAL:", "2 PARTE SINOPSIS GENERAL A LAS 09:00UTC",
        "3 PARTE PRONOSTICO DE LAS 12:00 UTC VALIDO HASTA LAS 12:00 UTC DEL DIA 1-12-2026"]
    assert re.findall(r"<h3>(.*?)</h3>", es) == ["INFORME DE HIELOS MARINOS Y TEMPANOS 291400 UTC",
                                                 "ZONAS COSTERAS", "AREAS OCEANICAS"]
    assert "<dt>AVISO 494</dt>" in es
    assert "<li>DEPRESION 998HPA 53S 36W MOV E WKN EXTIENDE CFNT EN 53S 36W 45S 53W 39S 64W</li>" in es
    assert es.index("<li>EJE DE CU") < es.index("<h3>INFORME DE HIELOS")       # hielos después de los sistemas
    assert "<pre>1.LIMITE DE HIELO MARINO\n5417S 02000W" in es
    assert "291400 UTC 1.LIMITE" not in es                       # el resumen en un renglón no se repite
    assert "CU&#209;A" in es and es.isascii()                    # Ñ como referencia: no depende de la codificación
    # no se pierde ninguna palabra del boletín (salvo el resumen de hielos, la raya y NNNN=)
    plano = h.unescape(re.sub(r"<[^>]+>", " ", es.split("<body>")[1]))
    for r in txt.split("\n"):
        r = r.strip()
        if r and not r.startswith(("291400 UTC 1.", "-----", "NNNN")):
            for palabra in r.split():
                assert palabra.rstrip(":") in plano, (palabra, r)      # «AVISO 494:» → título sin «:»


def test_secciones_ingles_y_zona_dividida():
    en = render.html(CAT, (EJ / "modelo_WWST02_020000.txt").read_text(encoding="utf-8"), "en", "secciones")
    assert '<html lang="en">' in en and "<h2>PART 1 GALE WARNING:</h2>" in en and "<h3>OCEANIC AREAS</h3>" in en
    assert "PRESSURE HPA<br>" in en
    assert "<dd><b>E OF 30W:</b> NW 5/6 WITH GUSTS" in en and "<dd><b>REST OF THE AREA:</b>" in en


def test_secciones_sin_avisos_y_sin_hielos():
    txt = ("WWST01 SABM 101200\nBOLETIN METEOROLOGICO PARA NAVEGANTES - METAREA 6 -\n10-12-2026, 12:00 UTC.\n"
           "1 PARTE\nNO HAY AVISOS\n\n\n2 PARTE SINOPSIS GENERAL A LAS 09:00UTC\nANTICICLON 1020HPA 38S 40W MOV E\n")
    es = render.html(CAT, txt, "es", "secciones")
    assert "<h2>1 PARTE</h2>\n<p>NO HAY AVISOS</p>" in es and "<h3>" not in es
