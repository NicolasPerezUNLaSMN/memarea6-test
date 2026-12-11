"""Coherencia del proyecto con la guía de desarrollo del SMN: versiones, variables de entorno, logs."""

import io
import logging
import re
import tomllib
from pathlib import Path

import pytest
from core import entorno, logs
from version import __version__

RAIZ = Path(__file__).resolve().parent.parent


def test_la_version_es_la_misma_en_todos_lados():
    proyecto = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert proyecto["version"] == __version__
    assert f"## [{__version__}]" in (RAIZ / "CHANGELOG.md").read_text(encoding="utf-8")


def test_python_312_en_todos_lados():
    """Guía 6.1: la versión de Python se declara igual en pyproject, Dockerfile, CI y README."""
    assert tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["project"]["requires-python"] == (
        ">=3.12,<3.13"
    )
    assert "FROM python:3.12-slim" in (RAIZ / "Dockerfile").read_text(encoding="utf-8")
    assert 'python-version: "3.12"' in (RAIZ / ".github/workflows/tests.yml").read_text(encoding="utf-8")
    assert "python:3.12-slim" in (RAIZ / ".gitlab-ci.yml").read_text(encoding="utf-8")
    assert "python:1-3.12" in (RAIZ / ".devcontainer/devcontainer.json").read_text(encoding="utf-8")
    assert "Python 3.12" in (RAIZ / "README.md").read_text(encoding="utf-8")


def test_toda_variable_que_se_usa_figura_en_env_example():
    """Guía 8.8: .env.example lista todas las variables que usa el sistema."""
    usadas = set()
    for py in [*(RAIZ / "app").rglob("*.py"), *(RAIZ / "scripts").glob("*.py")]:
        usadas |= set(
            re.findall(
                r"""(?:getenv|environ\.get|environ\[)\(?\s*["']([A-Z][A-Z0-9_]{2,})["']""",
                py.read_text(encoding="utf-8"),
            )
        )
    usadas |= set(re.findall(r'clave_env:\s*"([A-Z_]+)"', (RAIZ / "app/config/envio.yaml").read_text(encoding="utf-8")))
    ejemplo = set(re.findall(r"^#?\s*([A-Z][A-Z0-9_]+)=", (RAIZ / ".env.example").read_text(encoding="utf-8"), re.M))
    assert usadas - ejemplo == set()


@pytest.mark.parametrize(
    "variables, error",
    [
        ({}, None),
        ({"ENTORNO": "produccion", "ENVIO_HABILITADO": "true"}, None),
        ({"ENTORNO": "prod"}, "ENTORNO"),
        ({"TXT_NEWLINE": "cr"}, "TXT_NEWLINE"),
        ({"TXT_ENCODING": "utf-9"}, "TXT_ENCODING"),
        ({"LOG_LEVEL": "todo"}, "LOG_LEVEL"),
        ({"INTERPRETE": "magia"}, "INTERPRETE"),
        ({"ENTORNO": "testing", "ENVIO_HABILITADO": "true"}, "solo se permite con ENTORNO=produccion"),
        ({"ENVIO_HABILITADO": "true"}, "solo se permite con ENTORNO=produccion"),  # sin ambiente: no envía
    ],
)
def test_validar_configuracion(monkeypatch, variables, error):
    for v in ("ENTORNO", "ENVIO_HABILITADO", "TXT_NEWLINE", "TXT_ENCODING", "LOG_LEVEL", "INTERPRETE"):
        monkeypatch.delenv(v, raising=False)
    for k, v in variables.items():
        monkeypatch.setenv(k, v)
    errores = entorno.validar()
    assert (errores == []) if error is None else any(error in e for e in errores)


def test_envio_apagado_por_defecto(monkeypatch):
    monkeypatch.delenv("ENVIO_HABILITADO", raising=False)
    assert not entorno.envio_habilitado()


def test_logs_en_utc_con_nivel_y_modulo(monkeypatch):
    logs.configurar()
    raiz = logging.getLogger(logs.RAIZ)
    buf = io.StringIO()
    manejador = raiz.handlers[0]
    anterior = manejador.setStream(buf)
    try:
        logs.logger("core.prueba").warning("hola")
    finally:
        manejador.setStream(anterior)
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ WARNING memareavi\.core\.prueba hola\n", buf.getvalue())
