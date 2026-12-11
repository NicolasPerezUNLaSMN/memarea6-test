"""Envío de los boletines por FTP (preparado, TODAVÍA NO ENVÍA).

Destinos y archivos en config/envio.yaml (web pública, WMO/WIS, INTRAMET).
Lo que ya funciona, sin conectarse a nada:

- paquete(): los archivos de cada destino con su nombre final
  (BOLETINNAV.txt, BULLETINNAV.txt, BULLETINNAVTEX.txt…), armados desde el
  ARCHIVO de boletines, o sea exactamente lo emitido (incluida la versión
  retocada en pantalla), con la codificación y el fin de línea del destino.
  También navegae.htm / navegai.htm y los mapas de avisos en SVG (mapa_avisos.svg y,
  en sector polar, mapa_avisos_polar.svg).
- plan(): por destino, qué archivos están listos y qué falta (mapas HTML todavía
  sin formato, contraseña no configurada, destino inactivo).
- simulacro(): un .zip con lo que se subiría a cada destino, para revisarlo.
- probar_conexion(): entra al servidor, va a la carpeta, lista y sale, sin subir
  nada; dice qué archivos del destino ya están ahí con el mismo nombre.

Lo que falta es enviar() (ver su docstring): el enganche es el botón «Enviar»
de la pestaña «Boletín», que se habilitaría solo con un boletín archivado.
"""

import ftplib
import io
import os
import zipfile
from pathlib import Path

import yaml

from . import almacen, catalogo, entorno, logs, mapa, render, web_mapa

log = logs.logger(__name__)

RUTA = Path(__file__).resolve().parent.parent / "config" / "envio.yaml"
TEXTOS = {"es", "en", "navtex"}  # orígenes que ya existen en el archivo de boletines
HTML = {"html_es": "es", "html_en": "en"}  # páginas web: se arman del texto archivado (render.html)


def cargar(ruta: Path = RUTA) -> dict:
    with open(ruta, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _ajustes(conf: dict, dest: dict) -> dict:
    return {**conf.get("por_defecto", {}), **{k: v for k, v in dest.items() if v is not None}}


def codificar(texto: str, codificacion: str | None, fin_de_linea: str | None) -> bytes:
    codificacion = codificacion or os.getenv("TXT_ENCODING", "utf-8")
    fin_de_linea = (fin_de_linea or os.getenv("TXT_NEWLINE", "lf")).lower()
    if fin_de_linea == "crlf":
        texto = texto.replace("\r\n", "\n").replace("\n", "\r\n")
    return texto.encode(codificacion, errors="replace")


def paquete(conf: dict, destino: str, corrida: str) -> list[dict]:
    """Archivos de un destino para una corrida archivada («20261201_12Z»).

    Cada uno: {nombre, origen, datos (bytes o None), motivo (por qué no está listo)}.
    """
    dest = conf["destinos"][destino]
    aj = _ajustes(conf, dest)
    textos = almacen.textos(corrida)  # {'es': (archivo, texto), …}: lo emitido
    out = []
    for nombre in dest["archivos"]:
        origen = conf["archivos"][nombre]["origen"]
        if origen in TEXTOS and origen in textos:
            datos, motivo = codificar(textos[origen][1], aj.get("codificacion"), aj.get("fin_de_linea")), ""
        elif origen in HTML and HTML[origen] in textos:
            pagina = render.html(catalogo.cargar(), textos[HTML[origen]][1], HTML[origen])
            datos, motivo = codificar(pagina, aj.get("codificacion"), aj.get("fin_de_linea")), ""
        elif origen in ("html_mapa", "html_mapa_nuevo"):  # páginas del mapa con texto por zona (web_mapa)
            try:
                b = almacen.cargar(corrida)
                pagina = (web_mapa.anterior if origen == "html_mapa" else web_mapa.nuevo)(catalogo.cargar(), b)
                datos, motivo = codificar(pagina, aj.get("codificacion"), aj.get("fin_de_linea")), ""
            except FileNotFoundError:
                datos, motivo = None, "La corrida no tiene los datos archivados (.json)."
        elif origen in ("mapa_svg", "mapa_svg_polar"):  # los mapas de la pestaña «Mapa», desde los datos archivados
            try:
                tipo = "polar" if origen == "mapa_svg_polar" else "rectangular"
                datos, motivo = mapa.svg(catalogo.cargar(), almacen.cargar(corrida), tipo=tipo).encode("utf-8"), ""
            except FileNotFoundError:
                datos, motivo = None, "La corrida no tiene los datos archivados (.json)."
        elif origen in TEXTOS or origen in HTML:
            datos, motivo = None, "La corrida no tiene este texto archivado."
        else:
            datos, motivo = None, "Todavía no se genera: falta definir qué contiene (ver docs/DESARROLLO.md)."
        out.append({"nombre": nombre, "origen": origen, "datos": datos, "motivo": motivo})
    return out


def plan(conf: dict, corrida: str) -> list[dict]:
    """Qué se mandaría a cada destino y qué falta. No se conecta a nada."""
    out = []
    for did, dest in conf["destinos"].items():
        aj = _ajustes(conf, dest)
        archivos = paquete(conf, did, corrida)
        faltan = [f"{a['nombre']}: {a['motivo']}" for a in archivos if a["datos"] is None]
        if not dest.get("ruta"):
            faltan.append(
                "Carpeta del servidor sin confirmar (ruta en config/envio.yaml; "
                "«Probar conexión» muestra en cuál entra el usuario)."
            )
        if not os.getenv(dest["clave_env"]):
            faltan.append(f"Contraseña: falta la variable {dest['clave_env']}.")
        apagado = [] if aj.get("activo") else ["activo: false en config/envio.yaml"]
        if not entorno.envio_habilitado():
            apagado.append("ENVIO_HABILITADO no es true en este ambiente")
        if apagado:
            faltan.append(f"Envío desactivado a propósito ({' y '.join(apagado)}) hasta que se implemente el envío.")
        out.append(
            {
                "id": did,
                "nombre": dest["nombre"],
                "host": dest["host"],
                "puerto": aj.get("puerto", 21),
                "ruta": dest.get("ruta"),
                "usuario": dest["usuario"],
                "pasivo": aj.get("pasivo", True),
                "archivos": archivos,
                "faltan": faltan,
                "listo": not faltan,
            }
        )
    return out


def simulacro(conf: dict, corrida: str) -> bytes:
    """Un .zip con una carpeta por destino y, adentro, los archivos tal cual se subirían
    (nombre final, codificación y fin de línea del destino). No se conecta a nada."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for d in plan(conf, corrida):
            for a in d["archivos"]:
                if a["datos"] is not None:
                    z.writestr(f"{d['id']}/{a['nombre']}", a["datos"])
            z.writestr(
                f"{d['id']}/LEEME.txt",
                f"{d['nombre']}: ftp://{d['usuario']}@{d['host']}:{d['puerto']}{d['ruta'] or '(carpeta inicial)'}\n"
                f"Modo pasivo: {'sí' if d['pasivo'] else 'no'}\n"
                f"Archivos: {', '.join(a['nombre'] for a in d['archivos'])}\n"
                + ("Falta:\n" + "".join(f"- {f}\n" for f in d["faltan"]) if d["faltan"] else "Listo.\n"),
            )
    return buf.getvalue()


def probar_conexion(
    conf: dict, destino: str, clave: str | None = None, timeout: float = 15, ftp_cls=ftplib.FTP
) -> dict:
    """Prueba de conexión a un destino: conecta, entra, va a la carpeta, lista y sale.

    NO sube, no renombra ni borra nada. La contraseña sale de `clave` (escrita en la app,
    no se guarda) o de la variable de entorno del destino. Devuelve
    {ok, pasos: [{paso, ok, detalle}], carpeta, presentes, ausentes}: «presentes» son los
    archivos del destino que ya están en el servidor (con el mismo nombre), útil para
    confirmar que la carpeta y los nombres son los que usaba el sistema anterior.
    """
    dest = conf["destinos"][destino]
    aj = _ajustes(conf, dest)
    clave = clave or os.getenv(dest["clave_env"])
    pasos: list[dict] = []
    res = {"ok": False, "pasos": pasos, "carpeta": None, "presentes": [], "ausentes": []}

    def paso(nombre, f):
        try:
            detalle = f()
        except Exception as e:  # noqa: BLE001 — se informa cualquier error
            pasos.append({"paso": nombre, "ok": False, "detalle": f"{type(e).__name__}: {e}"})
            log.warning("Prueba de conexión %s: %s → falló (%s: %s)", destino, nombre, type(e).__name__, e)
            return None, False
        pasos.append({"paso": nombre, "ok": True, "detalle": detalle or ""})
        log.info("Prueba de conexión %s: %s → bien", destino, nombre)
        return detalle, True

    ftp = ftp_cls()
    _, ok = paso(
        f"Conectar a {dest['host']}:{aj.get('puerto', 21)}",
        lambda: ftp.connect(dest["host"], int(aj.get("puerto", 21)), timeout=timeout),
    )
    if not ok:
        return res
    try:
        if not clave:
            pasos.append(
                {
                    "paso": f"Entrar como {dest['usuario']}",
                    "ok": False,
                    "detalle": f"Falta la contraseña (variable {dest['clave_env']} o escribirla para la prueba). "
                    "El servidor responde: la red llega.",
                }
            )
            log.warning("Prueba de conexión %s: falta la contraseña (%s)", destino, dest["clave_env"])
            return res
        _, ok = paso(f"Entrar como {dest['usuario']}", lambda: ftp.login(dest["usuario"], clave))
        if not ok:
            return res
        ftp.set_pasv(bool(aj.get("pasivo", True)))
        if dest.get("ruta"):
            _, ok = paso(f"Ir a la carpeta {dest['ruta']}", lambda: ftp.cwd(dest["ruta"]))
            if not ok:
                return res
        res["carpeta"], _ = paso("Carpeta actual", ftp.pwd)
        nombres, ok = paso(
            f"Listar la carpeta (modo {'pasivo' if aj.get('pasivo', True) else 'activo'})", lambda: ftp.nlst()
        )
        if not ok:
            return res
        pasos[-1]["detalle"] = f"{len(nombres)} elementos"
        hay = {n.rsplit("/", 1)[-1] for n in nombres}
        res["presentes"] = [a for a in dest["archivos"] if a in hay]
        res["ausentes"] = [a for a in dest["archivos"] if a not in hay]
        res["ok"] = True
        return res
    finally:
        try:
            ftp.quit()
        except Exception:  # noqa: BLE001
            ftp.close()


def enviar(conf: dict, corrida: str, destinos: list[str] | None = None) -> list[dict]:
    """NO IMPLEMENTADO. Especificación para cuando se haga:

    0. Solo si entorno.envio_habilitado() (ENVIO_HABILITADO=true, que solo se acepta con
       ENTORNO=produccion: en desarrollo y testing nunca se envía) y el destino tiene activo: true.
    1. Solo para una corrida archivada (sin errores) y con confirmación del usuario.
    2. Por destino activo y listo (plan()): ftplib.FTP(host, puerto, timeout=30),
       login(usuario, os.environ[clave_env]), set_pasv(pasivo), cwd(ruta).
    3. Cada archivo se sube con un nombre temporal («.tmp_<nombre>») y después se
       renombra al definitivo, para que el que lo lee nunca encuentre uno a medias.
       Se verifica el tamaño con size().
    4. Un destino que falla no frena a los otros; se reintenta una vez.
    5. Cada intento queda en DATA_DIR/envios/envios_AAAA.csv (corrida, destino,
       archivo, bytes, resultado, error, usuario, fecha y hora UTC) y la app
       muestra el resultado por destino.
    6. Los tests usan un servidor FTP falso (pyftpdlib) o un mock de ftplib;
       nunca los servidores reales.
    7. Cada envío se registra también en el log (destino, archivo, bytes, resultado), sin la contraseña.
    La guía de desarrollo del SMN pide SFTP en vez de FTP plano (sin cifrar): si un destino no lo
    admite, se usa FTP como excepción documentada (docs/decisiones/0012-envio-por-ftp.md).
    """
    raise NotImplementedError("El envío por FTP todavía no está implementado (ver core/envio.py).")
