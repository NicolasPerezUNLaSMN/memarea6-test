"""Mapa del METAREA VI con las zonas en aviso (SVG, sin conexión a internet).

- Avisos de temporal: zonas nombradas y áreas por coordenadas («40S-50S 50W-60W»).
- Avisos por depresión sin área (temporal alrededor de la misma): solo el centro.
- Avisos de olas: las áreas del archivo de olas que corresponden a zonas del boletín.
- Hielos (si se cargó el informe): límite del hielo marino, áreas de témpanos y
  témpanos. Es solo de referencia; el texto del boletín no cambia.

La costa es de Natural Earth (dominio público), recortada y simplificada en
static/costa.json. Las zonas y los colores están en catalogo.yaml → mapa.
"""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

from . import olas, render
from .catalogo import todas_las_zonas

COSTA = Path(__file__).resolve().parent.parent / "static" / "costa.json"
ANCHO = 760


@lru_cache(maxsize=1)
def _costa():
    return json.loads(COSTA.read_text(encoding="utf-8"))


class _Proy:
    """Equirectangular con la escala horizontal corregida por la latitud media."""

    def __init__(self, v):
        self.o, self.e, self.n, self.s = v["oeste"], v["este"], v["norte"], v["sur"]
        lat0 = math.radians((self.n + self.s) / 2)
        self.kx = ANCHO / (self.e - self.o)
        self.ky = self.kx / math.cos(lat0)
        self.alto = round((self.n - self.s) * self.ky)

    def xy(self, lon, lat):
        return round((lon - self.o) * self.kx, 1), round((self.n - lat) * self.ky, 1)

    def rect(self, oeste, sur, este, norte):
        x1, y1 = self.xy(oeste, norte)
        x2, y2 = self.xy(este, sur)
        return x1, y1, x2 - x1, y2 - y1


def _coords_aviso(texto):
    """«40S-50S 50W-60W» → (oeste, sur, este, norte)."""
    m = re.search(r"(\d{1,2})S\s*-\s*(\d{1,2})S\s+(\d{1,3})W\s*-\s*(\d{1,3})W", texto or "")
    if not m:
        return None
    la1, la2, lo1, lo2 = (int(x) for x in m.groups())
    return -max(lo1, lo2), -max(la1, la2), -min(lo1, lo2), -min(la1, la2)


# «54 17S 020 00W» (formato actual) o «5534S 02000W» (informes de 2026-09)
_COORD = r"(\d{1,2}) ?(\d{2})S ?(\d{1,3}) ?(\d{2})W"


def _lonlat(m):
    la, lam, lo, lom = (int(x) for x in m)
    return -(lo + lom / 60), -(la + lam / 60)


def hielos_geo(cat, texto):
    """Informe de hielos → {"limite": [(lon, lat)], "areas": {letra: [(lon, lat)]}, "tempanos": [(nombre, lon, lat, grande)]}.

    Usa el bloque en castellano (el que va en WWST01) y, si no está, el inglés.
    """
    vacio = {"limite": [], "areas": {}, "tempanos": []}
    if not (texto or "").strip():
        return vacio
    bloques = render.bloques_hielo(cat, texto)
    t = bloques.get("es") or bloques.get("en") or ""
    secciones = dict(re.findall(r"(?:^|\s)([1-4])\.\s*(.*?)(?=\s[1-4]\.\D|$)", t))
    out = vacio
    out["limite"] = [_lonlat(m) for m in re.findall(_COORD, secciones.get("1", ""))]
    for sec, grande in (("2", True), ("3", False)):
        for nombre, *m in re.findall(r"\b([A-Z]+\d+[A-Z]?)\s+" + _COORD, secciones.get(sec, "")):
            out["tempanos"].append((nombre, *_lonlat(m), grande))
    for letra, coords in re.findall(r"(?<![A-Z0-9])([A-Z])\s*((?:" + _COORD.replace("(", "(?:") + r"\s*)+)",
                                    secciones.get("4", "")):
        out["areas"][letra] = [_lonlat(m) for m in re.findall(_COORD, coords)]
    return out


def zonas_en_aviso(cat, b):
    """({zona: [números de aviso de temporal]}, {zona: [áreas de olas]}, [rectángulos por coordenadas])."""
    viento, rects = {}, []
    for a in b.get("avisos", []):
        if a.get("estado") in ("cese", "fuera_area"):
            continue
        for zid in a.get("zonas", []):
            viento.setdefault(zid, []).append(a.get("numero", ""))
        r = _coords_aviso(a.get("coords", ""))
        if r:
            rects.append((r, a.get("numero", "")))
    oleaje = {}
    if (b.get("olas") or "").strip():
        for a in olas.seleccionados(b, cat):
            info = olas.area_info(cat, a["area"])
            for zid in (info[0] if info else []):
                oleaje.setdefault(zid, []).append(a["area"])
    return viento, oleaje, rects


# Posición de la depresión en el detalle del aviso: «987HPA 36S 48W», «987HPA EN 4530S 05530W», «45 30S 055 30W»
_POS_DEPRESION = r"\b(\d{2}) ?(\d{2})?S\s+(\d{2,3}?) ?(\d{2})?W\b"


def centros_sin_area(b):
    """[(lon, lat, número)] de los avisos por depresión que no indican área (temporal alrededor de la misma).

    Si el aviso nombra zonas o coordenadas se pinta eso y no el centro.
    """
    out = []
    for a in b.get("avisos", []):
        if a.get("estado") in ("cese", "fuera_area") or a.get("causa") != "DEPRESION":
            continue
        if a.get("zonas") or (a.get("coords") or "").strip():
            continue
        m = re.search(_POS_DEPRESION, (a.get("detalle") or "").upper())
        if m:
            la, lam, lo, lom = (int(x or 0) for x in m.groups())
            out.append((-(lo + lom / 60), -(la + lam / 60), a.get("numero", "")))
    return out


def svg(cat, b) -> str:
    mc = cat["mapa"]
    col = mc["colores"]
    hg = hielos_geo(cat, b.get("hielos", ""))
    hay_hielo = bool(hg["limite"] or hg["areas"] or hg["tempanos"])
    vista = dict(mc["vista"])
    if hay_hielo:
        vista["sur"] = mc.get("vista_sur_con_hielos", vista["sur"])
    p = _Proy(vista)
    viento, oleaje, rects = zonas_en_aviso(cat, b)
    centros = centros_sin_area(b)
    alto_leyenda = 70 if hay_hielo else 44
    H = p.alto + alto_leyenda
    partes = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ANCHO} {H}" width="100%" role="img" '
              f'aria-label="Mapa de zonas con aviso de temporal y de olas{" y hielos" if hay_hielo else ""}" font-family="sans-serif">',
              '<defs><pattern id="rayado-olas" width="8" height="8" patternUnits="userSpaceOnUse" '
              f'patternTransform="rotate(45)"><rect width="4" height="8" fill="{col["olas"]}" fill-opacity="0.75"/>'
              '</pattern><clipPath id="marco"><rect x="0" y="0" '
              f'width="{ANCHO}" height="{p.alto}"/></clipPath></defs>',
              f'<rect x="0" y="0" width="{ANCHO}" height="{p.alto}" fill="{col["agua"]}"/>',
              '<g clip-path="url(#marco)">']

    orden = [z["id"] for z in todas_las_zonas(cat) if z["grupo"] == "oceanicas"] + \
            [z["id"] for z in todas_las_zonas(cat) if z["grupo"] == "costeras"]
    for zid in orden:
        zona = mc["zonas"].get(zid)
        if not zona:
            continue
        v, o = zid in viento, zid in oleaje
        for r in zona["rect"]:
            x, y, w, h = p.rect(*r)
            relleno = col["viento"] if v else ("url(#rayado-olas)" if o else "none")
            op = "0.45" if v else "1"
            partes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{relleno}" fill-opacity="{op}" '
                          f'stroke="{col["borde"]}" stroke-width="0.8"/>')
            if v and o:
                partes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#rayado-olas)"/>')

    for (oeste, sur, este, norte), num in rects:
        x, y, w, h = p.rect(oeste, sur, este, norte)
        partes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{col["viento"]}" fill-opacity="0.25" '
                      f'stroke="{col["viento"]}" stroke-width="2" stroke-dasharray="6 4"/>')
        partes.append(f'<text x="{x + 6}" y="{y + h - 8}" font-size="12" font-weight="600" fill="{col["viento"]}">'
                      f'Aviso {num}</text>')

    if hay_hielo:
        hielo = col.get("hielo", "#5B8DB8")
        for letra, pts in hg["areas"].items():
            puntos = " ".join(f"{x},{y}" for x, y in (p.xy(*q) for q in pts))
            partes.append(f'<polygon points="{puntos}" fill="{hielo}" fill-opacity="0.10" stroke="{hielo}" '
                          f'stroke-width="1.2" stroke-dasharray="3 3"/>')
        if len(hg["limite"]) >= 2:
            lim = [p.xy(*q) for q in hg["limite"]]
            fondo = p.alto + 50                   # cierra el polígono por debajo del marco
            relleno = lim + [(lim[-1][0], fondo), (lim[0][0], fondo)]
            partes.append(f'<polygon points="{" ".join(f"{x},{y}" for x, y in relleno)}" fill="{hielo}" '
                          f'fill-opacity="0.22" stroke="none"/>')
            partes.append(f'<polyline points="{" ".join(f"{x},{y}" for x, y in lim)}" fill="none" '
                          f'stroke="{hielo}" stroke-width="2"/>')

    for poligono in _costa():
        puntos = " ".join(f"{x},{y}" for x, y in (p.xy(lon, lat) for lon, lat in poligono))
        partes.append(f'<polygon points="{puntos}" fill="{col["tierra"]}" stroke="#A8A291" stroke-width="0.7"/>')

    for nombre, lon, lat, grande in hg["tempanos"]:
        x, y = p.xy(lon, lat)
        r = 3.2 if grande else 2
        partes.append(f'<path d="M{x},{round(y - r * 1.3, 1)} L{round(x + r, 1)},{round(y + r * 0.7, 1)} '
                      f'L{round(x - r, 1)},{round(y + r * 0.7, 1)} Z" fill="{col.get("tempano", "#1F4E79")}"/>')
        if grande:
            partes.append(f'<text x="{x + 5}" y="{y + 3}" font-size="9" fill="{col.get("tempano", "#1F4E79")}" '
                          f'paint-order="stroke" stroke="{col["agua"]}" stroke-width="2.5">{nombre}</text>')

    for zid in orden:
        zona = mc["zonas"].get(zid)
        if not zona:
            continue
        oeste, sur, este, norte = zona["rect"][0]
        costera = oeste <= -70
        if zona.get("rotulo_en"):
            x, y = p.xy(*zona["rotulo_en"])
            ancla = zona.get("ancla", "middle")
        elif costera:   # rótulo del lado del mar
            x, y = p.xy(este, (sur + norte) / 2)
            x -= 6
            ancla = "end"
        else:
            x, y = p.xy((oeste + este) / 2, (sur + norte) / 2)
            ancla = "middle"
        peso = "700" if zid in viento or zid in oleaje else "400"
        tam = "11" if costera or zona.get("rotulo_en") else "12"
        partes.append(f'<text x="{x}" y="{y + 4}" text-anchor="{ancla}" font-size="{tam}" font-weight="{peso}" '
                      f'fill="{col["texto"]}" paint-order="stroke" stroke="{col["agua"]}" stroke-width="3">'
                      f'{zona["rotulo"]}</text>')
    for lon, lat, num in centros:
        x, y = p.xy(lon, lat)
        partes.append(f'<circle cx="{x}" cy="{y}" r="16" fill="{col["viento"]}" fill-opacity="0.15" '
                      f'stroke="{col["viento"]}" stroke-width="1.5" stroke-dasharray="4 3"/>'
                      f'<text x="{x}" y="{y + 5}" text-anchor="middle" font-size="14" font-weight="700" '
                      f'fill="{col["viento"]}">D</text>'
                      f'<text x="{x + 20}" y="{y + 4}" font-size="12" font-weight="600" fill="{col["viento"]}" '
                      f'paint-order="stroke" stroke="{col["agua"]}" stroke-width="3">Aviso {num}</text>')
    partes.append("</g>")

    # leyenda
    y0 = p.alto + 16
    partes.append(f'<rect x="16" y="{y0}" width="18" height="14" fill="{col["viento"]}" fill-opacity="0.45" '
                  f'stroke="{col["borde"]}"/><text x="40" y="{y0 + 12}" font-size="13" fill="{col["texto"]}">'
                  'Aviso de temporal</text>')
    partes.append(f'<rect x="190" y="{y0}" width="18" height="14" fill="url(#rayado-olas)" stroke="{col["borde"]}"/>'
                  f'<text x="214" y="{y0 + 12}" font-size="13" fill="{col["texto"]}">Aviso de olas</text>')
    partes.append(f'<rect x="340" y="{y0}" width="18" height="14" fill="{col["viento"]}" fill-opacity="0.25" '
                  f'stroke="{col["viento"]}" stroke-width="2" stroke-dasharray="4 3"/>'
                  f'<text x="364" y="{y0 + 12}" font-size="13" fill="{col["texto"]}">Aviso por coordenadas</text>')
    if centros:
        partes.append(f'<circle cx="549" cy="{y0 + 7}" r="8" fill="{col["viento"]}" fill-opacity="0.15" '
                      f'stroke="{col["viento"]}" stroke-width="1.2" stroke-dasharray="3 2"/>'
                      f'<text x="549" y="{y0 + 11}" text-anchor="middle" font-size="10" font-weight="700" '
                      f'fill="{col["viento"]}">D</text>'
                      f'<text x="564" y="{y0 + 12}" font-size="13" fill="{col["texto"]}">Depresión (aviso sin área)</text>')
    if hay_hielo:
        y1 = y0 + 26
        hielo, tempano = col.get("hielo", "#5B8DB8"), col.get("tempano", "#1F4E79")
        partes.append(f'<rect x="16" y="{y1}" width="18" height="14" fill="{hielo}" fill-opacity="0.22"/>'
                      f'<line x1="16" y1="{y1}" x2="34" y2="{y1}" stroke="{hielo}" stroke-width="2"/>'
                      f'<text x="40" y="{y1 + 12}" font-size="13" fill="{col["texto"]}">Hielo marino (límite)</text>')
        partes.append(f'<rect x="190" y="{y1}" width="18" height="14" fill="{hielo}" fill-opacity="0.10" '
                      f'stroke="{hielo}" stroke-width="1.2" stroke-dasharray="3 3"/>'
                      f'<text x="214" y="{y1 + 12}" font-size="13" fill="{col["texto"]}">Área de témpanos</text>')
        partes.append(f'<path d="M349,{y1 + 2} L353,{y1 + 12} L345,{y1 + 12} Z" fill="{tempano}"/>'
                      f'<text x="364" y="{y1 + 12}" font-size="13" fill="{col["texto"]}">Témpano (con nombre: mayor a 10 MN)</text>')
    partes.append("</svg>")
    return "".join(partes)
