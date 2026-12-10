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

Lo que falta es enviar() (ver su docstring): el enganche es el botón «Enviar»
de la pestaña «Boletín», que se habilitaría solo con un boletín archivado.
"""
import os
from pathlib import Path

import yaml

from . import almacen, catalogo, mapa, render, web_mapa

RUTA = Path(__file__).resolve().parent.parent / "config" / "envio.yaml"
TEXTOS = {"es", "en", "navtex"}          # orígenes que ya existen en el archivo de boletines
HTML = {"html_es": "es", "html_en": "en"}   # páginas web: se arman del texto archivado (render.html)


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
    textos = almacen.textos(corrida)          # {'es': (archivo, texto), …}: lo emitido
    out = []
    for nombre in dest["archivos"]:
        origen = conf["archivos"][nombre]["origen"]
        if origen in TEXTOS and origen in textos:
            datos, motivo = codificar(textos[origen][1], aj.get("codificacion"), aj.get("fin_de_linea")), ""
        elif origen in HTML and HTML[origen] in textos:
            pagina = render.html(catalogo.cargar(), textos[HTML[origen]][1], HTML[origen])
            datos, motivo = codificar(pagina, aj.get("codificacion"), aj.get("fin_de_linea")), ""
        elif origen in ("html_mapa", "html_mapa_nuevo"):   # páginas del mapa con texto por zona (web_mapa)
            try:
                b = almacen.cargar(corrida)
                pagina = (web_mapa.anterior if origen == "html_mapa" else web_mapa.nuevo)(catalogo.cargar(), b)
                datos, motivo = codificar(pagina, aj.get("codificacion"), aj.get("fin_de_linea")), ""
            except FileNotFoundError:
                datos, motivo = None, "La corrida no tiene los datos archivados (.json)."
        elif origen in ("mapa_svg", "mapa_svg_polar"):   # los mapas de la pestaña «Mapa», desde los datos archivados
            try:
                tipo = "polar" if origen == "mapa_svg_polar" else "rectangular"
                datos, motivo = mapa.svg(catalogo.cargar(), almacen.cargar(corrida), tipo=tipo).encode("utf-8"), ""
            except FileNotFoundError:
                datos, motivo = None, "La corrida no tiene los datos archivados (.json)."
        elif origen in TEXTOS or origen in HTML:
            datos, motivo = None, "La corrida no tiene este texto archivado."
        else:
            datos, motivo = None, "Todavía no se genera (falta el formato del sistema anterior)."
        out.append({"nombre": nombre, "origen": origen, "datos": datos, "motivo": motivo})
    return out


def plan(conf: dict, corrida: str) -> list[dict]:
    """Qué se mandaría a cada destino y qué falta. No se conecta a nada."""
    out = []
    for did, dest in conf["destinos"].items():
        aj = _ajustes(conf, dest)
        archivos = paquete(conf, did, corrida)
        faltan = [f"{a['nombre']}: {a['motivo']}" for a in archivos if a["datos"] is None]
        if not os.getenv(dest["clave_env"]):
            faltan.append(f"Falta la contraseña (variable {dest['clave_env']}).")
        if not aj.get("activo"):
            faltan.append("Destino inactivo (activo: false en config/envio.yaml).")
        out.append({"id": did, "nombre": dest["nombre"], "host": dest["host"], "puerto": aj.get("puerto", 21),
                    "ruta": dest["ruta"], "usuario": dest["usuario"], "pasivo": aj.get("pasivo", True),
                    "archivos": archivos, "faltan": faltan, "listo": not faltan})
    return out


def enviar(conf: dict, corrida: str, destinos: list[str] | None = None) -> list[dict]:
    """NO IMPLEMENTADO. Especificación para cuando se haga:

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
    """
    raise NotImplementedError("El envío por FTP todavía no está implementado (ver core/envio.py).")
