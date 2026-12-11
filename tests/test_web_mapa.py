"""Páginas web del mapa con el pronóstico de cada zona (pedido del 10/12/2026).

pronostico_navegante_mapa.html: la estructura del que armaba el sistema viejo
(tests/ejemplos/modelo_pronostico_navegante_mapa.html, latin-1): imagen sectorizado.jpg con un
«image map» de círculos y el pronóstico en castellano e inglés en el «title» de cada uno.
pronostico_navegante_mapa_nuevo.html: la misma idea sobre el mapa de avisos de la app.
"""
import html
import json
import re
from pathlib import Path

from core import catalogo, envio, interpretar, render, web_mapa

CAT = catalogo.cargar()
EJ = Path(__file__).parent / "ejemplos"
MODELO = (EJ / "modelo_pronostico_navegante_mapa.html").read_bytes().decode("latin-1")


def boletin():
    p = Path(__file__).parent / "borradores" / "pronosticador_b_dictado.docx"
    texto = interpretar.leer_archivo(p.read_bytes(), p.name)
    b, _ = interpretar.a_boletin(CAT, interpretar.interpretar_texto(CAT, texto),
                                 {"fecha": "2026-12-08", "corrida": "00", "hielos": ""})
    return b


def _areas(pagina):
    return re.findall(r'<area shape="circle" coords="([\d,]+)"\s*href="#"\s*title="([^"]*)"', pagina)


def test_anterior_con_la_estructura_del_modelo():
    pagina = web_mapa.anterior(CAT, boletin())
    assert pagina.isascii()                                            # tildes, Ñ y º como referencias
    assert [c for c, _ in _areas(pagina)] == [c for c, _ in _areas(MODELO)]   # mismos círculos, mismo orden
    for fijo in ('<img src="pronos/imagenes/sectorizado.jpg" border="0" usemap="#Map">', '<map name="Map">',
                 'charset=iso-8859-1', '<img src="gifs/gacet.gif" width="12" height="16" border="0">',
                 'href="http://www3.smn.gov.ar/?mod=pron&amp;id=10"', 'href="http://weather.gmdss.org/"'):
        assert fijo in pagina, fijo
    assert html.unescape(re.search(r"<title>(.*)</title>", pagina)[1]) == "Servicio Meteorológico Nacional"
    assert "INFORME COMPLETO EN ESPA&#209;OL" in pagina


def test_anterior_texto_de_cada_circulo_como_el_viejo():
    b = boletin()
    titulos = {c: html.unescape(t) for c, t in _areas(web_mapa.anterior(CAT, b))}
    # Río de la Plata: interior y exterior en un mismo círculo; castellano, « » y después inglés
    rdp = titulos["305,136,10"]
    es, en = rdp.split("\n ", 1)
    assert es.startswith("RIO DE LA PLATA INTERIOR: ") and "\nRIO DE LA PLATA EXTERIOR: " in es
    assert en.startswith("INNER RIO DE LA PLATA: ") and "\nOUTER RIO DE LA PLATA: " in en and en.endswith("\n")
    # zona dividida: el nombre de la zona delante de cada parte, como «AREA NORTE (…) E DE 25W: …»
    norte = titulos["438,156,30"].split("\n")
    assert norte[0].startswith("AREA NORTE (35S- 40S Y 20W- 55W) E DE 30W: ")
    assert any(r.startswith("AREA NORTE (35S- 40S Y 20W- 55W) RESTO DEL AREA: ") for r in norte)
    assert any(r.startswith(" NORTH AREA (35S- 40S AND 20W- 55W) E OF 30W: ") for r in norte)
    # el texto es el mismo del boletín
    wwst01 = render.generar(CAT, b, "es")
    assert titulos["297,157,10"].split("\n")[0] in wwst01


def test_modelo_tiene_el_formato_que_se_reproduce():
    """El círculo de Río de la Plata del modelo junta interior y exterior, y el inglés arranca con « »."""
    rdp = dict(_areas(MODELO))["305,136,10"]
    assert rdp.startswith("RIO DE LA PLATA INTERIOR: ") and "\nRIO DE LA PLATA EXTERIOR: " in rdp
    assert "\n INNER RIO DE LA PLATA: " in rdp and rdp.endswith("\n")


def test_nuevo_mapa_con_texto_por_zona():
    b = boletin()
    pagina = web_mapa.nuevo(CAT, b)
    assert pagina.startswith("<!DOCTYPE html>") and pagina.isascii()
    assert "<svg" in pagina and pagina.count('class="zona"') == len(web_mapa.renglones_zonas(CAT, b))
    assert 'data-zona="norte"' in pagina and "<title>AREA NORTE (35S- 40S Y 20W- 55W) E DE 30W: " in pagina
    assert "VALIDO HASTA LAS 00:00 UTC DEL DIA 9-12-2026" in pagina
    datos = json.loads(re.search(r'<script type="application/json" id="textos">(.*?)</script>', pagina, re.S)[1])
    assert datos["rdp_int"]["en"][0].startswith("INNER RIO DE LA PLATA: ")
    assert '<a href="navegae.htm" target="_blank" rel="noopener">' in pagina   # va en un iframe: abre en otra pestaña
    assert "<dt>AREA NORTE (35S- 40S Y 20W- 55W)</dt>" in pagina and "<dd>E DE 30W: " in pagina


def test_envio_arma_las_paginas_del_mapa(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from core import almacen
    b = boletin()
    corrida = almacen.guardar(b, render.generar_todo(CAT, b))
    p = {a["nombre"]: a for a in envio.paquete(envio.cargar(), "web", corrida)}
    assert p["pronostico_navegante_mapa.html"]["datos"] == web_mapa.anterior(CAT, almacen.cargar(corrida)).encode()
    assert p["pronostico_navegante_mapa_nuevo.html"]["datos"].startswith(b"<!DOCTYPE html>")
    assert "pronostico_navegante_mapa2.html" not in p                      # es de Marambio: no se envía
