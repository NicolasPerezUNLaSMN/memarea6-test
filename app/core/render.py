"""Generación determinística de los textos del boletín en español e inglés.

Todo sale del catálogo. La IA solo interviene en los textos libres, cuyas
traducciones llegan ya resueltas en b["traducciones"].
"""

import datetime as dt
import html as html_lib
import re
import unicodedata

from .catalogo import todas_las_zonas

MESES_EN = [
    "JANUARY",
    "FEBRUARY",
    "MARCH",
    "APRIL",
    "MAY",
    "JUNE",
    "JULY",
    "AUGUST",
    "SEPTEMBER",
    "OCTOBER",
    "NOVEMBER",
    "DECEMBER",
]
LANGS = ("es", "en")


# ------------------------------------------------------------------ util
def normalizar(s: str) -> str:
    """Mayúsculas, sin tildes (se conservan Ñ y º), espacios simples."""
    if not s:
        return ""
    s = s.upper().replace("Ñ", "\x00")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    s = s.replace("\x00", "Ñ")
    return re.sub(r"\s+", " ", s).strip()


def unir(*partes) -> str:
    return " ".join(p.strip() for p in partes if p and p.strip())


def traduccion(b: dict, texto: str) -> str:
    t = normalizar(texto)
    en = b.get("traducciones", {}).get(t)
    return normalizar(en) if en else f"[TRADUCIR: {t}]"


# ------------------------------------------------------------------ fechas
def tiempos(b: dict) -> dict:
    fecha = dt.date.fromisoformat(b["fecha"])
    if b["corrida"] == "12":
        emision = dt.datetime(fecha.year, fecha.month, fecha.day, 12, 0)
        sinop, ini = "09:00", "12:00"
    else:
        emision = dt.datetime(fecha.year, fecha.month, fecha.day)  # «020000», como el emitido el 02/12/2026
        sinop, ini = "21:00", "00:00"
    fin = fecha + dt.timedelta(days=1)
    return {
        "emision": emision,
        "sinop": sinop,
        "ini": ini,
        "fin_hora": ini,
        "fin": fin,
        "inicio": dt.datetime(fecha.year, fecha.month, fecha.day, int(ini[:2])),
        "id": emision.strftime("%d%H%M"),
    }


def fecha_txt(formato: str, d, hora: str = "") -> str:
    """Fecha según el formato del catálogo: {d} día, {dd} día con cero, {mm} mes, {aaaa} año."""
    return formato.format(d=d.day, dd=f"{d.day:02d}", mm=f"{d.month:02d}", aaaa=d.year, hora=hora)


def nombre_archivos(b: dict) -> dict:
    t = tiempos(b)
    return {
        "es": f"WWST01_SABM_{t['id']}.txt",
        "en": f"WWST02_SABM_{t['id']}.txt",
        "comb": f"WWST_SABM_{t['id']}_ES_EN.txt",
        "navtex": f"WWST03_SABM_{t['id']}.txt",
    }


# ------------------------------------------------------------------ viento
def _rafagas(cat, tipo, n, lang):
    r = cat["viento"]["rafagas"]
    if tipo == "CON":
        return r["con"][lang]
    if tipo == "INT":
        return r["intensidad"][lang].format(n=n.strip())
    return ""


def viento(cat, v, lang):
    partes = [v["dir"], v["fuerza"], _rafagas(cat, v["rafagas"], v.get("raf_int", ""), lang)]
    for c in v.get("cambios", []):
        hora = cat["viento"]["hora"][lang].format(h=c["hora"].strip()) if c.get("hora", "").strip() else ""
        partes += [
            cat["viento"]["tempo"] if c.get("tempo") else "",
            c["tipo"],
            c.get("dir", ""),
            c.get("fuerza", ""),
            _rafagas(cat, c.get("rafagas", ""), c.get("raf_int", ""), lang),
            hora,
        ]
    return unir(*partes)


def fuerzas_sostenidas(v) -> list[int]:
    """Valores de fuerza del viento (sin contar intensidad de ráfagas)."""
    vals = []
    for f in [v.get("fuerza", "")] + [c.get("fuerza", "") for c in v.get("cambios", [])]:
        vals += [int(x) for x in re.findall(r"\d+", f or "")]
    return vals


# ------------------------------------------------------------------ fenómenos
def _item(cat, it, lang):
    fc = cat["fenomenos"]
    nombres = [fc["lista"][f][lang] for f in it.get("fen", []) if f in fc["lista"]]
    union = fc.get("union", {}).get(lang, " ")
    if union.strip() and len(nombres) > 1:  # si la unión fuera « AND »: «RAIN, SH AND STORMS»
        fen = ", ".join(nombres[:-1]) + union + nombres[-1]
    else:
        fen = unir(*nombres)
    prob = fc["probabilidad"].get(it.get("prob", ""), {}).get(lang, "")
    cal = fc["calificativo"].get(it.get("cal", ""), {}).get(lang, "")
    mom_d = fc["momento"].get(it.get("momento", ""), {})
    mom = mom_d.get(lang, "")
    evo = fc["evolucion"].get(it.get("evol", ""), {}).get(lang, "")
    if "{f}" in cal:  # «TORMENTAS AISLADAS, ALGUNAS FUERTES» / «ISOL STORMS, SOME HVY»
        nucleo = unir(prob, cal.replace("{f}", fen))
    else:
        nucleo = unir(prob, fen, cal) if lang == "es" else unir(prob, cal, fen)
    cola = unir(evo, mom) if mom_d.get("despues") else unir(mom, evo)
    mom_evo = fc["momento"].get(it.get("momento_evol", ""), {}).get(lang, "")
    hora_evo = ""
    if it.get("hora_evol", "").strip() and it.get("evol"):
        tipo = it.get("hora_evol_tipo") or "el"
        hora_evo = fc["hora_evolucion"][tipo][lang].format(h=it["hora_evol"].strip())
    return unir(nucleo, cola, mom_evo, hora_evo)


def fenomenos(cat, f, lang):
    if f.get("sin_fenomenos"):
        return cat["fenomenos"]["sin_fenomenos"][lang]
    partes = []
    for i, it in enumerate(f.get("items", [])):
        if i > 0:
            partes.append(cat["fenomenos"]["conector"].get(it.get("conector", ""), {}).get(lang, ""))
        partes.append(_item(cat, it, lang))
    return unir(*partes)


# ------------------------------------------------------------------ visibilidad
def visibilidad(cat, v, lang):
    vc = cat["visibilidad"]
    if not v.get("v1"):
        return ""
    txt = unir(vc["prefijo"], vc["valores"][v["v1"]][lang])
    hasta = unir(vc["hasta"][lang], vc["valores"][v["hasta"]][lang]) if v.get("hasta") else ""
    ocnl = unir(vc["ocnl"][lang], vc["valores"][v["ocnl"]][lang]) if v.get("ocnl") else ""
    return unir(txt, ocnl, hasta) if v.get("ocnl_antes") else unir(txt, hasta, ocnl)


# ------------------------------------------------------------------ zonas
def etiqueta_division(cat, d, lang):
    sc = cat["subdivision"]
    if d["tipo"] == "resto":
        return sc["resto"][lang]
    if d["tipo"] == "cuadrante":
        return sc["cuadrante"][lang].format(c=d.get("cuadrante", ""))
    if d["tipo"] == "coordenadas":
        return sc["coordenadas"][lang].format(**{k: normalizar(d.get(k, "")) for k in ("lat1", "lat2", "lon1", "lon2")})
    return sc["union"].join(f"{sc['relaciones'][c['rel']][lang]} {normalizar(c['valor'])}" for c in d.get("conds", []))


def linea_subzona(cat, b, zona, sz, dividida, lang, continuacion=False):
    """Renglón de una zona o parte de zona.

    continuacion=True: segunda parte en adelante de una zona dividida, que no
    repite el nombre de la zona (« RESTO DEL AREA: …», como en lo emitido).
    """
    etiqueta = zona[lang]
    if dividida:
        etiqueta = f"{etiqueta} {etiqueta_division(cat, sz['division'], lang)}"
        if continuacion:
            prefijo = cat["encabezado"].get("prefijo_continuacion", " ")
            etiqueta = f"{prefijo}{etiqueta_division(cat, sz['division'], lang)}"
    obs = ""
    if sz.get("obs", "").strip():
        obs = normalizar(sz["obs"]) if lang == "es" else traduccion(b, sz["obs"])
    cuerpo = unir(
        viento(cat, sz["viento"], lang), fenomenos(cat, sz["fenomenos"], lang), obs, visibilidad(cat, sz["vis"], lang)
    )
    return f"{etiqueta}: {cuerpo}"


def bloques_grupo(cat, b, grupo, lang) -> list[list[str]]:
    """Un bloque de renglones por zona incluida (las partes de una zona dividida van juntas)."""
    out = []
    for z in cat["zonas"][grupo]:
        zd = b["zonas"].get(z["id"])
        if not zd or not zd.get("incluir"):
            continue
        dividida = len(zd["subzonas"]) > 1
        out.append(
            [linea_subzona(cat, b, z, sz, dividida, lang, continuacion=i > 0) for i, sz in enumerate(zd["subzonas"])]
        )
    return out


def intercalar(bloques: list[list[str]], blancos: int) -> list[str]:
    """Une bloques de renglones dejando `blancos` renglones en blanco entre uno y otro."""
    out = []
    for i, bloque in enumerate(bloques):
        out += ([""] * blancos if i else []) + bloque
    return out


def avisos_visibles(cat, b) -> list[dict]:
    """Avisos de temporal que van al texto: los cesados no se escriben (siguen en los datos para la numeración)."""
    if cat["avisos"].get("mostrar_ceses", False):
        return list(b["avisos"])
    return [a for a in b["avisos"] if a.get("estado") != "cese"]


def ordenar_avisos(cat, avisos, donde) -> list[dict]:
    """Orden de los avisos por número: en WWST01/02 del más nuevo al más viejo y en
    el NAVTEX al revés, como en lo emitido (catálogo: avisos.orden). Sin número, al final."""
    orden = cat["avisos"].get("orden", {}).get(donde)
    if orden not in ("asc", "desc"):
        return list(avisos)
    con = [a for a in avisos if str(a.get("numero", "")).strip().isdigit()]
    sin = [a for a in avisos if a not in con]
    return sorted(con, key=lambda a: int(a["numero"]), reverse=orden == "desc") + sin


def lineas_grupo(cat, b, grupo, lang):
    return [l for bloque in bloques_grupo(cat, b, grupo, lang) for l in bloque]


# ------------------------------------------------------------------ avisos
def _viento_aviso(ac, a, lang):
    """«VIENTO FUERZA 9 DEL SW», «… ALREDEDOR DE LA MISMA» (dir = ALREDEDOR) o sin dirección."""
    d = a.get("dir", "")
    if d == "ALREDEDOR":
        return ac["viento_alrededor"][lang].format(f=a["fuerza"])
    return (ac["viento"] if d else ac["viento_sin_dir"])[lang].format(f=a["fuerza"], dir=d)


def linea_aviso(cat, b, a, lang):
    ac = cat["avisos"]
    estado = ac["estados"][a.get("estado") or "nuevo"]
    if a.get("estado") in ("cese", "fuera_area"):
        return estado["linea"][lang].format(n=a["numero"].strip(), texto="")
    causa = ac["causas"][a["causa"]]
    if a["causa"] == "OTRA":
        detalle = normalizar(a["detalle"]) if lang == "es" else traduccion(b, a["detalle"])
    else:
        detalle = normalizar(a.get("detalle", ""))
    partes = [
        causa[lang].format(d=detalle),
        ac["verbo"][a["verbo"]][lang],
        _viento_aviso(ac, a, lang),
        ac["rafagas"][lang] if a.get("rafagas") else "",
    ]
    zonas = {z["id"]: z for z in todas_las_zonas(cat)}
    nombres = []
    for zid in a.get("zonas", []):
        z = zonas[zid]
        nombres.append(z.get(f"aviso_{lang}", z[lang]))
    donde = []
    if nombres:
        donde.append(ac["en_zonas"][lang].format(z=" ".join(nombres)))
    if a.get("coords", "").strip():
        donde.append(ac["entre"][lang].format(c=normalizar(a["coords"])))
    partes.append(ac["union_zonas_coords"][lang].join(donde))
    if a.get("desde", "").strip():
        partes.append(ac["desde"][lang].format(h=a["desde"].strip()))
    if a.get("hasta", "").strip():
        partes.append(ac["hasta"][lang].format(h=a["hasta"].strip()))
    return estado["linea"][lang].format(n=a["numero"].strip(), texto=unir(*partes))


# ------------------------------------------------------------------ sinopsis
def linea_sistema(cat, s, lang):
    sc = cat["sinopsis"]
    t = sc["tipos"][s["tipo"]]
    pos = normalizar(s.get("pos", ""))
    if pos and t.get("prefijo_pos"):
        pos = f"{t['prefijo_pos'][lang]} {pos}"
    zonas_cat = {z["id"]: z for z in todas_las_zonas(cat)}
    zonas = [zonas_cat[z] for z in s.get("zonas") or [] if z in zonas_cat]
    if zonas and not pos and s["tipo"] in sc.get("en_zona", {}):  # «CFNT EN AREA PASAJE DE DRAKE …»
        nombres = " ".join(z.get(f"aviso_{lang}", z[lang]) for z in zonas)
        base = sc["en_zona"][s["tipo"]][lang].format(p=s.get("presion", "").strip(), z=nombres)
    else:
        base = t[lang].format(p=s.get("presion", "").strip(), pos=pos)
    partes = [base, s.get("mov", ""), *s.get("evol", [])]
    if s.get("exp_pos", "").strip() or s.get("exp_hora", "").strip():
        partes.append(
            sc["esperado"][lang].format(pos=normalizar(s.get("exp_pos", "")), h=s.get("exp_hora", "").strip())
        )
    if s.get("ext_tipo"):
        frente = sc["frentes_extiende"].get(s["ext_tipo"], {}).get(lang, s["ext_tipo"])
        partes += [sc["extiende"][lang].format(f=frente, pos=normalizar(s.get("ext_pos", ""))), s.get("ext_mov", "")]
        if s.get("ext_exp_pos", "").strip() or s.get("ext_exp_hora", "").strip():
            partes.append(
                sc["esperado"][lang].format(
                    pos=normalizar(s.get("ext_exp_pos", "")), h=s.get("ext_exp_hora", "").strip()
                )
            )
    if s.get("asoc_tipo") in sc["tipos"] and "asociado" in sc:
        frente = sc["tipos"][s["asoc_tipo"]][lang].format(p="", pos=normalizar(s.get("asoc_pos", "")))
        partes.append(sc["asociado"][lang].format(f=frente))
    return re.sub(r" {2,}", " ", unir(*partes))


def bloques_hielo(cat, texto) -> dict:
    """Separa un informe de hielos en sus bloques por idioma.

    Devuelve {"es": ..., "en": ...} con lo que haya; cada bloque ya en una
    sola línea, sin título ni pedido final.
    """
    hc = cat["hielos"]
    t = normalizar(texto)
    marcas = sorted(
        (t.find(normalizar(titulo)), lang, normalizar(titulo))
        for lang, titulo in hc.get("titulos", {}).items()
        if normalizar(titulo) in t
    )
    if not marcas:
        return {"es": _limpiar_hielo(hc, t)}
    out = {}
    for i, (pos, lang, titulo) in enumerate(marcas):
        fin = marcas[i + 1][0] if i + 1 < len(marcas) else len(t)
        out[lang] = _limpiar_hielo(hc, t[pos + len(titulo) : fin])
    return out


def _limpiar_hielo(hc, t):
    for frase in hc.get("quitar_desde", []):
        i = t.find(normalizar(frase))
        if i >= 0:
            t = t[:i]
    return unir(t)


def lineas_olas(cat, b, lang) -> list[str]:
    """Avisos de olas numerados (ver registro.numerar) y sus ceses."""
    from . import olas

    if not (b.get("olas") or "").strip():
        return []
    oc = cat["olas"]
    zonas = {z["id"]: z for z in todas_las_zonas(cat)}
    numeros, estados = b.get("olas_numeros", {}), b.get("olas_estados", {})
    out = []
    for a in olas.seleccionados(b, cat):
        n = numeros.get(a["clave"], "")
        texto = olas.linea(cat, zonas, a, lang, n=n, estado=estados.get(str(n), "nuevo"))
        out.append(texto or (a["original"] if lang == "en" else f"[TRADUCIR: {a['original']}]"))
    out += [oc["linea_cese"][lang].format(n=n) for n in b.get("olas_ceses", [])]
    if not out:
        txt = oc["sin_avisos"][lang]
        return [txt] if txt else []
    return ([oc["titulo"][lang]] if oc["titulo"][lang] else []) + out


def hielos_tal_cual(cat, texto, lang) -> list[str]:
    """Renglones del informe de hielos tal como llegan (con título y espacios), en el idioma pedido.

    Si el informe trae los dos idiomas, se usa el bloque de cada uno; si trae
    solo el castellano, el inglés se arma con los reemplazos del catálogo.
    Un informe pegado en un solo renglón no tiene versión «tal cual».
    """
    hc = cat["hielos"]
    renglones = [r.rstrip("\r") for r in texto.replace("\r\n", "\n").split("\n") if r.strip()]
    if len(renglones) < 2:
        return []
    titulos = {lang_: normalizar(t) for lang_, t in hc.get("titulos", {}).items()}
    bloques, actual = {}, "es"
    for r in renglones:
        nuevo = next((l for l, t in titulos.items() if normalizar(r).startswith(t)), None)
        if nuevo:
            actual = nuevo
        bloques.setdefault(actual, []).append(r)
    for lang_, rs in bloques.items():  # sin el pedido final de informar témpanos
        corte = next(
            (i for i, r in enumerate(rs) if any(normalizar(f) in normalizar(r) for f in hc.get("quitar_desde", []))),
            None,
        )
        bloques[lang_] = rs[:corte]
    if lang in bloques:
        return bloques[lang]
    out = []
    for r in bloques.get("es", []):
        r = r.replace(hc["titulos"]["es"], hc["titulos"].get(lang, hc["titulos"]["es"]))
        for patron, reemplazo in hc["reemplazos"]:
            r = re.sub(patron, reemplazo, r)
        out.append(r)
    return out


def hielos(cat, texto, lang):
    bloques = bloques_hielo(cat, texto)
    if lang in bloques:
        return bloques[lang]
    t = bloques.get("es", "")
    for patron, reemplazo in cat["hielos"]["reemplazos"]:
        t = re.sub(patron, reemplazo, t)
    return t


# ------------------------------------------------------------------ boletín
def generar(cat: dict, b: dict, lang: str) -> str:
    e = cat["encabezado"][lang]
    t = tiempos(b)
    em = t["emision"]
    linea_fecha = fecha_txt(e["linea_fecha"], em, f"{em:%H:%M}")
    fecha_fin = fecha_txt(e["fecha_fin"], t["fin"])

    enc = cat["encabezado"]

    def blanco(clave):
        n = enc.get("renglones_en_blanco", {}).get(clave, 0)
        return [""] * (n.get(lang, 0) if isinstance(n, dict) else n)

    control = enc.get("caracteres_control", False)
    L = (["\x01"] if control else []) + [
        f"{e['id']} {t['id']}",
        *e["lineas_fijas_1"],
        linea_fecha,
        *e["lineas_fijas_2"],
    ]

    avisos = ordenar_avisos(cat, avisos_visibles(cat, b), "texto")
    if avisos:
        L.append(e["parte1_con_avisos"])
        L += [linea_aviso(cat, b, a, lang) for a in avisos]
    else:
        L += e["parte1_sin_avisos"]
    L += lineas_olas(cat, b, lang)

    L += blanco("antes_parte2")
    L.append(e["parte2"].format(hora=t["sinop"]))
    L += intercalar([[linea_sistema(cat, s, lang)] for s in b["sinopsis"]], len(blanco("entre_sistemas")))
    # Los hielos van después de los sistemas (frentes, depresiones…): pedido del 10/12/2026.
    if b.get("hielos", "").strip():
        if b["sinopsis"]:
            L += blanco("antes_hielos")
        if enc.get("hielos_tal_cual"):
            L += hielos_tal_cual(cat, b["hielos"], lang)
        L.append(hielos(cat, b["hielos"], lang))

    L += blanco("antes_parte3")
    L.append(e["parte3"].format(ini=t["ini"], fin=t["fin_hora"], fecha_fin=fecha_fin))
    entre_zonas = len(blanco("entre_zonas"))
    costeras = intercalar(bloques_grupo(cat, b, "costeras", lang), entre_zonas)
    oceanicas = intercalar(bloques_grupo(cat, b, "oceanicas", lang), entre_zonas)
    if costeras:
        L += [e["costas"], *costeras]
    if oceanicas:
        L += (blanco("antes_oceanicas") if costeras else []) + [e["oceanicas"], *oceanicas]

    L += blanco("antes_pie")
    L += enc["pie"]
    if control:
        L[-1] += "\x03"
    return "\n".join(L) + "\n"


def generar_todo(cat: dict, b: dict) -> dict:
    es, en = generar(cat, b, "es"), generar(cat, b, "en")
    sep = cat["encabezado"]["separador_combinado"]
    return {"es": es, "en": en, "comb": f"{es}{sep}\n\n{en}", "navtex": generar_navtex(cat, b)}


def textos_libres(b: dict) -> list[str]:
    """Textos que necesitan traducción con IA (normalizados, sin duplicados)."""
    out = []
    for zd in b["zonas"].values():
        if zd.get("incluir"):
            out += [sz["obs"] for sz in zd["subzonas"] if sz.get("obs", "").strip()]
    out += [a["detalle"] for a in b["avisos"] if a["causa"] == "OTRA" and a.get("detalle", "").strip()]
    vistos, res = set(), []
    for t in map(normalizar, out):
        if t not in vistos:
            vistos.add(t)
            res.append(t)
    return res


# ------------------------------------------------------------------ NAVTEX
def que_va_al_navtex(cat: dict, b: dict) -> list[str]:
    """Resumen para mostrar: avisos y sistemas marcados para el NAVTEX (sin los avisos cesados)."""
    out = [f"Aviso {a['numero'] or '(sin número)'}" for a in avisos_visibles(cat, b) if a.get("navtex")]
    for s in b["sinopsis"]:
        if s.get("navtex"):
            linea = linea_sistema(cat, s, "es")
            out.append(linea if len(linea) <= 45 else linea[:44].rsplit(" ", 1)[0] + " …")
    return out


def generar_navtex(cat: dict, b: dict) -> str:
    """Boletín para estaciones NAVTEX (WWST03), en inglés, con el formato del catálogo."""
    nc = cat["navtex"]
    t = tiempos(b)
    em = t["emision"]
    extra = nc.get("renglones_extra", {})
    L = [
        f"{nc['id']} {t['id']}",
        nc["titulo"],
        nc["fecha"].format(mes=MESES_EN[em.month - 1], dia=em.day, dd=f"{em.day:02d}", hora=f"{em:%H:%M}"),
        *nc["lineas_fijas"],
    ]
    avisos = ordenar_avisos(cat, [a for a in avisos_visibles(cat, b) if a.get("navtex")], "navtex")

    def blancos(clave):
        n = extra.get(clave, 0)
        return [""] * (n["con_avisos" if avisos else "sin_avisos"] if isinstance(n, dict) else n)

    L += blancos("despues_encabezado")
    L += [nc["avisos_titulo"], *(linea_aviso(cat, b, a, "en") for a in avisos)] if avisos else [nc["sin_avisos"]]
    L += blancos("despues_avisos")

    L.append(nc["sinopsis_titulo"])
    L += [linea_sistema(cat, s, "en") for s in b["sinopsis"] if s.get("navtex")]
    L.append(
        nc["pronostico"].format(
            ini=t["ini"], fin=t["fin_hora"], fecha_fin=fecha_txt(cat["encabezado"]["en"]["fecha_fin"], t["fin"])
        )
    )

    L.append(nc["estaciones_titulo"])
    zonas = {z["id"]: z for z in todas_las_zonas(cat)}
    for est in nc["estaciones"]:
        textos = []
        for zid in est["zonas"]:
            zd = b["zonas"].get(zid)
            if not zd or not zd.get("incluir"):
                continue
            dividida = len(zd["subzonas"]) > 1
            for sz in zd["subzonas"]:
                linea = linea_subzona(cat, b, zonas[zid], sz, dividida, "en").split(": ", 1)[1]
                if dividida:
                    linea = f"{etiqueta_division(cat, sz['division'], 'en')}: {linea}"
                if nc.get("repetir_iguales") or linea not in textos:
                    textos.append(linea)
        if textos:
            L.append(
                f"{est['nombre']}:{est.get('separador', '    ')}"
                + nc["separador_zonas"].join(textos)
                + est.get("final", "")
            )
    L += [""] * extra.get("antes_pie", 0)
    L += cat["encabezado"]["pie"]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ páginas web
def html(cat, texto: str, lang: str, formato: str | None = None) -> str:
    """navegae.htm (es) / navegai.htm (en), desde el texto final del boletín (también el retocado en pantalla):
    la web dice lo mismo que lo transmitido.

    formato «anterior» (el de uso): un <p> por renglón, idéntico al sistema viejo. Lo lee otro proceso:
    el formato «secciones» (10/12/2026: página con un título por parte, nombres destacados, hielos en letra
    fija) lo rompió y se volvió al anterior el 11/12/2026. Se elige en `catalogo.yaml` → `html.formato`.
    """
    if (formato or cat["html"].get("formato", "anterior")) == "anterior":
        return html_anterior(cat, texto, lang)
    return html_secciones(cat, texto, lang)


def _renglones_limpios(texto: str) -> list[str]:
    """Renglones sin caracteres de control (SOH/ETX), sin espacios finales ni renglones vacíos al final."""
    limpio = re.sub(r"[\x00-\x08\x0b-\x1f]", "", texto.replace("\r\n", "\n"))
    renglones = [r.rstrip() for r in limpio.split("\n")]
    while renglones and not renglones[-1]:
        renglones.pop()
    return renglones


def _esc(t: str) -> str:
    """Texto para HTML, solo ASCII (la Ñ como referencia), así no depende de la codificación del archivo."""
    return html_lib.escape(t, quote=False).encode("ascii", "xmlcharrefreplace").decode("ascii")


def html_secciones(cat, texto: str, lang: str) -> str:
    """Página con secciones: encabezado, 1 parte (avisos), 2 parte (sistemas y hielos), 3 parte (zonas)."""
    e, enc = cat["encabezado"][lang], cat["encabezado"]
    titulo_hielos = cat["hielos"]["titulos"][lang]
    resumen_hielos = re.compile(r"\d{6} UTC 1\.")
    continuacion = enc.get("prefijo_continuacion", " ")

    def parte(r):
        if r in (e["parte1_con_avisos"], e["parte1_sin_avisos"][0]):
            return "p1"
        for k in ("parte2", "parte3"):
            if r.startswith(e[k].split("{")[0]):
                return "p" + k[-1]
        return None

    secciones, actual = {"cab": []}, "cab"
    for r in _renglones_limpios(texto):
        if not r.strip() or r in enc["pie"]:
            continue
        if parte(r):
            actual = parte(r)
            secciones[actual] = [r]
        else:
            secciones[actual].append(r)

    def renglon_dl(r):
        """«NOMBRE: texto» → nombre destacado; un renglón de continuación va dentro de la zona anterior."""
        if r.startswith(continuacion) and not continuacion.strip():
            nombre, _, resto = r.strip().partition(": ")
            return f"<dd><b>{_esc(nombre)}:</b> {_esc(resto)}</dd>" if resto else f"<dd>{_esc(r.strip())}</dd>"
        nombre, _, resto = r.partition(": ")
        return f"<dt>{_esc(nombre)}</dt>\n<dd>{_esc(resto)}</dd>" if resto else f"<dd>{_esc(r)}</dd>"

    cab = secciones["cab"]
    titulo = next((x for x in cab if "METAREA" in x), cab[0] if cab else "").strip(" -")
    fecha = next((x for x in cab if re.search(r"\d UTC\.?$", x)), "")
    resto_cab = [x for x in cab if x.strip(" -") != titulo and x != fecha]
    out = [
        "<!DOCTYPE html>",
        f'<html lang="{lang}">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{_esc(titulo)} {_esc(fecha)}</title>",
        f"<style>{cat['html']['estilo']}</style>",
        "</head>",
        "<body>",
        "<header>",
        f"<h1>{_esc(titulo)}</h1>",
        f'<p class="fecha">{_esc(fecha)}</p>',
        "<p>" + "<br>\n".join(_esc(x) for x in resto_cab) + "</p>",
        "</header>",
    ]

    if "p1" in secciones:
        t, *avisos = secciones["p1"]
        out += ["<section>", f"<h2>{_esc(t)}</h2>"]
        if avisos and all(": " in a for a in avisos):
            out += ["<dl>", *(renglon_dl(a) for a in avisos), "</dl>"]
        else:
            out += [f"<p>{_esc(a)}</p>" for a in avisos]
        out.append("</section>")

    if "p2" in secciones:
        t, *resto = secciones["p2"]
        i = next((n for n, r in enumerate(resto) if r.startswith(titulo_hielos) or resumen_hielos.match(r)), len(resto))
        sistemas, hielos = resto[:i], resto[i:]
        out += ["<section>", f"<h2>{_esc(t)}</h2>"]
        if sistemas:
            out += ["<ul>", *(f"<li>{_esc(x)}</li>" for x in sistemas), "</ul>"]
        if hielos and hielos[0].startswith(titulo_hielos):
            # el informe tal como llega; el mismo informe en un renglón (para el télex) no se repite
            cuerpo = [x for x in hielos[1:] if not resumen_hielos.match(x)]
            out += [f"<h3>{_esc(hielos[0])}</h3>", "<pre>" + "\n".join(_esc(x) for x in cuerpo) + "</pre>"]
        elif hielos:
            out += [f"<h3>{_esc(titulo_hielos)}</h3>", "<p>" + "<br>\n".join(_esc(x) for x in hielos) + "</p>"]
        out.append("</section>")

    if "p3" in secciones:
        t, *resto = secciones["p3"]
        out += ["<section>", f"<h2>{_esc(t)}</h2>"]
        abierta = False
        for r in resto:
            if r in (e["costas"], e["oceanicas"]):
                out += (["</dl>"] if abierta else []) + [f"<h3>{_esc(r.rstrip(':'))}</h3>", "<dl>"]
                abierta = True
                continue
            if not abierta:
                out.append("<dl>")
                abierta = True
            out.append(renglon_dl(r))
        out += (["</dl>"] if abierta else []) + ["</section>"]

    out += ["</body>", "</html>"]
    return "\n".join(out) + "\n"


def html_anterior(cat, texto: str, lang: str) -> str:
    """Formato HTML del sistema anterior: un <p> por renglón (modelos navega*_021200.htm)."""
    hc = cat["html"][lang]
    sep = cat["encabezado"]["pie"][0]
    limpio = re.sub(r"[\x00-\x08\x0b-\x1f]", "", texto.replace("\r\n", "\n"))  # sin SOH/ETX
    renglones = [r.rstrip() for r in limpio.split("\n")]
    while renglones and not renglones[-1]:
        renglones.pop()
    items = []
    for r in renglones:
        if items and items[-1] is not None and any(r.startswith(j) for j in hc["juntar"]):
            items[-1] += "\n" + r
            continue
        if r == sep:
            while items and items[-1] == "":
                items.pop()
            items.append(None)  # renglón vacío + separador, escrito a la manera de cada idioma
            continue
        items.append(r)
    cuerpo = "".join(f"{hc['antes_separador']}{sep}" if x is None else f"<p>{x}" for x in items)
    return f"{hc['prefijo']}{cuerpo}{hc['sufijo']}"
