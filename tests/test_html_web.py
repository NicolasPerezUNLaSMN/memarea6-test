"""Páginas web navegae.htm / navegai.htm con el formato del sistema anterior.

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
        assert render.html(CAT, _texto_desde(modelo, lang), lang) == modelo, nombre


def test_html_desde_los_modelos_finales():
    es = render.html(CAT, (EJ / "modelo_WWST01_020000.txt").read_text(encoding="utf-8"), "es")
    assert es.startswith("<html><head /><body><p>WWST01 SABM 020000<p>1:31:06:01:00<p>SEGURIDAD<p>")
    assert "<p>INFORMACION DE HIELOS MARINOS Y TEMPANOS SUMINISTRADA POR EL SHN,\nPRESION EN HPA, " in es
    assert es.endswith("<p><p>-----------------------------------------------------------------<p>NNNN=<p>\n")
    en = render.html(CAT, (EJ / "modelo_WWST02_020000.txt").read_text(encoding="utf-8"), "en")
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
    assert arch["navegae.htm"]["datos"] and arch["navegae.htm"]["datos"].startswith(b"<html><head /><body><p>WWST01")
    assert arch["navegai.htm"]["datos"].startswith(b"<p><p>WWST02")
