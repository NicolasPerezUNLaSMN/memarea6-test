"""Lectura del archivo .env al correr con «streamlit run» (Docker ya lo lee con env_file).

Formato simple: CLAVE=valor por renglón; se ignoran los renglones vacíos, los que
empiezan con # y los valores vacíos. Las comillas que rodean el valor se sacan.
Nunca pisa una variable que ya existe: lo definido en la terminal o por Docker manda.
"""

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent  # carpeta del repositorio


def cargar_env(ruta: Path | None = None) -> list[str]:
    """Carga el .env (por defecto el de la raíz del repositorio). Devuelve las claves que cargó."""
    ruta = ruta or RAIZ / ".env"
    if not ruta.is_file():
        return []
    cargadas = []
    for renglon in ruta.read_text(encoding="utf-8-sig").splitlines():
        renglon = renglon.strip()
        if not renglon or renglon.startswith("#") or "=" not in renglon:
            continue
        clave, valor = (p.strip() for p in renglon.split("=", 1))
        if clave.startswith("export "):
            clave = clave[len("export ") :].strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        if clave and valor and clave not in os.environ:
            os.environ[clave] = valor
            cargadas.append(clave)
    return cargadas


# Ambientes (guía de desarrollo del SMN, 8.5 y 8.8): la misma versión corre en desarrollo,
# testing y producción; lo único que cambia es el .env de cada máquina.
AMBIENTES = ("desarrollo", "testing", "produccion")
NIVELES_LOG = ("DEBUG", "INFO", "WARNING", "ERROR")


def ambiente() -> str:
    """ENTORNO: desarrollo, testing o produccion. Vacío si no se definió (no se muestra franja)."""
    return os.getenv("ENTORNO", "").strip().lower()


def envio_habilitado() -> bool:
    """ENVIO_HABILITADO: interruptor general del envío por FTP. Apagado salvo «true» explícito."""
    return os.getenv("ENVIO_HABILITADO", "false").strip().lower() == "true"


def validar() -> list[str]:
    """Revisa al arrancar que las variables tengan valores posibles. Devuelve los errores (vacía si está bien).

    No hay variables obligatorias: todas tienen un valor por defecto seguro. Lo que se controla es que
    un valor mal escrito no haga arrancar la app con una configuración distinta de la que se quiso.
    """
    errores = []

    def una_de(nombre, posibles, defecto):
        valor = os.getenv(nombre, defecto).strip()
        if valor.lower() not in [p.lower() for p in posibles]:
            errores.append(f"{nombre}={valor!r}: tiene que ser {' o '.join(posibles)}.")

    una_de("ENTORNO", ("", *AMBIENTES), "")
    una_de("INTERPRETE", ("reglas", "ia"), "reglas")
    una_de("TXT_NEWLINE", ("lf", "crlf"), "lf")
    una_de("ENVIO_HABILITADO", ("true", "false"), "false")
    una_de("LOG_LEVEL", NIVELES_LOG, "INFO")
    codificacion = os.getenv("TXT_ENCODING", "utf-8")
    try:
        "".encode(codificacion)
    except LookupError:
        errores.append(f"TXT_ENCODING={codificacion!r}: no es una codificación conocida (utf-8, latin-1, cp1252…).")
    if ambiente() != "produccion" and envio_habilitado():
        errores.append("ENVIO_HABILITADO=true solo se permite con ENTORNO=produccion.")
    return errores
