"""El borrador inventado del video tutorial (scripts/tutorial_borrador.txt) tiene que mostrar
exactamente lo que explica el video: una duda en amarillo («sueltas»), un error en rojo
(el aviso 502 sin zonas) que se corrige agregando «en costa fin del mundo»."""
import importlib.util
from pathlib import Path

import pytest

from core import catalogo, interpretar, validar

CAT = catalogo.cargar()
SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
BORRADOR = (SCRIPTS / "tutorial_borrador.txt").read_text(encoding="utf-8")


def _generar(texto):
    b, dudas = interpretar.a_boletin(CAT, interpretar.interpretar_texto(CAT, texto),
                                     {"fecha": "2026-12-05", "corrida": "00", "hielos": ""})
    return b, dudas, validar.validar(CAT, b)


def _correccion():
    """Las dos frases del guion, sin importar Playwright si no está instalado."""
    texto = (SCRIPTS / "grabar_tutorial.py").read_text(encoding="utf-8")
    ns = {}
    for linea in texto.splitlines():
        if linea.startswith(("SIN_AREA =", "CON_AREA =")):
            exec(linea, ns)
    return ns["SIN_AREA"], ns["CON_AREA"]


def test_el_borrador_del_tutorial_tiene_una_duda_y_un_error():
    b, dudas, (errores, _) = _generar(BORRADOR)
    assert [d["donde"] for d in dudas] == ["COSTA DE ISLAS MALVINAS", "Aviso 502"]
    assert "sueltas" in dudas[0]["motivo"]
    assert errores == ["Aviso 502: indicá las zonas afectadas o las coordenadas."]
    assert [a["numero"] for a in b["avisos"]] == ["501", "502"]


def test_la_correccion_del_tutorial_saca_el_error():
    sin_area, con_area = _correccion()
    assert sin_area in BORRADOR
    b, dudas, (errores, _) = _generar(BORRADOR.replace(sin_area, con_area))
    assert errores == []
    assert [d["donde"] for d in dudas] == ["COSTA DE ISLAS MALVINAS"]
    assert b["avisos"][1]["zonas"] == ["findm"]


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="sin Playwright (solo para grabar)")
def test_el_script_de_grabacion_importa():
    spec = importlib.util.spec_from_file_location("grabar_tutorial", SCRIPTS / "grabar_tutorial.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.SALIDA.name == "tutorial_memareavi.mp4"
