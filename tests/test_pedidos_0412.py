"""Pedidos del 04/12/2026, después de usarlo en pronóstico:
- «SUDESTE» se tomaba como la Costa Sudeste del Uruguay (el alias «costa sudeste» quedaba como
  «sudeste» a secas) y el Área Sudeste no se pintaba: parecía que el mapa invertía Sudoeste y Sudeste;
- encabezado: las olas también las da el SHN; nota del SHN al pie del mapa;
- fecha de la última actualización del programa en la app.
"""
from core import catalogo, mapa, reglas, render

CAT = catalogo.cargar()
_AL = reglas._alias(CAT)
ALIAS = sorted(_AL["costeras"] + _AL["oceanicas"], key=lambda x: -len(x[0]))


def test_sudeste_es_el_area_y_no_la_costa_del_uruguay():
    for texto, zonas in (("areas sudoeste y sudeste", ["sudoeste", "sudeste"]),
                         ("sudeste y sudoeste", ["sudeste", "sudoeste"]),
                         ("sudeste", ["sudeste"]),
                         ("area sudeste", ["sudeste"]),
                         ("costa sudeste del uruguay", ["uruguay"]),
                         ("costa sudeste", ["uruguay"]),
                         ("se de uruguay", ["uruguay"]),
                         # el punto cardinal de otra área no es una zona
                         ("el sudeste del area sudoeste", ["sudoeste"]),
                         ("sector sudeste del area sudoeste", ["sudoeste"]),
                         ("el norte del area centro oeste", ["coeste"]),
                         ("norte y centro este", ["norte", "cestre"])):
        assert reglas.zonas_mencionadas(texto, ALIAS) == zonas, texto


def test_aviso_en_sudoeste_y_sudeste_pinta_las_dos_areas():
    a = reglas.avisos(["aviso 500: fuerte gradiente barico provoca temporal del sudoeste en sudoeste y sudeste"],
                      ALIAS, [])[0]
    assert a["dir"] == "SW" and set(a["zonas"]) == {"sudoeste", "sudeste"}
    viento, _, _ = mapa.zonas_en_aviso(CAT, {"avisos": [a]})
    assert set(viento) == {"sudoeste", "sudeste"}
    # cada una en su lugar: Sudoeste 40W-60W, Sudeste 20W-40W
    assert CAT["mapa"]["zonas"]["sudoeste"]["rect"][0] == [-60.0, -60.0, -40.0, -50.0]
    assert CAT["mapa"]["zonas"]["sudeste"]["rect"][0] == [-40.0, -60.0, -20.0, -50.0]


def test_olas_y_hielos_del_shn():
    from core import modelo
    b = modelo.nuevo_boletin(CAT)
    assert "\nINFORMACION DE OLAS, HIELOS MARINOS Y TEMPANOS SUMINISTRADA POR EL SHN,\n" in render.generar(CAT, b, "es")
    assert "\nWAVES, SEA ICE AND ICEBERGS ISSUED BY SHN\n" in render.generar(CAT, b, "en")
    assert "\nWAVES, SEA ICE AND ICEBERGS ISSUED BY SHN\n" in render.generar_navtex(CAT, b)
    svg = mapa.svg(CAT, {"avisos": [], "sinopsis": [], "hielos": "", "olas": ""})
    assert "Información de olas y hielos suministrada por el Servicio de Hidrografía Naval (SHN)." in svg
    assert "consultar a dicho servicio." in svg


def test_ultima_actualizacion(monkeypatch):
    import version
    monkeypatch.setenv("APP_COMMIT", "04/12/2026 10:00 (abc1234)")
    assert version.actualizacion() == "04/12/2026 10:00 (abc1234)"
    monkeypatch.delenv("APP_COMMIT")
    assert isinstance(version.actualizacion(), str)              # sin git ni imagen: vacío, sin error
    assert version.cambios_recientes().startswith("## ")
