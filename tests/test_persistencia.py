"""Persistencia de los datos (DATA_DIR): escritura atómica, copia del registro y copia de seguridad."""
import csv
import io
import json
import zipfile

import pytest

from core import almacen, disco, estadisticas, registro


@pytest.fixture
def datos(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    return tmp_path


def test_escritura_atomica_no_deja_temporales_ni_archivo_a_medias(datos, monkeypatch):
    ruta = datos / "x.json"
    disco.escribir(ruta, '{"a": 1}')
    assert json.loads(ruta.read_text(encoding="utf-8")) == {"a": 1}

    def falla(*_):                       # se corta justo antes del renombre: queda la versión vieja entera
        raise OSError("corte")
    monkeypatch.setattr(disco.os, "replace", falla)
    with pytest.raises(OSError):
        disco.escribir(ruta, '{"a": 2}')
    assert json.loads(ruta.read_text(encoding="utf-8")) == {"a": 1}
    assert [p.name for p in datos.iterdir()] == ["x.json"]           # sin .tmp sueltos


def test_registro_guarda_la_version_anterior_y_la_usa_si_se_dana(datos):
    reg = registro.cargar()
    reg["arranque"].update(anio=2026, viento=495)
    registro.guardar(reg)
    reg["arranque"]["viento"] = 498
    registro.guardar(reg)
    assert registro.cargar()["arranque"]["viento"] == 498
    anterior = registro.ruta().with_name("registro_avisos.json.anterior")
    assert json.loads(anterior.read_text(encoding="utf-8"))["arranque"]["viento"] == 495

    registro.ruta().write_text('{"arranque": {"anio": 20', encoding="utf-8")      # cortado
    assert registro.cargar()["arranque"]["viento"] == 495                          # no vuelve a 0

    anterior.write_text("basura", encoding="utf-8")
    with pytest.raises(registro.RegistroIlegible):
        registro.cargar()


def test_csv_de_estadisticas_se_reemplaza_entero(datos):
    ruta = estadisticas.carpeta() / "prueba.csv"
    estadisticas._reemplazar(ruta, ["corrida", "x"], "2026120212", [{"corrida": "2026120212", "x": "1"}])
    estadisticas._reemplazar(ruta, ["corrida", "x"], "2026120300", [{"corrida": "2026120300", "x": "2"}])
    crudo = ruta.read_bytes()
    assert crudo.startswith("﻿".encode("utf-8")) and b"\r\n" in crudo          # como antes: Excel lo abre bien
    filas = list(csv.DictReader(io.StringIO(crudo.decode("utf-8-sig")), delimiter=";"))
    assert [(f["corrida"], f["x"]) for f in filas] == [("2026120212", "1"), ("2026120300", "2")]


def test_copia_de_seguridad_trae_toda_la_carpeta(datos):
    registro.guardar(registro.cargar())
    (almacen.carpeta() / "20261202_12Z.json").write_text("{}", encoding="utf-8")
    (estadisticas.carpeta() / "avisos_2026.csv").write_text("corrida\n", encoding="utf-8")
    nombres = set(zipfile.ZipFile(io.BytesIO(almacen.copia_de_seguridad())).namelist())
    assert {"registro_avisos.json", "boletines/20261202_12Z.json", "estadisticas/avisos_2026.csv"} <= nombres


def test_version_queda_en_el_boletin_y_el_registro(datos):
    """Cada boletín archivado y cada corrida del registro dicen con qué versión de la app se generaron."""
    import re

    from core import catalogo, modelo
    from version import __version__
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)
    cat = catalogo.cargar()
    b = modelo.nuevo_boletin(cat)
    almacen.guardar(b, {"es": "x\n"})
    assert json.loads(next(almacen.carpeta().glob("*.json")).read_text(encoding="utf-8"))["version_app"] == __version__
    reg = registro.registrar(cat, b, reg={})
    assert next(iter(reg["corridas"].values()))["version_app"] == __version__
