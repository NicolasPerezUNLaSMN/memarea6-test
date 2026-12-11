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
    assert "password" not in texto and "clave:" not in texto  # solo el nombre de la variable
    assert set(CONF["destinos"]) == {"web", "wis", "intramet"}
    for d in CONF["destinos"].values():
        assert all(a in CONF["archivos"] for a in d["archivos"])
        assert d["clave_env"].startswith("ENVIO_")
    assert CONF["por_defecto"]["activo"] is False  # nada se envía por defecto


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
    conf = {
        **CONF,
        "destinos": {
            **CONF["destinos"],
            "wis": {**CONF["destinos"]["wis"], "codificacion": "latin-1", "fin_de_linea": "crlf"},
        },
    }
    datos = {a["nombre"]: a["datos"] for a in envio.paquete(conf, "wis", nombre)}["BOLETINNAV.txt"]
    assert b"\r\n" in datos and b"\n" not in datos.replace(b"\r\n", b"")
    assert "º".encode("latin-1") in datos  # «36º17S» en latin-1


def test_plan_dice_que_falta(corrida, monkeypatch):
    nombre, _ = corrida
    plan = {d["id"]: d for d in envio.plan(CONF, nombre)}
    assert not any(d["listo"] for d in plan.values())
    web = " ".join(plan["web"]["faltan"])
    assert "ENVIO_WEB_CLAVE" in web and "desactivado" in web
    assert len(plan["web"]["faltan"]) == 2 and len(plan["wis"]["faltan"]) == 2
    assert any("Carpeta del servidor" in f for f in plan["intramet"]["faltan"])  # ruta: null
    assert not any("Carpeta" in f for f in plan["wis"]["faltan"])
    assert "pronostico_navegante_mapa.html" not in web and "pronostico_navegante_mapa_nuevo.html" not in web
    assert "navegae.htm" not in web and "navegai.htm" not in web  # las páginas de texto ya se arman
    assert "mapa_avisos.svg" not in web and "mapa_avisos_polar.svg" not in web  # los mapas SVG también
    # WIS solo lleva textos: con contraseña y activo, falta solo el interruptor general del ambiente
    monkeypatch.setenv("ENVIO_WIS_CLAVE", "prueba")
    conf = {**CONF, "destinos": {**CONF["destinos"], "wis": {**CONF["destinos"]["wis"], "activo": True}}}
    wis = next(d for d in envio.plan(conf, nombre) if d["id"] == "wis")
    assert not wis["listo"] and wis["faltan"] == [
        "Envío desactivado a propósito (ENVIO_HABILITADO no es true en este ambiente) hasta que se implemente el envío."
    ]
    # …y con ENVIO_HABILITADO=true (solo válido en producción), queda listo
    monkeypatch.setenv("ENVIO_HABILITADO", "true")
    wis = next(d for d in envio.plan(conf, nombre) if d["id"] == "wis")
    assert wis["listo"] and wis["faltan"] == []


def test_enviar_todavia_no_existe(corrida):
    with pytest.raises(NotImplementedError):
        envio.enviar(CONF, corrida[0])


def test_accesos_a_plataformas_de_transmision():
    """Iridium GMDSS e Inmarsat MSDS: accesos en «Resultado» (la app no se conecta a ellas)."""
    urls = {p["nombre"]: p["url"] for p in envio.cargar()["plataformas"]}
    assert urls == {
        "Iridium GMDSS": "https://gmdss.iridium.com/#/",
        "Inmarsat MSDS": "https://msds.portal.inmarsat.com/msds/",
    }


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


def test_nombres_de_archivo_por_destino():
    """Los nombres los leen otros sistemas (confirmados el 10/12/2026): no se cambian sin acordarlo."""
    d = CONF["destinos"]
    assert (d["web"]["host"], d["web"]["ruta"], d["web"]["usuario"]) == (
        "www3.smn.gob.ar",
        "/var/www/htdocs/pronosticos/",
        "interdpd",
    )
    assert {
        "navegae.htm",
        "navegai.htm",
        "pronostico_navegante_mapa.html",
        "pronostico_navegante_mapa_nuevo.html",
    } <= set(d["web"]["archivos"])
    assert (d["wis"]["host"], d["wis"]["ruta"], d["wis"]["usuario"]) == ("wis1.smn.gob.ar", "/", "crtba")
    assert d["wis"]["archivos"] == ["BULLETINNAVTEX.txt", "BULLETINNAV.txt", "BOLETINNAV.txt"]
    assert (d["intramet"]["host"], d["intramet"]["usuario"], d["intramet"]["pasivo"]) == (
        "intramet.smn.gob.ar",
        "navegante",
        True,
    )


def test_mapa2_de_marambio_nunca_se_envia():
    """pronostico_navegante_mapa2.html lo genera y sube Marambio con el sistema anterior (10/12/2026):
    si meMareaVI lo mandara, pisaría el de ellos."""
    assert "pronostico_navegante_mapa2.html" not in CONF["archivos"]
    assert all("pronostico_navegante_mapa2.html" not in d["archivos"] for d in CONF["destinos"].values())


def test_simulacro_zip(corrida):
    import io
    import zipfile

    nombre, textos = corrida
    z = zipfile.ZipFile(io.BytesIO(envio.simulacro(CONF, nombre)))
    assert z.read("wis/BOLETINNAV.txt") == textos["es"].encode("utf-8")
    assert "web/navegae.htm" in z.namelist()
    leeme = z.read("web/LEEME.txt").decode("utf-8")
    assert "interdpd@www3.smn.gob.ar:21/var/www/htdocs/pronosticos/" in leeme and "ENVIO_WEB_CLAVE" in leeme


class FTPFalso:
    """Imita ftplib.FTP y anota lo que se le pide; cualquier subida o borrado hace fallar el test."""

    llamadas: list = []
    clave_buena = "buena"
    archivos = ["BOLETINNAV.txt", "otro.txt"]

    def __init__(self):
        FTPFalso.llamadas = []

    def connect(self, host, port, timeout):
        self.llamadas.append(("connect", host, port))
        return "220 hola"

    def login(self, usuario, clave):
        self.llamadas.append(("login", usuario))
        if clave != self.clave_buena:
            raise ftplib.error_perm("530 Login incorrect.")
        return "230 ok"

    def set_pasv(self, v):
        self.llamadas.append(("pasv", v))

    def cwd(self, ruta):
        self.llamadas.append(("cwd", ruta))

    def pwd(self):
        return "/"

    def nlst(self):
        return list(self.archivos)

    def quit(self):
        self.llamadas.append(("quit",))

    def close(self):
        pass

    def __getattr__(self, nombre):  # storbinary, rename, delete…: prohibido en la prueba
        raise AssertionError(f"La prueba de conexión no puede usar {nombre}")


import ftplib  # noqa: E402


def test_probar_conexion_no_sube_nada(monkeypatch):
    monkeypatch.delenv("ENVIO_WIS_CLAVE", raising=False)
    r = envio.probar_conexion(CONF, "wis", "buena", ftp_cls=FTPFalso)
    assert r["ok"] and r["carpeta"] == "/"
    assert r["presentes"] == ["BOLETINNAV.txt"] and r["ausentes"] == ["BULLETINNAVTEX.txt", "BULLETINNAV.txt"]
    assert [c[0] for c in FTPFalso.llamadas] == ["connect", "login", "pasv", "cwd", "quit"]


def test_probar_conexion_informa_errores(monkeypatch):
    monkeypatch.delenv("ENVIO_INTRAMET_CLAVE", raising=False)
    sin_clave = envio.probar_conexion(CONF, "intramet", ftp_cls=FTPFalso)
    assert not sin_clave["ok"] and "ENVIO_INTRAMET_CLAVE" in sin_clave["pasos"][-1]["detalle"]
    assert FTPFalso.llamadas[-1] == ("quit",)
    mala = envio.probar_conexion(CONF, "intramet", "mala", ftp_cls=FTPFalso)
    assert not mala["ok"] and "530" in mala["pasos"][-1]["detalle"]
    # la clave de la variable de entorno también sirve; intramet no tiene ruta: se queda en la carpeta inicial
    monkeypatch.setenv("ENVIO_INTRAMET_CLAVE", "buena")
    r = envio.probar_conexion(CONF, "intramet", ftp_cls=FTPFalso)
    assert r["ok"] and ("cwd", None) not in FTPFalso.llamadas and not any(c[0] == "cwd" for c in FTPFalso.llamadas)
