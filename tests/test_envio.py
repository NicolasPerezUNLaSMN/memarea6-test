"""Envío por FTP preparado: configuración, paquete y plan (sin conectarse a ningún servidor)."""
import pytest

from core import almacen, catalogo, envio, render
from test_modelo_301200 import boletin_301200

CAT = catalogo.cargar()
CONF = envio.cargar()


@pytest.fixture
def corrida(tmp_path, monkeypatch):
    """Un boletín archivado como emitido (el del 30/11), en un DATA_DIR temporal."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    for var in ("TXT_ENCODING", "TXT_NEWLINE", *(d["clave_env"] for d in CONF["destinos"].values())):
        monkeypatch.delenv(var, raising=False)
    b = boletin_301200()
    textos = render.generar_todo(CAT, b)
    almacen.guardar(b, textos)
    return almacen.nombre_base(b), textos


def test_configuracion_coherente_y_sin_contrasenas():
    texto = envio.RUTA.read_text(encoding="utf-8").lower()
    assert "password" not in texto and "clave:" not in texto          # solo el nombre de la variable
    assert set(CONF["destinos"]) == {"web", "wis", "intramet"}
    for d in CONF["destinos"].values():
        assert all(a in CONF["archivos"] for a in d["archivos"])
        assert d["clave_env"].startswith("ENVIO_")
    assert CONF["por_defecto"]["activo"] is False                       # nada se envía por defecto


def test_paquete_wis_son_los_textos_emitidos(corrida):
    nombre, textos = corrida
    p = {a["nombre"]: a for a in envio.paquete(CONF, "wis", nombre)}
    assert set(p) == {"BULLETINNAVTEX.txt", "BULLETINNAV.txt", "BOLETINNAV.txt"}
    assert p["BOLETINNAV.txt"]["datos"] == textos["es"].encode("utf-8")
    assert p["BULLETINNAV.txt"]["datos"] == textos["en"].encode("utf-8")
    assert p["BULLETINNAVTEX.txt"]["datos"] == textos["navtex"].encode("utf-8")


def test_paquete_usa_la_version_retocada(corrida):
    nombre, textos = corrida
    b = almacen.cargar(nombre)
    almacen.guardar_textos(b, {**textos, "es": textos["es"] + "RETOCADO\n"})
    p = {a["nombre"]: a for a in envio.paquete(CONF, "wis", nombre)}
    assert p["BOLETINNAV.txt"]["datos"].endswith(b"RETOCADO\n")


def test_codificacion_y_fin_de_linea_por_destino(corrida):
    nombre, _ = corrida
    conf = {**CONF, "destinos": {**CONF["destinos"], "wis": {**CONF["destinos"]["wis"],
                                                             "codificacion": "latin-1", "fin_de_linea": "crlf"}}}
    datos = {a["nombre"]: a["datos"] for a in envio.paquete(conf, "wis", nombre)}["BOLETINNAV.txt"]
    assert b"\r\n" in datos and b"\n" not in datos.replace(b"\r\n", b"")
    assert "º".encode("latin-1") in datos                                # «36º17S» en latin-1


def test_plan_dice_que_falta(corrida, monkeypatch):
    nombre, _ = corrida
    plan = {d["id"]: d for d in envio.plan(CONF, nombre)}
    assert not any(d["listo"] for d in plan.values())
    web = " ".join(plan["web"]["faltan"])
    assert "pronostico_navegante_mapa2.html" in web and "ENVIO_WEB_CLAVE" in web and "inactivo" in web
    assert "pronostico_navegante_mapa.html" not in web and "pronostico_navegante_mapa_nuevo.html" not in web
    assert "navegae.htm" not in web and "navegai.htm" not in web          # las páginas de texto ya se arman
    assert "mapa_avisos.svg" not in web and "mapa_avisos_polar.svg" not in web   # los mapas SVG también
    # WIS solo lleva textos: con contraseña y activo, queda listo
    monkeypatch.setenv("ENVIO_WIS_CLAVE", "prueba")
    conf = {**CONF, "destinos": {**CONF["destinos"], "wis": {**CONF["destinos"]["wis"], "activo": True}}}
    wis = next(d for d in envio.plan(conf, nombre) if d["id"] == "wis")
    assert wis["listo"] and wis["faltan"] == []


def test_enviar_todavia_no_existe(corrida):
    with pytest.raises(NotImplementedError):
        envio.enviar(CONF, corrida[0])


def test_accesos_a_plataformas_de_transmision():
    """Iridium GMDSS e Inmarsat MSDS: accesos en «Resultado» (la app no se conecta a ellas)."""
    urls = {p["nombre"]: p["url"] for p in envio.cargar()["plataformas"]}
    assert urls == {"Iridium GMDSS": "https://gmdss.iridium.com/#/",
                    "Inmarsat MSDS": "https://msds.portal.inmarsat.com/msds/"}


def test_mapa_svg_para_la_web(corrida):
    """El mapa de avisos va a la web como SVG, igual al de la pestaña «Mapa» (pedido del 03/12/2026)."""
    from core import mapa
    nombre, _ = corrida
    p = {a["nombre"]: a for a in envio.paquete(CONF, "web", nombre)}
    assert p["mapa_avisos.svg"]["datos"] == mapa.svg(CAT, almacen.cargar(nombre)).encode("utf-8")
    assert p["mapa_avisos.svg"]["datos"].startswith(b"<svg")
    # y en sector polar (pedido del 09/12/2026: los dos disponibles)
    assert p["mapa_avisos_polar.svg"]["datos"] == mapa.svg(CAT, almacen.cargar(nombre), tipo="polar").encode("utf-8")
    assert "ANTÁRTIDA" in p["mapa_avisos_polar.svg"]["datos"].decode("utf-8")
