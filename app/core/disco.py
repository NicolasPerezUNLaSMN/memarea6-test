"""Escritura segura de los datos que tienen que durar (DATA_DIR).

Si la máquina se apaga o el contenedor se corta en medio de una escritura, un
archivo reescrito «en el lugar» puede quedar cortado: el contador de avisos
ilegible o un CSV de estadísticas a medias. Para evitarlo, cada archivo se
escribe primero en un temporal de la misma carpeta y después se renombra
(os.replace es atómico): queda la versión vieja entera o la nueva entera,
nunca una mezcla.
"""

import io
import os
import tempfile
import zipfile
from pathlib import Path


def escribir(ruta: Path, datos: bytes | str, encoding: str = "utf-8", copia: bool = False):
    """Escribe `datos` en `ruta` de forma atómica.

    copia=True deja además la versión anterior como «<nombre>.anterior» (para el registro de avisos).
    """
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(datos, str):
        datos = datos.encode(encoding)
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, prefix=f".{ruta.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
        if copia and ruta.exists():
            anterior = ruta.with_name(ruta.name + ".anterior")
            os.replace(ruta, anterior)
        os.replace(tmp, ruta)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def copia_de_seguridad(carpeta: Path) -> bytes:
    """Toda la carpeta de datos en un .zip (archivo de boletines, registro de avisos, estadísticas)."""
    carpeta = Path(carpeta)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(carpeta.rglob("*")):
            if p.is_file() and not p.name.endswith(".tmp"):
                z.write(p, p.relative_to(carpeta).as_posix())
    return buf.getvalue()
