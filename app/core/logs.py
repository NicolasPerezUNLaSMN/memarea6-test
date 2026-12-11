"""Logs de la app: a la salida estándar, con fecha UTC, nivel, módulo y mensaje.

Docker (y el recolector de DIT) los toma de ahí; con «streamlit run» salen en la terminal.
El nivel se elige con LOG_LEVEL (DEBUG, INFO, WARNING, ERROR; por defecto INFO).
Nunca se registran contraseñas, el texto del borrador ni datos personales (autor, correos).

Uso en cada módulo: log = logs.logger(__name__)
"""

import logging
import os
import sys
import time

RAIZ = "memareavi"


def configurar() -> bool:
    """Arma el logger «memareavi» una sola vez por proceso (Streamlit vuelve a ejecutar app.py en cada clic).

    Devuelve True la primera vez (para registrar el arranque una sola vez)."""
    raiz = logging.getLogger(RAIZ)
    primera = not raiz.handlers
    if primera:
        manejador = logging.StreamHandler(sys.stdout)
        formato = logging.Formatter("%(asctime)sZ %(levelname)s %(name)s %(message)s", "%Y-%m-%dT%H:%M:%S")
        formato.converter = time.gmtime  # UTC
        manejador.setFormatter(formato)
        raiz.addHandler(manejador)
        raiz.propagate = False  # no se mezcla con los logs de Streamlit
    nivel = os.getenv("LOG_LEVEL", "INFO").strip().upper()
    raiz.setLevel(nivel if nivel in ("DEBUG", "INFO", "WARNING", "ERROR") else "INFO")
    return primera


def logger(nombre: str) -> logging.Logger:
    """Logger de un módulo: «core.registro» → «memareavi.core.registro»."""
    return logging.getLogger(f"{RAIZ}.{nombre.removeprefix(RAIZ + '.')}")
