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
# Sector polar: más al sur, con la Antártida (scripts/costa_natural_earth.py)
COSTA_POLAR = Path(__file__).resolve().parent.parent / "static" / "costa_polar.json"
ANCHO = 760


@lru_cache(maxsize=2)
def _costa(polar=False):
    return json.loads((COSTA_POLAR if polar else COSTA).read_text(encoding="utf-8"))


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

    # --- formas geográficas (en la polar los paralelos son arcos: se muestrean)
    def paralelo(self, lat, lon1, lon2):
        return [self.xy(lon1, lat), self.xy(lon2, lat)]

    def cuadro(self, oeste, sur, este, norte):
        """Polígono de una caja de latitud y longitud (una zona, un aviso por coordenadas)."""
        return self.paralelo(norte, oeste, este) + self.paralelo(sur, este, oeste)

    def marco(self):
        return self.cuadro(self.o, self.s, self.e, self.n)


class _ProyPolar(_Proy):
    """Estereográfica polar sur con el meridiano central hacia arriba: el mapa es un sector
    («porción de pizza») entre dos meridianos, con los paralelos como arcos centrados en el polo."""

    PASO = 0.5  # grados entre puntos al dibujar un arco

    def __init__(self, v):
        self.o, self.e, self.n, self.s = v["oeste"], v["este"], v["norte"], v["sur"]
        self.lon0 = v.get("centro", (self.o + self.e) / 2)
        borde = [self._crudo(lon, lat) for lon, lat in self._borde()]
        xs, ys = [x for x, _ in borde], [y for _, y in borde]
        self.k = ANCHO / (max(xs) - min(xs))
        self.dx, self.dy = -min(xs) * self.k, -min(ys) * self.k
        self.alto = round((max(ys) - min(ys)) * self.k)

    def _crudo(self, lon, lat):
        r = math.tan(math.radians(90 + lat) / 2)
        t = math.radians(lon - self.lon0)
        return r * math.sin(t), -r * math.cos(t)

    def xy(self, lon, lat):
        x, y = self._crudo(lon, lat)
        return round(x * self.k + self.dx, 1), round(y * self.k + self.dy, 1)

    def paralelo(self, lat, lon1, lon2):
        n = max(1, math.ceil(abs(lon2 - lon1) / self.PASO))
        return [self.xy(lon1 + (lon2 - lon1) * i / n, lat) for i in range(n + 1)]

    def _borde(self):
        """(lon, lat) del contorno del sector: arco norte de oeste a este y arco sur de vuelta."""
        n = max(1, math.ceil((self.e - self.o) / self.PASO))
        lons = [self.o + (self.e - self.o) * i / n for i in range(n + 1)]
        return [(lo, self.n) for lo in lons] + [(lo, self.s) for lo in reversed(lons)]

    def marco(self):
        return [self.xy(lon, lat) for lon, lat in self._borde()]


def proyeccion(vista, tipo="rectangular"):
    return _ProyPolar(vista) if tipo == "polar" else _Proy(vista)


def _puntos(pts):
    return " ".join(f"{x},{y}" for x, y in pts)


def _coords_aviso(texto):
    """«40S-50S 50W-60W» → (oeste, sur, este, norte)."""
    m = re.search(r"(\d{1,2})S\s*-\s*(\d{1,2})S\s+(\d{1,3})W\s*-\s*(\d{1,3})W", texto or "")
    if not m:
        return None
    la1, la2, lo1, lo2 = (int(x) for x in m.groups())
    return -max(lo1, lo2), -max(la1, la2), -min(lo1, lo2), -min(la1, la2)


# «54 17S 020 00W» (formato actual) o «5534S 02000W» (informes de 2026-09)
# también «54°17'S 020°00'W» y «54 17 S 020 00 W» (texto pegado de un correo)
_COORD = r"(\d{1,2})[ º°]?(\d{2})['’]? ?S ?(\d{1,3})[ º°]?(\d{2})['’]? ?W"


def _lonlat(m):
    la, lam, lo, lom = (int(x) for x in m)
    return -(lo + lom / 60), -(la + lam / 60)


def hay_hielos(hg) -> bool:
    return bool(hg["limite"] or hg["areas"] or hg["tempanos"])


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
    for letra, coords in re.findall(
        r"(?<![A-Z0-9])([A-Z])\s*((?:" + _COORD.replace("(", "(?:") + r"\s*)+)", secciones.get("4", "")
    ):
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
            for zid in info[0] if info else []:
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


# Posiciones de la sinopsis: «36S 48W», «3630S 04800W», «36S 048 00W», «36º17S 054º30W».
# Sin espacio entre grados y minutos de latitud: en «55S34 35S54W» (longitud sin W) leería 34°35'S.
_POS = r"(?<!\d)(\d{2})(?:º|°)?(\d{2})?S\s*(\d{2,3}?)(?:º|°| )?(\d{2})?W"
_RUMBOS = {
    "N": (0, 1),
    "NE": (0.71, 0.71),
    "E": (1, 0),
    "SE": (0.71, -0.71),
    "S": (0, -1),
    "SW": (-0.71, -0.71),
    "W": (-1, 0),
    "NW": (-0.71, 0.71),
}


def posiciones(texto):
    """«36S 48W 43S 45W» → [(lon, lat), …]. Lo que no tiene latitud y longitud completas se saltea."""
    out = []
    for m in re.finditer(_POS, (texto or "").upper()):
        la, lam, lo, lom = (int(x or 0) for x in m.groups())
        out.append((-(lo + lom / 60), -(la + lam / 60)))
    return out


def _rumbo(mov):
    """«MOV SE» → (0.71, -0.71) (este, norte); sin rumbo → None."""
    m = re.search(r"\bMOV\s+(NE|NW|SE|SW|N|E|S|W)\b", (mov or "").upper())
    return _RUMBOS[m.group(1)] if m else None


def _circulacion(centro, pts):
    """Avance (este, norte) de un frente asociado a una depresión: el sentido de la circulación
    en el medio del frente. Hemisferio sur: alrededor de la depresión se gira en sentido horario."""
    lon, lat = sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)
    este, norte = (lon - centro[0]) * math.cos(math.radians(lat)), lat - centro[1]
    largo = math.hypot(este, norte)
    return (round(norte / largo, 2), round(-este / largo, 2)) if largo else None


# ---------------------------------------------------------------- trazado de frentes (en pantalla)
ARCO = 0.22  # con dos puntos: flecha del arco, en fracción del largo


def _curva(pts, avance, curva=True):
    """Puntos dictados → trazo denso. Pasa por todos los puntos (Catmull-Rom); con dos puntos
    se arquea hacia donde avanza el frente (flecha de 22% del largo). Sin curva: la unión de los puntos."""
    if not curva:
        return list(pts)
    if len(pts) == 2:
        (x0, y0), (x1, y1) = pts
        largo = math.hypot(x1 - x0, y1 - y0) or 1
        nx, ny = -(y1 - y0) / largo, (x1 - x0) / largo
        if avance and nx * avance[0] + ny * avance[1] < 0:
            nx, ny = -nx, -ny
        cx, cy = (x0 + x1) / 2 + nx * ARCO * largo, (y0 + y1) / 2 + ny * ARCO * largo
        return [
            (
                (1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1,
                (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1,
            )
            for t in (i / 24 for i in range(25))
        ]
    out = []
    for i in range(len(pts) - 1):
        p0, p1, p2 = pts[max(i - 1, 0)], pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        for k in range(16):
            t = k / 16
            out.append(
                tuple(
                    0.5
                    * (
                        2 * p1[j]
                        + (-p0[j] + p2[j]) * t
                        + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                        + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t**3
                    )
                    for j in (0, 1)
                )
            )
    return out + [pts[-1]]


def _lado(pts, avance, centro=None):
    """+1/-1: de qué lado de la línea (a la izquierda del sentido de los puntos) van los símbolos.

    Con la depresión de la que sale el frente (centro, en pantalla) se mira tramo por tramo, así
    no depende del orden de los puntos ni de la forma: un ocluido que rodea a la depresión es un
    gancho y la cuerda entre sus extremos no dice nada. En cada tramo cuentan el giro horario
    alrededor de la depresión (hemisferio sur; manda en los tramos que salen de ella) y el lado de
    afuera (manda en los que la rodean). Sin depresión, el avance de todo el frente con la cuerda."""
    if centro:
        cx, cy = centro
        suma = 0.0
        for x, y, tx, ty in _a_lo_largo(pts, 5, 0):
            rx, ry = x - cx, y - cy
            r = math.hypot(rx, ry)
            if r:
                # pantalla (y hacia abajo): giro horario = (-ry, rx); afuera = (rx, ry)
                suma += (-ty) * (rx - ry) / r + tx * (ry + rx) / r
        if abs(suma) > 1e-6:
            return 1 if suma >= 0 else -1
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    if not avance:
        return 1
    return 1 if (-(y1 - y0)) * avance[0] + (x1 - x0) * avance[1] >= 0 else -1


def _a_lo_largo(pts, paso, inicio):
    """Puntos cada «paso» px sobre el trazo: (x, y, tx, ty) con la tangente unitaria."""
    hecho, objetivo = 0.0, inicio
    for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False):
        seg = math.hypot(x1 - x0, y1 - y0)
        while seg and hecho + seg >= objetivo:
            f = (objetivo - hecho) / seg
            yield x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, (x1 - x0) / seg, (y1 - y0) / seg
            objetivo += paso
        hecho += seg


def _trozos(pts, largo):
    """El trazo cortado en tramos de «largo» px (para el frente estacionario, rojo y azul alternados)."""
    tramos, actual, hecho = [], [pts[0]], 0.0
    for a, b_ in zip(pts, pts[1:], strict=False):
        actual.append(b_)
        hecho += math.hypot(b_[0] - a[0], b_[1] - a[1])
        if hecho >= largo:
            tramos.append(actual)
            actual, hecho = [b_], 0.0
    if len(actual) > 1:
        tramos.append(actual)
    return tramos


def _poligono(pts, color):
    return f'<polygon points="{" ".join(f"{round(a, 1)},{round(b_, 1)}" for a, b_ in pts)}" fill="{color}"/>'


def _triangulo(x, y, tx, ty, nx, ny, color):
    return _poligono([(x - tx * 5, y - ty * 5), (x + tx * 5, y + ty * 5), (x + nx * 7, y + ny * 7)], color)


def _semicirculo(x, y, tx, ty, nx, ny, color):
    return _poligono(
        [
            (x + 5 * (math.cos(a) * tx + math.sin(a) * nx), y + 5 * (math.cos(a) * ty + math.sin(a) * ny))
            for a in (math.pi * k / 8 for k in range(9))
        ],
        color,
    )


def _frente(c, pts, avance, ancho=2.5, paso=30, inicio=15, centro=None):
    """SVG de un frente o línea en pantalla: trazo (curvo o recto) y sus símbolos.
    centro: la depresión de la que sale (en pantalla), para el lado de los símbolos (_lado)."""
    traza = _curva(pts, avance, c.get("curva", False))
    puntos = lambda q: " ".join(f"{round(x, 1)},{round(y, 1)}" for x, y in q)
    guiones = f' stroke-dasharray="{c["guiones"]}"' if c.get("guiones") else ""
    simbolos = c.get("simbolos")
    out = []
    if simbolos == "estacionario":
        for i, tramo in enumerate(_trozos(traza, paso)):
            out.append(
                f'<polyline points="{puntos(tramo)}" fill="none" '
                f'stroke="{c["color"] if i % 2 == 0 else c["color2"]}" stroke-width="{ancho}" stroke-linecap="round"/>'
            )
    else:
        out.append(
            f'<polyline points="{puntos(traza)}" fill="none" stroke="{c["color"]}" stroke-width="{ancho}" '
            f'stroke-linecap="round" stroke-linejoin="round"{guiones}/>'
        )
    if simbolos:
        lado = _lado(traza, avance, centro)
        for i, (x, y, tx, ty) in enumerate(_a_lo_largo(traza, paso, inicio)):
            nx, ny = -ty * lado, tx * lado
            if simbolos == "triangulos" or (simbolos == "alternados" and i % 2 == 0):
                out.append(_triangulo(x, y, tx, ty, nx, ny, c["color"]))
            elif simbolos in ("semicirculos", "alternados"):
                out.append(_semicirculo(x, y, tx, ty, nx, ny, c["color"]))
            elif i % 2 == 0:  # estacionario: triángulo azul de un lado…
                out.append(_triangulo(x, y, tx, ty, nx, ny, c["color"]))
            else:  # …y semicírculo rojo del otro
                out.append(_semicirculo(x, y, tx, ty, -nx, -ny, c["color2"]))
    return "".join(out)


def sinopsis_geo(cat, b):
    """Sistemas de la sinopsis que se pueden ubicar: centros, líneas (frentes, vaguadas…) y movimiento.

    {"centros": [(tipo, lon, lat, presión)], "lineas": [(tipo, [(lon, lat)], avance)],
     "flechas": [((lon, lat), (lon, lat), rótulo)]}. avance = (este, norte) hacia donde avanza la línea: si sale de una depresión (asociada o con un
    extremo a menos de 2° del centro), el de la circulación horaria (hemisferio sur); si no, el de su
    «MOV»; si tampoco, None (el mapa usa el típico del catálogo). Los sistemas ubicados solo por zona,
    el gradiente y lo que no tiene posición no se dibujan.
    """
    ms = cat["mapa"].get("sinopsis", {})
    centros, lineas, flechas = [], [], []

    def linea(tipo, texto, mov="", centro=None):
        pts = posiciones(texto)
        if tipo in ms.get("lineas", {}) and len(pts) >= 2:
            lineas.append([tipo, pts, _rumbo(mov), centro])

    for s in b.get("sinopsis", []):
        tipo = s.get("tipo", "")
        pts = posiciones(s.get("pos", ""))
        centro = pts[0] if tipo == "DEPRESION" and pts else None
        if tipo in ms.get("centros", {}) and pts:
            lon, lat = pts[0]
            centros.append((tipo, lon, lat, (s.get("presion") or "").strip()))
            fin = posiciones(s.get("exp_pos", ""))
            rumbo = _rumbo(s.get("mov"))
            if fin:
                flechas.append(((lon, lat), fin[0], (s.get("exp_hora") or "").strip()))
            elif rumbo:
                dx, dy = rumbo
                flechas.append(((lon, lat), (lon + 3 * dx, lat + 3 * dy), ""))
        else:
            linea(tipo, s.get("pos", ""), s.get("mov", ""))
        linea(s.get("ext_tipo", ""), s.get("ext_pos", ""), s.get("ext_mov", ""), centro)
        linea(s.get("asoc_tipo", ""), s.get("asoc_pos", ""), "", centro)
    # Frente suelto que sale de una depresión, o del extremo de un frente de ella (el frío dictado
    # aparte desde el punto triple del ocluido): toma esa depresión. A menos de 2° cuenta como el mismo punto.
    cerca = lambda q, d: abs(q[0] - d[0]) <= 2 and abs(q[1] - d[1]) <= 2
    anclas = [((lon, lat), (lon, lat)) for t, lon, lat, _ in centros if t == "DEPRESION"]
    anclas += [(q, li[3]) for li in lineas if li[3] for q in (li[1][0], li[1][-1])]
    for li in lineas:
        tipo, pts, rumbo, centro = li
        if not centro and ms["lineas"][tipo].get("simbolos"):
            centro = next((c for q in (pts[0], pts[-1]) for punto, c in anclas if cerca(q, punto)), None)
        li[:] = [tipo, pts, (_circulacion(centro, pts) if centro else None) or rumbo, centro]
    return {
        "centros": centros,
        "lineas": [tuple(li[:3]) for li in lineas],
        "flechas": flechas,
        "anclas": [li[3] for li in lineas],
    }  # la depresión de cada línea (o None), mismo orden


def _letra(mc, zid):
    letra = mc.get("letras", {}).get(zid)
    return f'<tspan font-weight="700">{letra}</tspan> ' if letra else ""


def _grados(lat):
    g, m = divmod(round(abs(lat) * 60), 60)
    return f"{g}°{m:02d}'S" if m else f"{g}°S"


def svg(cat, b, sinopsis: bool = True, tipo: str | None = None, textos: dict | None = None) -> str:
    """Mapa de avisos. Con sinopsis=True suma la situación sinóptica (centros, frentes, movimiento).

    tipo: «rectangular» (el de siempre) o «polar» (sector con la Antártida); por defecto, el del
    catálogo (mapa → proyeccion).
    textos: {id de zona: texto} para la página web del mapa: cada zona lleva encima un área
    transparente (<g class="zona" data-zona=…>) con el texto como <title>, que aparece al pasar el mouse.
    """
    mc = cat["mapa"]
    col = mc["colores"]
    tipo = tipo or mc.get("proyeccion", "rectangular")
    polar = tipo == "polar"
    hg = hielos_geo(cat, b.get("hielos", ""))
    hay_hielo = hay_hielos(hg)
    if polar:
        vista = dict(mc["vista_polar"])
    else:
        vista = dict(mc["vista"])
        if hay_hielo:
            vista["sur"] = mc.get("vista_sur_con_hielos", vista["sur"])
    p = proyeccion(vista, tipo)

    def caja(oeste, sur, este, norte, attrs):
        """Una caja de lat/lon: <rect> en la rectangular, polígono con arcos en la polar."""
        if not polar:
            x, y, w, h = p.rect(oeste, sur, este, norte)
            return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" {attrs}/>'
        return f'<polygon points="{_puntos(p.cuadro(oeste, sur, este, norte))}" {attrs}/>'

    viento, oleaje, rects = zonas_en_aviso(cat, b)
    centros = centros_sin_area(b)
    ms = mc.get("sinopsis", {})
    sg = sinopsis_geo(cat, b) if sinopsis else {"centros": [], "lineas": [], "flechas": []}
    hay_sinopsis = bool(sg["centros"] or sg["lineas"])
    filas = 1 + hay_hielo + hay_sinopsis + 2  # avisos, hielos, sinopsis y referencias (dos filas)
    H = p.alto + 18 + 26 * filas
    mov = ms.get("movimiento", "#37474F")
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ANCHO} {H}" width="100%" role="img" '
        f'aria-label="Mapa de zonas con aviso de temporal y de olas{" y hielos" if hay_hielo else ""}'
        f'{" y situación sinóptica" if hay_sinopsis else ""}" font-family="sans-serif">',
        '<defs><pattern id="rayado-olas" width="8" height="8" patternUnits="userSpaceOnUse" '
        f'patternTransform="rotate(45)"><rect width="4" height="8" fill="{col["olas"]}" fill-opacity="0.75"/>'
        '</pattern><clipPath id="marco">'
        + (
            f'<polygon points="{_puntos(p.marco())}"/>'
            if polar
            else f'<rect x="0" y="0" width="{ANCHO}" height="{p.alto}"/>'
        )
        + "</clipPath>"
        '<marker id="flecha" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{mov}"/></marker></defs>',
        (
            f'<polygon points="{_puntos(p.marco())}" fill="{col["agua"]}"/>'
            if polar
            else f'<rect x="0" y="0" width="{ANCHO}" height="{p.alto}" fill="{col["agua"]}"/>'
        ),
        '<g clip-path="url(#marco)">',
    ]

    # grilla cada 10° (como el mapa de referencia del SMN); los rótulos van al final, arriba de todo
    paso, grilla = mc.get("grilla"), []
    if paso:
        lat = math.floor(vista["norte"] / paso) * paso
        while lat > vista["sur"]:
            grilla.append(("lat", lat))
            lat -= paso
        lon = math.floor(vista["oeste"] / paso) * paso + paso
        while lon < vista["este"]:
            grilla.append(("lon", lon))
            lon += paso
        for eje, v in grilla:
            if polar:
                pts = (
                    p.paralelo(v, vista["oeste"], vista["este"])
                    if eje == "lat"
                    else [p.xy(v, vista["norte"]), p.xy(v, vista["sur"])]
                )
                partes.append(
                    f'<polyline points="{_puntos(pts)}" fill="none" stroke="#B7C2CB" '
                    'stroke-width="0.6" stroke-dasharray="2 3"/>'
                )
                continue
            (x1, y1), (x2, y2) = (
                (p.xy(vista["oeste"], v), p.xy(vista["este"], v))
                if eje == "lat"
                else (p.xy(v, vista["norte"]), p.xy(v, vista["sur"]))
            )
            partes.append(
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#B7C2CB" stroke-width="0.6" '
                'stroke-dasharray="2 3"/>'
            )

    orden = [z["id"] for z in todas_las_zonas(cat) if z["grupo"] == "oceanicas"] + [
        z["id"] for z in todas_las_zonas(cat) if z["grupo"] == "costeras"
    ]
    for zid in orden:
        zona = mc["zonas"].get(zid)
        if not zona:
            continue
        v, o = zid in viento, zid in oleaje
        for r in zona["rect"]:
            relleno = col["viento"] if v else ("url(#rayado-olas)" if o else "none")
            op = "0.45" if v else "1"
            partes.append(caja(*r, f'fill="{relleno}" fill-opacity="{op}" stroke="{col["borde"]}" stroke-width="0.8"'))
            if v and o:
                partes.append(caja(*r, 'fill="url(#rayado-olas)"'))

    for (oeste, sur, este, norte), num in rects:
        partes.append(
            caja(
                oeste,
                sur,
                este,
                norte,
                f'fill="{col["viento"]}" fill-opacity="0.25" '
                f'stroke="{col["viento"]}" stroke-width="2" stroke-dasharray="6 4"',
            )
        )
        x, y = p.xy(oeste, sur)
        partes.append(
            f'<text x="{round(x + 6, 1)}" y="{round(y - 8, 1)}" font-size="12" font-weight="600" '
            f'fill="{col["viento"]}">Aviso {num}</text>'
        )

    if hay_hielo:
        hielo = col.get("hielo", "#5B8DB8")
        for pts in hg["areas"].values():
            puntos = " ".join(f"{x},{y}" for x, y in (p.xy(*q) for q in pts))
            partes.append(
                f'<polygon points="{puntos}" fill="{hielo}" fill-opacity="0.10" stroke="{hielo}" '
                f'stroke-width="1.2" stroke-dasharray="3 3"/>'
            )
        if len(hg["limite"]) >= 2:
            lim = [p.xy(*q) for q in hg["limite"]]
            if polar:  # cierra el polígono por fuera del marco, más al sur
                relleno = lim + p.paralelo(vista["sur"] - 8, hg["limite"][-1][0], hg["limite"][0][0])
            else:
                fondo = p.alto + 50  # cierra el polígono por debajo del marco
                relleno = lim + [(lim[-1][0], fondo), (lim[0][0], fondo)]
            partes.append(
                f'<polygon points="{" ".join(f"{x},{y}" for x, y in relleno)}" fill="{hielo}" '
                f'fill-opacity="0.22" stroke="none"/>'
            )
            partes.append(
                f'<polyline points="{" ".join(f"{x},{y}" for x, y in lim)}" fill="none" '
                f'stroke="{hielo}" stroke-width="2"/>'
            )

    for poligono in _costa(polar):
        puntos = " ".join(f"{x},{y}" for x, y in (p.xy(lon, lat) for lon, lat in poligono))
        partes.append(f'<polygon points="{puntos}" fill="{col["tierra"]}" stroke="#A8A291" stroke-width="0.7"/>')

    for nombre, lon, lat, grande in hg["tempanos"]:
        x, y = p.xy(lon, lat)
        r = 3.2 if grande else 2
        partes.append(
            f'<path d="M{x},{round(y - r * 1.3, 1)} L{round(x + r, 1)},{round(y + r * 0.7, 1)} '
            f'L{round(x - r, 1)},{round(y + r * 0.7, 1)} Z" fill="{col.get("tempano", "#1F4E79")}"/>'
        )
        if grande:
            partes.append(
                f'<text x="{x + 5}" y="{y + 3}" font-size="9" fill="{col.get("tempano", "#1F4E79")}" '
                f'paint-order="stroke" stroke="{col["agua"]}" stroke-width="2.5">{nombre}</text>'
            )

    # referencias del mapa viejo: países y estaciones NAVTEX
    for pa in mc.get("paises", []):
        x, y = p.xy(pa["lon"], pa["lat"])
        partes.append(
            f'<text x="{x}" y="{y}" text-anchor="middle" font-size="12" letter-spacing="2" '
            f'fill="#8A8374">{pa["nombre"]}</text>'
        )
    navtex = col.get("navtex", "#7A1F1F")
    for e in mc.get("estaciones_navtex", []):
        x, y = p.xy(e["lon"], e["lat"])
        partes.append(
            f'<circle cx="{x}" cy="{y}" r="3.5" fill="{navtex}" stroke="#FFFFFF" stroke-width="1.2">'
            f"<title>Estación NAVTEX {e['nombre']}</title></circle>"
        )
        if e.get("rotulo", True):
            partes.append(
                f'<text x="{x + e.get("dx", 6)}" y="{y + e.get("dy", 4)}" text-anchor="{e.get("ancla", "start")}" '
                f'font-size="8.5" font-style="italic" fill="{navtex}" paint-order="stroke" stroke="{col["agua"]}" '
                f'stroke-width="2.5">{e["nombre"]}</text>'
            )

    # situación sinóptica: líneas, movimiento y centros
    for (tipo, pts, avance), centro in zip(sg["lineas"], sg.get("anclas") or [None] * len(sg["lineas"]), strict=False):
        c = ms["lineas"][tipo]
        avance = avance or c.get("avance")  # (este, norte) → pantalla (y hacia abajo)
        partes.append(
            _frente(
                c,
                [p.xy(*q) for q in pts],
                (avance[0], -avance[1]) if avance else None,
                centro=p.xy(*centro) if centro else None,
            )
        )
    for ini, fin, rotulo in sg["flechas"]:
        (x1, y1), (x2, y2) = p.xy(*ini), p.xy(*fin)
        largo = math.hypot(x2 - x1, y2 - y1)
        if largo < 20:
            continue
        x1, y1 = round(x1 + (x2 - x1) * 13 / largo, 1), round(y1 + (y2 - y1) * 13 / largo, 1)  # sin tapar la letra
        partes.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{mov}" stroke-width="1.6" '
            f'stroke-dasharray="5 3" marker-end="url(#flecha)"/>'
        )
        if rotulo:
            partes.append(
                f'<text x="{x2 + 5}" y="{y2 + 12}" font-size="10" fill="{mov}" paint-order="stroke" '
                f'stroke="{col["agua"]}" stroke-width="2.5">{rotulo}</text>'
            )
    for tipo, lon, lat, pres in sg["centros"]:
        c = ms["centros"][tipo]
        x, y = p.xy(lon, lat)
        partes.append(
            f'<text x="{x}" y="{y + 7}" text-anchor="middle" font-size="20" font-weight="700" '
            f'fill="{c["color"]}" paint-order="stroke" stroke="{col["agua"]}" stroke-width="3">{c["letra"]}</text>'
        )
        if pres:
            partes.append(
                f'<text x="{x}" y="{y + 20}" text-anchor="middle" font-size="10" font-weight="600" '
                f'fill="{c["color"]}" paint-order="stroke" stroke="{col["agua"]}" stroke-width="2.5">{pres}</text>'
            )

    for zid in orden:
        zona = mc["zonas"].get(zid)
        if not zona:
            continue
        oeste, sur, este, norte = zona["rect"][0]
        costera = oeste <= -70
        if zona.get("rotulo_en"):
            x, y = p.xy(*zona["rotulo_en"])
            ancla = zona.get("ancla", "middle")
        elif costera:  # rótulo del lado del mar
            x, y = p.xy(este, (sur + norte) / 2)
            x -= 6
            ancla = "end"
        else:
            x, y = p.xy((oeste + este) / 2, (sur + norte) / 2)
            ancla = "middle"
        peso = "700" if zid in viento or zid in oleaje else "400"
        tam = "11" if costera or zona.get("rotulo_en") else "12"
        partes.append(
            f'<text x="{x}" y="{y + 4}" text-anchor="{ancla}" font-size="{tam}" font-weight="{peso}" '
            f'fill="{col["texto"]}" paint-order="stroke" stroke="{col["agua"]}" stroke-width="3">'
            f"{_letra(mc, zid)}{zona['rotulo']}</text>"
        )
    for lon, lat, num in centros:
        x, y = p.xy(lon, lat)
        # La letra va solo si la sinopsis no dibuja ya esa depresión en el mismo lugar
        ya = any(t == "DEPRESION" and abs(lo - lon) < 1 and abs(la - lat) < 1 for t, lo, la, _ in sg["centros"])
        partes.append(
            f'<circle cx="{x}" cy="{y}" r="16" fill="{col["viento"]}" fill-opacity="0.15" '
            f'stroke="{col["viento"]}" stroke-width="1.5" stroke-dasharray="4 3"/>'
            + (
                ""
                if ya
                else f'<text x="{x}" y="{y + 5}" text-anchor="middle" font-size="14" '
                f'font-weight="700" fill="{col["viento"]}">B</text>'
            )
            + f'<text x="{x + 20}" y="{y - 6}" font-size="12" font-weight="600" fill="{col["viento"]}" '
            f'paint-order="stroke" stroke="{col["agua"]}" stroke-width="3">Aviso {num}</text>'
        )
    for eje, v in grilla:
        if eje == "lat":
            x, y = p.xy(vista["este"], v)
            x = ANCHO if not polar else x
            partes.append(
                f'<text x="{round(x - 4, 1)}" y="{round(y - 3, 1)}" text-anchor="end" font-size="10" '
                f'fill="#6B7780">{abs(v)}°S</text>'
            )
        else:
            x, y = p.xy(v, vista["norte"])
            partes.append(
                f'<text x="{round(x + 3, 1)}" y="{round(y + 11, 1)}" font-size="10" fill="#6B7780">{abs(v)}°W</text>'
            )
    partes.append("</g>")
    if polar:  # contorno del sector
        partes.append(f'<polygon points="{_puntos(p.marco())}" fill="none" stroke="{col["borde"]}" stroke-width="1"/>')

    # leyenda
    y0 = p.alto + 16
    partes.append(
        f'<rect x="16" y="{y0}" width="18" height="14" fill="{col["viento"]}" fill-opacity="0.45" '
        f'stroke="{col["borde"]}"/><text x="40" y="{y0 + 12}" font-size="13" fill="{col["texto"]}">'
        "Aviso de temporal</text>"
    )
    partes.append(
        f'<rect x="190" y="{y0}" width="18" height="14" fill="url(#rayado-olas)" stroke="{col["borde"]}"/>'
        f'<text x="214" y="{y0 + 12}" font-size="13" fill="{col["texto"]}">Aviso de olas</text>'
    )
    partes.append(
        f'<rect x="340" y="{y0}" width="18" height="14" fill="{col["viento"]}" fill-opacity="0.25" '
        f'stroke="{col["viento"]}" stroke-width="2" stroke-dasharray="4 3"/>'
        f'<text x="364" y="{y0 + 12}" font-size="13" fill="{col["texto"]}">Aviso por coordenadas</text>'
    )
    if centros:
        partes.append(
            f'<circle cx="549" cy="{y0 + 7}" r="8" fill="{col["viento"]}" fill-opacity="0.15" '
            f'stroke="{col["viento"]}" stroke-width="1.2" stroke-dasharray="3 2"/>'
            f'<text x="549" y="{y0 + 11}" text-anchor="middle" font-size="10" font-weight="700" '
            f'fill="{col["viento"]}">B</text>'
            f'<text x="564" y="{y0 + 12}" font-size="13" fill="{col["texto"]}">Depresión (aviso sin área)</text>'
        )
    y1 = y0
    if hay_hielo:
        y1 += 26
        hielo, tempano = col.get("hielo", "#5B8DB8"), col.get("tempano", "#1F4E79")
        partes.append(
            f'<rect x="16" y="{y1}" width="18" height="14" fill="{hielo}" fill-opacity="0.22"/>'
            f'<line x1="16" y1="{y1}" x2="34" y2="{y1}" stroke="{hielo}" stroke-width="2"/>'
            f'<text x="40" y="{y1 + 12}" font-size="13" fill="{col["texto"]}">Hielo marino (límite)</text>'
        )
        partes.append(
            f'<rect x="190" y="{y1}" width="18" height="14" fill="{hielo}" fill-opacity="0.10" '
            f'stroke="{hielo}" stroke-width="1.2" stroke-dasharray="3 3"/>'
            f'<text x="214" y="{y1 + 12}" font-size="13" fill="{col["texto"]}">Área de témpanos</text>'
        )
        partes.append(
            f'<path d="M349,{y1 + 2} L353,{y1 + 12} L345,{y1 + 12} Z" fill="{tempano}"/>'
            f'<text x="364" y="{y1 + 12}" font-size="13" fill="{col["texto"]}">Témpano (con nombre: mayor a 10 MN)</text>'
        )
    if hay_sinopsis:
        y1 += 26
        x = 16
        items = []
        if sg["centros"]:
            ca = ms["centros"]
            items.append(
                (
                    f'<text x="{x}" y="{y1 + 13}" font-size="15" font-weight="700" fill="{ca["DEPRESION"]["color"]}">B</text>'
                    f'<text x="{x + 11}" y="{y1 + 13}" font-size="15" font-weight="700" fill="{ca["ANTICICLON"]["color"]}">A</text>',
                    ca["DEPRESION"]["leyenda"],
                )
            )
        for tipo, c in ms["lineas"].items():
            if any(t == tipo for t, _, _ in sg["lineas"]):
                muestra = {**c, "curva": False}
                items.append(
                    (
                        _frente(muestra, [(x - 2, y1 + 11), (x + 26, y1 + 11)], (0, -1), ancho=2, paso=14, inicio=7),
                        c["leyenda"],
                    )
                )
        if sg["flechas"]:
            items.append(
                (
                    f'<line x1="{x}" y1="{y1 + 8}" x2="{x + 20}" y2="{y1 + 8}" stroke="{mov}" stroke-width="1.6" '
                    f'stroke-dasharray="5 3" marker-end="url(#flecha)"/>',
                    "Movimiento",
                )
            )
        dy = 0  # si no entra en una fila, sigue en la de abajo
        for icono, texto in items:  # el ícono se arma en x=16 y se corre con un grupo
            ancho = 44 + round(len(texto) * 6.4) + 16
            if x > 16 and x + ancho > ANCHO:
                x, dy = 16, dy + 26
            partes.append(
                f'<g transform="translate({x - 16},{dy})">{icono}<text x="44" y="{y1 + 12}" font-size="13" '
                f'fill="{col["texto"]}">{texto}</text></g>'
            )
            x += ancho
        y1 += dy
    # referencias del mapa viejo: estación NAVTEX y áreas costeras con su letra y latitudes
    navtex = col.get("navtex", "#7A1F1F")
    refs = [
        f'<circle cx="25" cy="{{y}}" r="3.5" fill="{navtex}" stroke="#FFFFFF" stroke-width="1.2"/>'
        f'<text x="36" y="{{y4}}" font-size="11" font-style="italic" fill="{navtex}">Estación NAVTEX</text>'
    ]
    for zid, letra in mc.get("letras", {}).items():
        zona = mc["zonas"].get(zid)
        if not zona:
            continue
        rango = ""
        if min(r[0] for r in zona["rect"]) <= -70:  # costera: de dónde a dónde, como el mapa viejo
            rango = f" {_grados(max(r[3] for r in zona['rect']))} a {_grados(min(r[1] for r in zona['rect']))}"
        refs.append(
            f'<text x="16" y="{{y4}}" font-size="11" fill="{col["texto"]}"><tspan font-weight="700">{letra}</tspan> '
            f'{zona["rotulo"]}<tspan fill="#6B7780">{rango}</tspan></text>'
        )
    for i, r in enumerate(refs):
        fila, columna = divmod(i, 4)
        yy = y1 + 26 * (fila + 1) + 7
        partes.append(
            f'<g transform="translate({columna * 186},0)">'
            + r.replace("{y}", str(yy)).replace("{y4}", str(yy + 4))
            + "</g>"
        )
    alto = y1 + 26 * 2 + 28  # hasta la última fila de referencias
    # Fuente de olas y hielos (SHN), al pie
    for i, renglon in enumerate(mc.get("nota_fuente", [])):
        partes.append(
            f'<text x="16" y="{alto + 4 + 15 * i}" font-size="11" font-style="italic" fill="#5A6670">{renglon}</text>'
        )
    if mc.get("nota_fuente"):
        alto += 15 * len(mc["nota_fuente"]) + 6
    if alto != H:  # la leyenda de la sinopsis ocupó más de una fila
        partes[0] = partes[0].replace(f'viewBox="0 0 {ANCHO} {H}"', f'viewBox="0 0 {ANCHO} {alto}"')
    if textos:  # áreas para la página web (arriba de todo)
        partes.append('<g clip-path="url(#marco)">')
        for zid in orden:  # oceánicas primero: las costeras quedan encima
            zona = mc["zonas"].get(zid)
            if not zona or not textos.get(zid):
                continue
            partes.append(
                f'<g class="zona" data-zona="{zid}" tabindex="0"><title>{_esc(textos[zid])}</title>'
                + "".join(caja(*r, 'fill="#000" fill-opacity="0"') for r in zona["rect"])
                + "</g>"
            )
        partes.append("</g>")
    partes.append("</svg>")
    return "".join(partes)


def _esc(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
