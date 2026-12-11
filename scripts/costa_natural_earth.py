"""Recorta la tierra de Natural Earth (dominio público) para el mapa en sector polar.

Uso (una sola vez, o si se cambia la zona):
    python scripts/costa_natural_earth.py ne_50m_land.geojson

ne_50m_land.geojson se baja de github.com/nvkelso/natural-earth-vector (carpeta geojson).
Escribe app/static/costa_polar.json: lista de polígonos [[lon, lat], …], recortados a la caja
CAJA y simplificados (se descartan puntos a menos de TOL grados del anterior). Incluye la
Antártida, que no está en costa.json (llega hasta 66S).
"""

import json
import sys
from pathlib import Path

CAJA = (-90.0, -84.0, 0.0, -20.0)  # oeste, sur, este, norte
TOL = 0.12
SALIDA = Path(__file__).resolve().parent.parent / "app" / "static" / "costa_polar.json"


def _recortar(pol, borde):
    """Sutherland–Hodgman contra un lado de la caja. borde = (eje, valor, conservar_mayor)."""
    eje, valor, mayor = borde

    def dentro(p):
        return p[eje] >= valor if mayor else p[eje] <= valor

    def corte(a, b):
        t = (valor - a[eje]) / (b[eje] - a[eje])
        return [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]

    out = []
    for i, b in enumerate(pol):
        a = pol[i - 1]
        if dentro(b):
            if not dentro(a):
                out.append(corte(a, b))
            out.append(b)
        elif dentro(a):
            out.append(corte(a, b))
    return out


def recortar(pol):
    o, s, e, n = CAJA
    for borde in ((0, o, True), (0, e, False), (1, s, True), (1, n, False)):
        if not pol:
            break
        pol = _recortar(pol, borde)
    return pol


def simplificar(pol):
    out = []
    for p in pol:
        if not out or abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= TOL:
            out.append([round(p[0], 2), round(p[1], 2)])
    return out if len(out) >= 3 else []


def main(origen):
    datos = json.loads(Path(origen).read_text(encoding="utf-8"))
    poligonos = []
    for f in datos["features"]:
        g = f["geometry"]
        anillos = [g["coordinates"][0]] if g["type"] == "Polygon" else [c[0] for c in g["coordinates"]]
        for anillo in anillos:
            p = simplificar(recortar([list(x) for x in anillo]))
            if p:
                poligonos.append(p)
    SALIDA.write_text(json.dumps(poligonos, separators=(",", ":")), encoding="utf-8", newline="\n")
    print(
        f"{SALIDA.name}: {len(poligonos)} polígonos, {sum(map(len, poligonos))} puntos, "
        f"{SALIDA.stat().st_size // 1024} KB"
    )


if __name__ == "__main__":
    main(sys.argv[1])
