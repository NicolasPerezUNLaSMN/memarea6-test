"""Atajos para armar boletines de prueba sin escribir todo el dict."""
from core import modelo


def W(dir, fuerza="", raf="", raf_int="", cambios=()):
    v = modelo.nuevo_viento()
    v.update(dir=dir, fuerza=fuerza, rafagas=raf, raf_int=raf_int, cambios=list(cambios))
    return v


def C(tipo, dir="", fuerza="", raf="", hora="", tempo=False, raf_int=""):
    c = modelo.nuevo_cambio()
    c.update(tipo=tipo, dir=dir, fuerza=fuerza, rafagas=raf, hora=hora, tempo=tempo, raf_int=raf_int)
    return c


def F(*fen, prob="PROB", cal="", mom="", evol="", con=""):
    it = modelo.nuevo_item_fenomeno()
    it.update(fen=list(fen), prob=prob, cal=cal, momento=mom, evol=evol, conector=con)
    return it


def V(v1, hasta="", ocnl=""):
    return {"v1": v1, "hasta": hasta, "ocnl": ocnl}


def SZ(viento, fen, vis, div=None, sin=False, obs=""):
    s = modelo.nueva_subzona()
    s.update(viento=viento, fenomenos={"sin_fenomenos": sin, "items": list(fen)}, vis=vis, obs=obs)
    if div:
        s["division"] = div
    return s


def COND(*pares):
    return {"tipo": "condiciones", "conds": [{"id": "x", "rel": r, "valor": v} for r, v in pares]}


RESTO = {"tipo": "resto", "conds": []}


def con_espaciado(txt):
    """Aplica a un boletín emitido (WWST01/02) el espaciado pedido el 01/12/2026.

    Un renglón en blanco después de los hielos, entre los sistemas de la
    sinopsis y entre las zonas (las partes de una zona dividida, que arrancan
    con espacio, quedan pegadas a su zona).
    """
    import re
    L = txt.split("\n")
    out, seccion = [], None
    for i, l in enumerate(L):
        if re.match(r"^(2 PARTE|PART 2) ", l):
            seccion, previo = "sinopsis", "titulo"
        elif re.match(r"^(3 PARTE|PART 3) ", l):
            seccion = None
        elif l in ("ZONAS COSTERAS:", "AREAS OCEANICAS:", "COASTAL AREAS:", "OCEANIC AREAS:"):
            seccion, previo = "zonas", "titulo"
        elif not l or l.startswith("-----"):
            seccion = None
        elif seccion == "sinopsis":
            hielo_linea = bool(re.match(r"^\d{6} UTC ", l))
            es_sistema = previo in ("sistema", "hielos_fin") or (previo == "titulo" and not _parece_hielo(L, i))
            if es_sistema and previo != "titulo":
                out.append("")
            previo = "hielos_fin" if hielo_linea else ("sistema" if es_sistema else "hielos")
        elif seccion == "zonas":
            if previo != "titulo" and not l.startswith(" "):
                out.append("")
            previo = "zona"
        out.append(l)
    return "\n".join(out)


def _parece_hielo(L, i):
    """¿El renglón i (primero de la parte 2) es el comienzo del informe de hielos?"""
    import re
    return bool(re.match(r"^(INFORME DE HIELOS|SEA ICE AND ICEBERGS REPORT|\d{6} UTC )", L[i]))
