"""Lectura del archivo .env al correr con «streamlit run» (Docker ya lo lee con env_file).

Formato simple: CLAVE=valor por renglón; se ignoran los renglones vacíos, los que
empiezan con # y los valores vacíos. Las comillas que rodean el valor se sacan.
Nunca pisa una variable que ya existe: lo definido en la terminal o por Docker manda.
"""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent     # carpeta del repositorio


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
            clave = clave[len("export "):].strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        if clave and valor and clave not in os.environ:
            os.environ[clave] = valor
            cargadas.append(clave)
    return cargadas
