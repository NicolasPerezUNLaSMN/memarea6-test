"""meMareaVI — Boletín meteorológico para navegantes METAREA VI.

Flujo principal: el pronosticador escribe (o arrastra) su borrador en texto
claro, se interpreta a datos estructurados (por reglas, o con IA si se configura)
y el código arma los dos
.txt (WWST01 castellano, WWST02 inglés) con reglas fijas del catálogo.
La pestaña «Ajuste fino» permite corregir los datos interpretados a mano.
"""

import copy
import datetime as dt
import json
import re
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import entorno  # noqa: E402

entorno.cargar_env()  # el .env del repositorio, también con «streamlit run» (no pisa lo ya definido)
from core import (  # noqa: E402
    acceso,
    almacen,
    catalogo,
    envio,
    estadisticas,
    ia,
    interpretar,
    logs,
    modelo,
    palabras,
    plantilla,
    registro,
    render,
    tablero,
    validar,
)
from version import __version__  # noqa: E402

ESTATICO = Path(__file__).resolve().parent / "static"
st.set_page_config(page_title="meMareaVI", page_icon=str(ESTATICO / "favicon.png"), layout="wide")

# Logs a la salida estándar (UTC) y control de la configuración al arrancar (guía del SMN, 6.6 y 8.8)
log = logs.logger("app")
if logs.configurar():
    log.info(
        "meMareaVI %s arranca: ambiente %s, intérprete %s, datos en %s, envío %s",
        __version__,
        entorno.ambiente() or "sin definir",
        interpretar.motor(),
        almacen.carpeta().parent.resolve(),
        "habilitado" if entorno.envio_habilitado() else "deshabilitado",
    )
ERRORES_CONFIG = entorno.validar()
if ERRORES_CONFIG:
    for e in ERRORES_CONFIG:
        log.error("Configuración inválida: %s", e)
    st.error("**La configuración (.env o variables de entorno) tiene errores.** Corregila y reiniciá la app:")
    st.markdown("\n".join(f"- `{e}`" for e in ERRORES_CONFIG))
    st.stop()
if entorno.ambiente() in ("desarrollo", "testing"):  # nunca emitir un boletín real desde el ambiente equivocado
    st.warning(f"**AMBIENTE DE {entorno.ambiente().upper()}**: no usar para emitir boletines reales.", icon="🧪")


@st.cache_resource(ttl=600)
def _actualizacion():
    import version

    return version.actualizacion(), version.cambios_recientes()


ACTUALIZACION, CAMBIOS = _actualizacion()

# ======================================================================
# Ingreso (solo si hay proveedores en .streamlit/secrets.toml; si no, nombre a mano)
# ======================================================================
PROVEEDORES = acceso.proveedores()
if PROVEEDORES:
    if not st.user.is_logged_in:
        _, centro, _ = st.columns([1, 1.2, 1])
        with centro:
            st.markdown("## meMareaVI")
            st.caption("Boletín meteorológico para navegantes · METAREA VI")
            st.write("Ingresá con tu cuenta institucional.")
            for p in PROVEEDORES:
                st.button(
                    f"Ingresar con {acceso.NOMBRES.get(p, p.title())}",
                    on_click=st.login,
                    args=(p,),
                    type="primary" if p == PROVEEDORES[0] else "secondary",
                    width="stretch",
                )
        st.stop()
    USUARIO, CORREO = acceso.identidad(st.user.to_dict())
    if not acceso.permitido(CORREO, acceso.reglas()):
        st.error(
            f"La cuenta {CORREO or '(sin correo)'} no tiene acceso a meMareaVI. "
            "Pedí que la habiliten o ingresá con otra cuenta."
        )
        st.button("Salir", on_click=st.logout)
        st.stop()
    st.session_state.autor = USUARIO

CAT = catalogo.cargar()
ZONAS = {z["id"]: z for z in catalogo.todas_las_zonas(CAT)}
DIRS = CAT["viento"]["direcciones"]
FEN = CAT["fenomenos"]
VIS = CAT["visibilidad"]["valores"]

# ======================================================================
# Estado
# ======================================================================
ss = st.session_state
if "b" not in ss:
    ss.b = modelo.nuevo_boletin(CAT)
    ss.ver = 0  # al cambiar, los widgets de datos se recargan desde ss.b
    ss.tver = 0  # ídem para el cuadro de texto claro
    ss.texto = interpretar.PLANTILLA
    ss.salida = None
    ss.foto = None  # datos con los que se generó la salida
    ss.dudas = []
    ss.gen = 0
    ss.archivo_id = None
    ss.json_importado = None
B = ss.b


def K(*partes) -> str:
    return f"v{ss.ver}:" + ":".join(map(str, partes))


def foto(b) -> str:
    return json.dumps(b, sort_keys=True, ensure_ascii=False)


def generar_salida():
    registro.numerar(CAT, ss.b)  # números nuevos, olas y ceses sugeridos
    ss.salida = render.generar_todo(CAT, ss.b)
    ss.foto = foto(ss.b)
    if not validar.validar(CAT, ss.b)[0]:  # archivo, registro y estadísticas: solo boletines sin errores
        ss.guardado = almacen.guardar(ss.b, ss.salida, ss.get("autor", ""))
        registro.registrar(CAT, ss.b, autor=ss.get("autor", ""))
        estadisticas.exportar(CAT, ss.b, autor=ss.get("autor", ""))
    ss.gen += 1


def recargar(nuevo: dict | None = None):
    if nuevo is not None:
        ss.b = modelo.completar(nuevo, CAT)
        ss.texto = ss.b.get("texto_claro") or interpretar.PLANTILLA
        ss.tver += 1
        ss.dudas = []
    ss.ver += 1
    ss.salida = None
    st.rerun()


# ---------------------------------------------------------------- widgets
def t_in(label, obj, campo, key, **kw):
    obj[campo] = st.text_input(label, value=obj.get(campo, ""), key=key, **kw)


def sel(label, opciones, obj, campo, key, fmt=None, **kw):
    actual = obj.get(campo, opciones[0])
    idx = opciones.index(actual) if actual in opciones else 0
    obj[campo] = st.selectbox(label, opciones, index=idx, key=key, format_func=fmt or (lambda x: x if x else "—"), **kw)


def chk(label, obj, campo, key, **kw):
    obj[campo] = st.checkbox(label, value=bool(obj.get(campo)), key=key, **kw)


def multi(label, opciones, obj, campo, key, fmt=None, **kw):
    kw.setdefault("placeholder", "Elegí…")
    obj[campo] = st.multiselect(
        label, opciones, default=[x for x in obj.get(campo, []) if x in opciones], key=key, format_func=fmt or str, **kw
    )


def fmt_dic(dic, vacio="—"):
    return lambda k: dic[k]["es"].replace("{f}", "…").strip(" ,") if k and dic[k]["es"] else vacio


def vista_previa(fn):
    try:
        es, en = fn("es"), fn("en")
    except Exception:  # datos incompletos: no mostrar nada
        return
    st.code(f"{es}\n{en}", language=None, wrap_lines=True)


# ======================================================================
# Barra lateral
# ======================================================================
with st.sidebar:
    st.header("Boletín")
    fecha = st.date_input(
        "Fecha de inicio del pronóstico", value=dt.date.fromisoformat(B["fecha"]), key=K("fecha"), format="DD/MM/YYYY"
    )
    B["fecha"] = fecha.isoformat()
    sel("Corrida", ["00", "12"], B, "corrida", K("corrida"), fmt=lambda x: f"{x} UTC")
    t = render.tiempos(B)
    st.caption(
        f"Encabezado **WWST01 SABM {t['id']}** · válido hasta "
        f"{t['fin']:%d/%m} {t['fin_hora']} UTC · sinopsis de las {t['sinop']} UTC"
    )
    # Quién generó: solo la cuenta del ingreso (trazabilidad). Sin ingreso no se registra ningún nombre:
    # se sacó el campo manual (pedido del 02/12/2026; el nombre no hace falta y es un dato personal).
    if PROVEEDORES:
        c_u, c_s = st.columns([3, 1], vertical_alignment="center")
        c_u.caption(f"Ingresaste como **{ss.autor}**")
        c_s.button("Salir", on_click=st.logout, key="salir")

    st.divider()
    st.subheader("Historial")
    guardados = almacen.listar()
    if guardados:
        if st.button(
            "Partir del último boletín",
            width="stretch",
            help=f"Trae los datos de {guardados[0]} (se ven en «Ajuste fino») y avanza a la corrida "
            "siguiente. El borrador no se guarda: el texto claro arranca en blanco.",
        ):
            recargar(modelo.siguiente_desde(almacen.cargar(guardados[0])))
        st.caption("Los boletines emitidos se consultan en la pestaña «Archivo».")
    else:
        st.caption("Todavía no hay boletines guardados.")
    if st.button("Empezar en blanco", width="stretch"):
        recargar(modelo.nuevo_boletin(CAT))

    try:
        registro.cargar()
    except registro.RegistroIlegible as e:  # no se sigue: arrancar de cero repetiría números de aviso
        st.error(f"**El registro de avisos está dañado.** {e}")
        st.stop()
    with st.expander("Numeración de avisos"):
        res = registro.resumen()
        st.caption(
            f"Último aviso de temporal: **{res['ultimo_viento']}** · último de olas: **{res['ultimo_olas']}**  \n"
            f"Vigentes de temporal: {', '.join(map(str, res['vigentes_viento'])) or 'ninguno'}  \n"
            f"Vigentes de olas: {', '.join(f'{n} ({a})' for n, a in res['vigentes_olas'].items()) or 'ninguno'}"
        )
        st.caption("Para empezar (una sola vez): el último número usado en el sistema anterior y los avisos vigentes.")
        reg_actual = registro.cargar()
        arr = reg_actual["arranque"]
        c1, c2 = st.columns(2)
        anio = c1.number_input(
            "Año", value=int(arr.get("anio") or dt.datetime.now(dt.UTC).year), step=1, key="arr_anio"
        )
        ult_v = c2.number_input(
            "Último de temporal", value=int(arr.get("viento") or 0), step=1, min_value=0, key="arr_v"
        )
        ult_o = c1.number_input("Último de olas", value=int(arr.get("olas") or 0), step=1, min_value=0, key="arr_o")
        vig_txt = c2.text_input(
            "Vigentes de temporal",
            value=", ".join(map(str, arr.get("vigentes_viento", []))),
            key="arr_vig",
            placeholder="483, 484",
        )
        if st.button("Guardar punto de partida", width="stretch"):
            reg_actual["arranque"] = {
                "anio": int(anio),
                "viento": int(ult_v),
                "olas": int(ult_o),
                "vigentes_viento": [int(x) for x in re.findall(r"\d+", vig_txt)],
            }
            registro.guardar(reg_actual)
            st.success("Guardado.")

    with st.expander("Importar / exportar datos"):
        st.download_button(
            "Descargar datos (.json)",
            json.dumps(B, ensure_ascii=False, indent=1),
            file_name=f"boletin_{B['fecha']}_{B['corrida']}Z.json",
            width="stretch",
        )
        subido = st.file_uploader("Abrir datos .json", type="json")
        if subido is not None and ss.json_importado != subido.file_id:
            ss.json_importado = subido.file_id
            recargar(json.load(subido))

    st.caption(
        f"meMareaVI {__version__}"
        + (" · en prueba" if __version__.startswith("0.") else "")
        + (f"  \nÚltima actualización: {ACTUALIZACION}" if ACTUALIZACION else "")
    )
    if CAMBIOS:
        with st.expander("Últimos cambios"):
            st.markdown(
                re.sub(r"^## \[?(.*?)\]?\s*$", r"**\1**", CAMBIOS, count=1, flags=re.M).replace("### ", "##### ")
            )

LOGO = re.sub(r"<!--.*?-->|\s*\n\s*", "", (ESTATICO / "logo.svg").read_text(encoding="utf-8"))
LOGO = LOGO.replace("<svg ", '<svg width="58" height="58" ', 1)
st.markdown(
    '<div style="display:flex;align-items:center;gap:14px;margin:-1.2rem 0 .6rem">' + LOGO + "<div>"
    '<div style="font-size:2.2rem;font-weight:800;line-height:1.05;letter-spacing:-.01em">'
    '<span style="font-weight:400">me</span>Marea<span style="color:#E0563A">VI</span></div>'
    '<div style="font-size:.95rem;opacity:.72">Boletín meteorológico para navegantes · METAREA VI</div>'
    "</div></div>",
    unsafe_allow_html=True,
)
tab_bol, tab_fino, tab_arch, tab_est, tab_pal, tab_tut = st.tabs(
    ["Boletín", "Ajuste fino", "Archivo", "Estadísticas", "Palabras habilitadas", "Tutorial"]
)

# ======================================================================
# BOLETÍN: texto claro → resultado
# ======================================================================
with tab_bol:
    izq, der = st.columns([1, 1.15], gap="large")

    with izq:
        c_tit, c_tpl = st.columns([3, 2], vertical_alignment="bottom")
        c_tit.subheader("Texto del pronóstico")
        c_tpl.download_button(
            "⬇ Template en Word",
            plantilla.generar(CAT),
            file_name="borrador_navegantes_METAREA6.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            width="stretch",
            help="Borrador con las secciones y las zonas ya escritas, en el orden "
            "que mejor entiende la app. Se completa a la derecha de cada zona y se arrastra acá.",
        )
        archivo = st.file_uploader(
            "Arrastrá el Word, PDF o .txt, o escribí directamente abajo",
            type=["docx", "doc", "pdf", "txt"],
            key="archivo",
        )
        if archivo is not None and archivo.file_id != ss.archivo_id:
            try:
                texto_archivo = interpretar.leer_archivo(archivo.getvalue(), archivo.name)
            except interpretar.ArchivoIlegible as e:
                st.error(f"{archivo.name}: {e}")
            else:
                ss.archivo_id = archivo.file_id
                ss.texto = texto_archivo
                ss.tver += 1
                st.rerun()
        ss.texto = st.text_area(
            "Texto claro", value=ss.texto, height=560, key=f"texto_{ss.tver}", label_visibility="collapsed"
        )
        st.markdown("**Información de hielos**")
        arch_h = st.file_uploader(
            "Adjuntá el archivo de hielos (NAVAREA) o pegá el texto abajo", type=["txt"], key="archivo_hielos"
        )
        if arch_h is not None and arch_h.file_id != ss.get("hielos_id"):
            ss.hielos_id = arch_h.file_id
            B["hielos"] = interpretar.leer_archivo(arch_h.getvalue(), arch_h.name)
            ss.ver += 1
            st.rerun()
        B["hielos"] = st.text_area(
            "Hielos",
            value=B.get("hielos", ""),
            key=K("hielos"),
            height=110,
            label_visibility="collapsed",
            placeholder="SEA ICE AND ICEBERGS REPORT 221400 UTC … / INFORME DE HIELOS MARINOS …",
        )
        if B["hielos"].strip():
            with st.expander("Cómo queda en el boletín"):
                st.code(
                    f"{render.hielos(CAT, B['hielos'], 'es')}\n\n{render.hielos(CAT, B['hielos'], 'en')}",
                    language=None,
                    wrap_lines=True,
                )
        st.markdown("**Avisos de olas**")
        arch_o = st.file_uploader(
            "Adjuntá el archivo de olas (BOL_METAREA_VI_ING) o pegá el texto abajo", type=["txt"], key="archivo_olas"
        )
        if arch_o is not None and arch_o.file_id != ss.get("olas_id"):
            ss.olas_id = arch_o.file_id
            B["olas"] = interpretar.leer_archivo(arch_o.getvalue(), arch_o.name)
            B["olas_excluir"], B["olas_incluir"] = [], []
            ss.ver += 1
            st.rerun()
        B["olas"] = st.text_area(
            "Olas",
            value=B.get("olas", ""),
            key=K("olas"),
            height=90,
            label_visibility="collapsed",
            placeholder="PRONOSTICO VALIDO DESDE … / AREA DRAKE / 150900 - 152100 UTC / WARNING: …",
        )
        if B["olas"].strip():
            from core import olas as olas_mod

            datos_olas = olas_mod.leer(B["olas"])
            if not datos_olas["avisos"]:
                st.caption("El archivo no trae avisos de olas (líneas «WARNING»).")
            else:
                with st.expander(
                    f"Avisos de olas encontrados ({len(datos_olas['avisos'])}) — destildá los que no van", expanded=True
                ):
                    excluir, incluir = set(B.get("olas_excluir", [])), set(B.get("olas_incluir", []))
                    for a in datos_olas["avisos"]:
                        txt = olas_mod.linea(CAT, ZONAS, a, "es") or a["original"]
                        fuera = olas_mod.fuera_del_boletin(CAT, a["area"])
                        if fuera:
                            txt += "  (subárea antártica, fuera del boletín)"
                        marcado = st.checkbox(txt, value=olas_mod.incluido(CAT, B, a), key=K("ola", a["clave"]))
                        excluir.discard(a["clave"])
                        incluir.discard(a["clave"])
                        if fuera and marcado:
                            incluir.add(a["clave"])
                        elif not fuera and not marcado:
                            excluir.add(a["clave"])
                    B["olas_excluir"], B["olas_incluir"] = sorted(excluir), sorted(incluir)

        if st.button("Interpretar y generar", type="primary", width="stretch", disabled=not ss.texto.strip()):
            with st.spinner("Leyendo el pronóstico…"):
                try:
                    datos = interpretar.interpretar_texto(CAT, ss.texto)
                except Exception as e:  # noqa: BLE001
                    log.exception("No se pudo interpretar el borrador")
                    st.error(f"No se pudo interpretar el texto: {e}")
                    st.stop()
            base = {
                "fecha": B["fecha"],
                "corrida": B["corrida"],
                "hielos": B["hielos"],
                "olas": B.get("olas", ""),
                "olas_excluir": B.get("olas_excluir", []),
                "olas_incluir": B.get("olas_incluir", []),
                "texto_claro": ss.texto,
            }
            ss.b, ss.dudas = interpretar.a_boletin(CAT, datos, base)
            ss.ver += 1
            generar_salida()
            st.rerun()

    with der:
        st.subheader("Resultado")
        if ss.salida is None:
            st.info("Cuando toques «Interpretar y generar», acá aparecen los dos textos y lo que haya que revisar.")
        else:
            errores, advertencias = validar.validar(CAT, B)
            if foto(B) != ss.foto:
                st.warning("Cambiaste datos en «Ajuste fino» después de generar. Tocá «Regenerar» allí.")
            sin_mencionar = (B.get("registro_info") or {}).get("vigentes_sin_mencionar", [])
            if sin_mencionar:
                lista = ", ".join(map(str, sin_mencionar))
                st.warning(f"**Avisos vigentes que no aparecen en el borrador:** {lista}. ¿Cesaron?")
                if st.button(f"Agregar el cese de {lista} y regenerar"):
                    for n in sin_mencionar:
                        nuevo = modelo.nuevo_aviso()
                        nuevo.update(numero=str(n), estado="cese", navtex=True)
                        B["avisos"].append(nuevo)
                    ss.ver += 1
                    generar_salida()
                    st.rerun()
            if ss.dudas:
                st.warning(
                    "**Revisá estas interpretaciones:**\n\n"
                    + "\n".join(f"- **{d.get('donde', '')}**: {d.get('motivo', '')}" for d in ss.dudas)
                )
            if errores:
                st.error(
                    "**Falta o está mal (corregilo en el texto y volvé a interpretar, o en «Ajuste fino»):**\n\n"
                    + "\n".join(f"- {e}" for e in errores)
                )
            if advertencias:
                with st.expander(f"Otras advertencias ({len(advertencias)})", expanded=not errores):
                    st.markdown("\n".join(f"- {a}" for a in advertencias))

            al_navtex = render.que_va_al_navtex(CAT, B)
            ayuda_navtex = (
                "Se marca en el borrador resaltando el renglón con el marcador de Word o escribiendo "
                "NAVTEX en el renglón (el color de letra no alcanza). Se cambia en la pestaña «WWST03 · NAVTEX»."
            )
            if al_navtex:
                st.info("📡 **Van al NAVTEX:** " + " · ".join(al_navtex), icon=None)
            else:
                st.warning(
                    "📡 **Nada marcado para el NAVTEX.** Va solo el pronóstico de las estaciones. " + ayuda_navtex
                )

            nombres = render.nombre_archivos(B)
            t_es, t_en, t_nav, t_mapa = st.tabs(["WWST01 · castellano", "WWST02 · inglés", "WWST03 · NAVTEX", "Mapa"])
            es = t_es.text_area(
                "castellano", ss.salida["es"], height=520, key=f"out_es_{ss.gen}", label_visibility="collapsed"
            )
            en = t_en.text_area(
                "inglés", ss.salida["en"], height=520, key=f"out_en_{ss.gen}", label_visibility="collapsed"
            )
            with t_nav:
                with st.expander(
                    "Qué va al NAVTEX",
                    expanded=not any(a.get("navtex") for a in B["avisos"])
                    and not any(x.get("navtex") for x in B["sinopsis"]),
                ):
                    if not B["avisos"] and not B["sinopsis"]:
                        st.caption("No hay avisos ni sistemas en este boletín.")
                    for a in B["avisos"]:
                        a["navtex"] = st.checkbox(
                            f"Aviso {a['numero'] or '(sin número)'}: " + render.linea_aviso(CAT, B, a, "es")[:110],
                            value=bool(a.get("navtex")),
                            key=K("nav", a["id"]),
                        )
                    for x in B["sinopsis"]:
                        x["navtex"] = st.checkbox(
                            render.linea_sistema(CAT, x, "es")[:120], value=bool(x.get("navtex")), key=K("nav", x["id"])
                        )
                texto_nav = render.generar_navtex(CAT, B)
                nav = st.text_area(
                    "NAVTEX", texto_nav, height=430, key=f"out_nav_{hash(texto_nav)}", label_visibility="collapsed"
                )
            with t_mapa:
                from core import mapa

                con_sinopsis = st.checkbox(
                    "Mostrar la situación sinóptica (centros, frentes y movimiento)", value=True, key="mapa_sinopsis"
                )
                vista = st.radio(
                    "Vista",
                    ["Rectangular", "Sector polar"],
                    horizontal=True,
                    key="mapa_vista",
                    help="Las dos vistas se pueden descargar; el sector polar suma la Antártida.",
                )
                dibujos = {t: mapa.svg(CAT, B, sinopsis=con_sinopsis, tipo=t) for t in ("rectangular", "polar")}
                dibujo = dibujos["polar" if vista == "Sector polar" else "rectangular"]
                if B.get("hielos", "").strip() and not mapa.hay_hielos(mapa.hielos_geo(CAT, B["hielos"])):
                    st.warning(
                        "Hay información de hielos, pero no se encontraron posiciones para dibujarla "
                        "(límite «1.», témpanos «2.» y «3.», áreas «4.»). Revisá el texto de hielos."
                    )
                st.markdown(dibujo, unsafe_allow_html=True)
                cm = st.columns(2)
                for col_m, (t, rotulo, sufijo) in zip(
                    cm,
                    (
                        ("rectangular", "⬇ Mapa rectangular (.svg)", ""),
                        ("polar", "⬇ Mapa sector polar (.svg)", "_polar"),
                    ),
                    strict=False,
                ):
                    col_m.download_button(
                        rotulo,
                        dibujos[t].encode("utf-8"),
                        width="stretch",
                        key=f"bajar_mapa_{t}",
                        file_name=f"mapa_avisos{sufijo}_{nombres['es'][13:19]}.svg",
                        mime="image/svg+xml",
                    )
                from core import web_mapa

                cw = st.columns(2)
                cw[0].download_button(
                    "⬇ Mapa web, como el anterior (.html)",
                    web_mapa.anterior(CAT, B).encode("ascii"),
                    file_name="pronostico_navegante_mapa.html",
                    mime="text/html",
                    width="stretch",
                    key="bajar_web_mapa",
                    help="Necesita la imagen sectorizado.jpg del servidor web.",
                )
                cw[1].download_button(
                    "⬇ Mapa web nuevo (.html)",
                    web_mapa.nuevo(CAT, B).encode("ascii"),
                    file_name="pronostico_navegante_mapa_nuevo.html",
                    mime="text/html",
                    width="stretch",
                    key="bajar_web_mapa_nuevo",
                    help="El mapa de avisos con el pronóstico de cada zona al pasar el mouse.",
                )
            st.caption(
                "Se puede retocar el texto antes de descargar; un cambio en un idioma no pasa al otro. "
                "Al descargar, el archivo guarda la versión retocada."
            )
            sep = CAT["encabezado"]["separador_combinado"]
            finales = {"es": es, "en": en, "comb": f"{es}{sep}\n\n{en}", "navtex": nav}
            guardar_final = {"on_click": almacen.guardar_textos, "args": (copy.deepcopy(B), finales)}
            c = st.columns(4)
            c[0].download_button(
                "⬇ Castellano",
                almacen.a_bytes(es),
                file_name=nombres["es"],
                mime="text/plain",
                width="stretch",
                disabled=bool(errores),
                **guardar_final,
            )
            c[1].download_button(
                "⬇ Inglés",
                almacen.a_bytes(en),
                file_name=nombres["en"],
                mime="text/plain",
                width="stretch",
                disabled=bool(errores),
                **guardar_final,
            )
            c[2].download_button(
                "⬇ Ambos",
                almacen.a_bytes(finales["comb"]),
                file_name=nombres["comb"],
                mime="text/plain",
                width="stretch",
                disabled=bool(errores),
                **guardar_final,
            )
            c[3].download_button(
                "⬇ NAVTEX",
                almacen.a_bytes(nav),
                file_name=nombres["navtex"],
                mime="text/plain",
                width="stretch",
                disabled=bool(errores),
                **guardar_final,
            )
            # Páginas web (como el sistema anterior): el texto final, también el retocado, en HTML
            w = st.columns(4)
            w[0].download_button(
                "⬇ Web castellano",
                almacen.a_bytes(render.html(CAT, es, "es")),
                file_name="navegae.htm",
                mime="text/html",
                width="stretch",
                disabled=bool(errores),
                help="navegae.htm: el WWST01 en HTML para la página web",
            )
            w[1].download_button(
                "⬇ Web inglés",
                almacen.a_bytes(render.html(CAT, en, "en")),
                file_name="navegai.htm",
                mime="text/html",
                width="stretch",
                disabled=bool(errores),
                help="navegai.htm: el WWST02 en HTML para la página web",
            )
            # Accesos a las plataformas por las que se transmite a mano (config/envio.yaml → plataformas)
            plataformas = envio.cargar().get("plataformas") or []
            if plataformas:
                st.caption("Transmitir por otros canales:")
                for col, pl in zip(st.columns(2), plataformas, strict=False):
                    col.link_button(f"↗ {pl['nombre']}", pl["url"], help=pl.get("ayuda"), width="stretch")


# ======================================================================
# AJUSTE FINO: datos estructurados
# ======================================================================
def ui_avisos():
    ac = CAT["avisos"]
    if not B["avisos"]:
        st.info("Sin avisos: el boletín dirá «NO HAY AVISOS».")
    for i, a in enumerate(B["avisos"]):
        aid = a["id"]
        with st.container(border=True):
            c = st.columns([0.8, 1.3, 2, 2.6, 1.2, 0.4])
            with c[0]:
                t_in("N.º", a, "numero", K(aid, "n"), help="Se asigna solo si es nuevo y queda vacío")
                if a.get("numero_auto"):
                    st.caption("asignado")
            with c[1]:
                sel("Estado", list(ac["estados"]), a, "estado", K(aid, "estado"), fmt=lambda k: ac["estados"][k]["ui"])
            if a.get("estado") in ("cese", "fuera_area"):
                with c[5]:
                    st.write("")
                    if st.button("🗑", key=K(aid, "del"), help="Eliminar aviso"):
                        B["avisos"].pop(i)
                        st.rerun()
                vista_previa(lambda lang, a=a: render.linea_aviso(CAT, B, a, lang))
                continue
            with c[2]:
                sel("Causa", list(ac["causas"]), a, "causa", K(aid, "causa"), fmt=lambda k: ac["causas"][k]["ui"])
            with c[3]:
                ayuda = {
                    "GRADIENTE": "Opcional, ej. MOV E",
                    "DEPRESION": "Presión y posición, ej. 990HPA 45S 60W",
                    "OTRA": "Texto libre en castellano",
                }.get(a["causa"], "Posición, ej. 49S 66W 43S 65W")
                t_in("Detalle de la causa", a, "detalle", K(aid, "det"), placeholder=ayuda)
            with c[4]:
                sel("Verbo", list(ac["verbo"]), a, "verbo", K(aid, "verbo"), fmt=lambda k: ac["verbo"][k]["ui"])
            with c[5]:
                st.write("")
                if st.button("🗑", key=K(aid, "del"), help="Eliminar aviso"):
                    B["avisos"].pop(i)
                    st.rerun()
            c = st.columns([1, 1.5, 1, 1.2, 1.2])
            with c[0]:
                sel("Fuerza", ["8", "9", "10", "11", "12"], a, "fuerza", K(aid, "f"))
            with c[1]:
                sel(
                    "Dirección",
                    ["", "ALREDEDOR"] + DIRS,
                    a,
                    "dir",
                    K(aid, "dir"),
                    fmt=lambda x: {"": "— (sin dirección)", "ALREDEDOR": ac["viento_alrededor"]["ui"]}.get(x, x),
                )
            with c[2]:
                st.write("")
                chk("Con ráfagas", a, "rafagas", K(aid, "raf"))
            with c[3]:
                t_in("A partir del (DD/HHMM)", a, "desde", K(aid, "desde"), placeholder="24/1800")
            with c[4]:
                t_in("Hasta el (DD/HHMM)", a, "hasta", K(aid, "hasta"), placeholder="25/0900")
            c = st.columns([3, 2])
            with c[0]:
                multi(
                    "Zonas afectadas",
                    list(ZONAS),
                    a,
                    "zonas",
                    K(aid, "zonas"),
                    fmt=lambda k: ZONAS[k].get("aviso_es", ZONAS[k]["es"]),
                )
            with c[1]:
                t_in("…y/o entre coordenadas", a, "coords", K(aid, "coords"), placeholder="40S-50S 50W-60W")
            vista_previa(lambda lang, a=a: render.linea_aviso(CAT, B, a, lang))
    if st.button("➕ Agregar aviso"):
        nuevo = modelo.nuevo_aviso()
        nums = [int(x["numero"]) for x in B["avisos"] if x["numero"].strip().isdigit()]
        nuevo["numero"] = str(max(nums) + 1) if nums else ""
        B["avisos"].insert(0, nuevo)
        st.rerun()


def ui_sinopsis():
    sc = CAT["sinopsis"]
    for i, s in enumerate(B["sinopsis"]):
        sid = s["id"]
        tipo = sc["tipos"][s["tipo"]]
        with st.container(border=True):
            c = st.columns([1.6, 1, 2.6, 1.2, 2, 0.4, 0.4])
            with c[0]:
                sel("Tipo", list(sc["tipos"]), s, "tipo", K(sid, "tipo"), fmt=lambda k: sc["tipos"][k]["ui"])
            with c[1]:
                t_in("Presión (hPa)", s, "presion", K(sid, "p"), disabled=not tipo.get("presion"), placeholder="993")
            with c[2]:
                t_in("Posición (opcional)", s, "pos", K(sid, "pos"), placeholder="47S 55W  (o línea: 51S 53W 39S 62W)")
            with c[3]:
                sel("Movimiento", sc["movimientos"], s, "mov", K(sid, "mov"))
            with c[4]:
                multi("Evolución", sc["evoluciones"], s, "evol", K(sid, "evol"))
            with c[5]:
                st.write("")
                if i > 0 and st.button("↑", key=K(sid, "up"), help="Subir"):
                    B["sinopsis"][i - 1], B["sinopsis"][i] = B["sinopsis"][i], B["sinopsis"][i - 1]
                    st.rerun()
            with c[6]:
                st.write("")
                if st.button("🗑", key=K(sid, "del"), help="Eliminar"):
                    B["sinopsis"].pop(i)
                    st.rerun()
            with st.expander("Posición final y frente asociado", expanded=bool(s["exp_pos"] or s["ext_tipo"])):
                c = st.columns([2, 1, 1, 2.4, 1])
                with c[0]:
                    t_in("Posición final (EXP)", s, "exp_pos", K(sid, "ep"), placeholder="56S 27W")
                with c[1]:
                    t_in("El (DD/HHMM)", s, "exp_hora", K(sid, "eh"), placeholder="24/1200")
                with c[2]:
                    sel(
                        "Extiende",
                        [""] + list(sc["frentes_extiende"]),
                        s,
                        "ext_tipo",
                        K(sid, "et"),
                        fmt=lambda k: sc["frentes_extiende"][k]["es"] if k else "—",
                    )
                with c[3]:
                    t_in(
                        "Posición del frente",
                        s,
                        "ext_pos",
                        K(sid, "epos"),
                        disabled=not s["ext_tipo"],
                        placeholder="46S 25W 47S 35W",
                    )
                with c[4]:
                    sel("Mov. del frente", sc["movimientos"], s, "ext_mov", K(sid, "emov"), disabled=not s["ext_tipo"])
                if s["ext_tipo"]:
                    c = st.columns([2.4, 1, 4])
                    with c[0]:
                        t_in(
                            "Posición final del frente", s, "ext_exp_pos", K(sid, "eep"), placeholder="38S 44W 48S 24W"
                        )
                    with c[1]:
                        t_in("El (DD/HHMM) ", s, "ext_exp_hora", K(sid, "eeh"), placeholder="02/1200")
                    c = st.columns([1, 2.4, 3.6])  # «… ASOCIADO CON OFNT LINEA 57S 43W 60S 50W»
                    with c[0]:
                        sel(
                            "Asociado con",
                            [""] + list(sc["frentes_extiende"]),
                            s,
                            "asoc_tipo",
                            K(sid, "at"),
                            fmt=lambda k: sc["frentes_extiende"][k]["es"] if k else "—",
                        )
                    with c[1]:
                        t_in(
                            "Posición del 2.º frente",
                            s,
                            "asoc_pos",
                            K(sid, "apos"),
                            disabled=not s.get("asoc_tipo"),
                            placeholder="57S 43W 60S 50W",
                        )
            if not s.get("pos", "").strip():
                multi(
                    "Zonas (si no hay posición)",
                    list(ZONAS),
                    s,
                    "zonas",
                    K(sid, "zonas"),
                    fmt=lambda z: ZONAS[z]["es"],
                    help="«FRENTE FRIO EN AREA PASAJE DE DRAKE»: el sistema se ubica "
                    "en zonas del METAREA en vez de coordenadas.",
                )
            vista_previa(lambda lang, s=s: render.linea_sistema(CAT, s, lang))
    if st.button("➕ Agregar sistema"):
        B["sinopsis"].append(modelo.nuevo_sistema())
        st.rerun()


def estado_zona(zid, errores):
    zd = B["zonas"][zid]
    if not zd["incluir"]:
        return "⏸️"
    nombre = ZONAS[zid]["es"]
    return "⚠️" if any(e.startswith(nombre) for e in errores) else "✅"


def ui_division(sz, pref):
    d = sz["division"]
    opciones = {
        "condiciones": "Al N / S / E / W de…",
        "coordenadas": "Por coordenadas",
        "cuadrante": "NE / NW / SE / SW del área",
        "resto": "Resto del área",
    }
    if d["tipo"] not in opciones:
        d["tipo"] = "condiciones"
    d["tipo"] = st.radio(
        "Parte de la zona",
        list(opciones),
        index=list(opciones).index(d["tipo"]),
        format_func=opciones.get,
        horizontal=True,
        key=K(pref, "dtipo"),
    )
    rel = CAT["subdivision"]["relaciones"]
    if d["tipo"] == "condiciones":
        for j, cnd in enumerate(d["conds"]):
            c = st.columns([1.2, 1, 0.4, 3])
            with c[0]:
                sel(
                    "Condición",
                    list(rel),
                    cnd,
                    "rel",
                    K(pref, cnd["id"], "rel"),
                    fmt=lambda k: rel[k]["ui"],
                    label_visibility="collapsed",
                )
            with c[1]:
                t_in(
                    "Valor",
                    cnd,
                    "valor",
                    K(pref, cnd["id"], "val"),
                    placeholder="45S / 40W",
                    label_visibility="collapsed",
                )
            with c[2]:
                if len(d["conds"]) > 1 and st.button("✕", key=K(pref, cnd["id"], "del")):
                    d["conds"].pop(j)
                    st.rerun()
        if len(d["conds"]) < 3 and st.button("y además…", key=K(pref, "addc")):
            d["conds"].append({"id": modelo.nid(), "rel": "S", "valor": ""})
            st.rerun()
    elif d["tipo"] == "cuadrante":
        c = st.columns([1.2, 4])
        with c[0]:
            sel(
                "Cuadrante",
                CAT["subdivision"]["cuadrantes"],
                d,
                "cuadrante",
                K(pref, "cuad"),
                label_visibility="collapsed",
            )
    elif d["tipo"] == "coordenadas":
        c = st.columns(4)
        for col, (k, ph) in zip(
            c,
            [
                ("lat1", "Lat. desde (40S)"),
                ("lat2", "Lat. hasta (45S)"),
                ("lon1", "Lon. desde (30W)"),
                ("lon2", "Lon. hasta (40W)"),
            ],
            strict=False,
        ):
            with col:
                t_in(ph, d, k, K(pref, k))


def ui_viento(v, pref):
    raf = {"": "Sin ráfagas", "CON": "Con ráfagas", "INT": "Ráfagas con intensidad"}
    st.markdown("**Viento**")
    c = st.columns([1.5, 1, 1.6, 1])
    with c[0]:
        sel("Dirección", [""] + DIRS, v, "dir", K(pref, "dir"))
    with c[1]:
        t_in("Fuerza", v, "fuerza", K(pref, "f"), placeholder="5 o 5/6")
    with c[2]:
        sel("Ráfagas", list(raf), v, "rafagas", K(pref, "raf"), fmt=raf.get)
    with c[3]:
        t_in("Intensidad", v, "raf_int", K(pref, "ri"), disabled=v["rafagas"] != "INT", placeholder="8")
    for j, cb in enumerate(v["cambios"]):
        cid = cb["id"]
        c = st.columns([1, 1.2, 1.4, 0.8, 1.5, 0.6, 1.1, 0.4])
        with c[0]:
            st.write("")
            chk("TEMPO", cb, "tempo", K(pref, cid, "tempo"))
        with c[1]:
            sel("Cambio", CAT["viento"]["cambios"], cb, "tipo", K(pref, cid, "tipo"))
        with c[2]:
            sel("A dirección", [""] + DIRS, cb, "dir", K(pref, cid, "dir"))
        with c[3]:
            t_in("Fuerza", cb, "fuerza", K(pref, cid, "f"))
        with c[4]:
            sel("Ráfagas", list(raf), cb, "rafagas", K(pref, cid, "raf"), fmt=raf.get)
        with c[5]:
            t_in("Int.", cb, "raf_int", K(pref, cid, "ri"), disabled=cb["rafagas"] != "INT")
        with c[6]:
            t_in("El (DD/HHMM)", cb, "hora", K(pref, cid, "h"), placeholder="24/0600")
        with c[7]:
            st.write("")
            if st.button("✕", key=K(pref, cid, "del")):
                v["cambios"].pop(j)
                st.rerun()
    if st.button("➕ cambio de viento", key=K(pref, "addcb")):
        v["cambios"].append(modelo.nuevo_cambio())
        st.rerun()


def ui_fenomenos(f, pref):
    st.markdown("**Fenómenos**")
    chk("Sin fenómenos significativos", f, "sin_fenomenos", K(pref, "sinf"))
    if f["sin_fenomenos"]:
        return
    for j, it in enumerate(f["items"]):
        iid = it["id"]
        if j == 0:
            c = [None] + st.columns([1.4, 2.2, 1.1, 1.6, 1.4, 1.5, 1.0, 0.4])
        else:
            c = st.columns([0.9, 1.1, 2.0, 1.0, 1.5, 1.3, 1.4, 1.0, 0.4])
            with c[0]:
                sel(
                    "Conector",
                    list(FEN["conector"]),
                    it,
                    "conector",
                    K(pref, iid, "con"),
                    fmt=fmt_dic(FEN["conector"], "(nada)"),
                )
        with c[1]:
            sel(
                "Probabilidad",
                list(FEN["probabilidad"]),
                it,
                "prob",
                K(pref, iid, "prob"),
                fmt=fmt_dic(FEN["probabilidad"], "(sin prob.)"),
            )
        with c[2]:
            multi("Fenómeno/s", list(FEN["lista"]), it, "fen", K(pref, iid, "fen"), fmt=lambda k: FEN["lista"][k]["es"])
        with c[3]:
            sel(
                "Calificativo",
                list(FEN["calificativo"]),
                it,
                "cal",
                K(pref, iid, "cal"),
                fmt=fmt_dic(FEN["calificativo"]),
            )
        with c[4]:
            sel("Momento", list(FEN["momento"]), it, "momento", K(pref, iid, "mom"), fmt=fmt_dic(FEN["momento"]))
        with c[5]:
            sel("Evolución", list(FEN["evolucion"]), it, "evol", K(pref, iid, "evo"), fmt=fmt_dic(FEN["evolucion"]))
        with c[6]:
            sel(
                "…cuándo",
                list(FEN["momento"]),
                it,
                "momento_evol",
                K(pref, iid, "mevo"),
                fmt=fmt_dic(FEN["momento"]),
                disabled=not it.get("evol"),
            )
        with c[7]:
            t_in("…hora", it, "hora_evol", K(pref, iid, "hevo"), disabled=not it.get("evol"), placeholder="24/1800")
        with c[8]:
            st.write("")
            if len(f["items"]) > 1 and st.button("✕", key=K(pref, iid, "del")):
                f["items"].pop(j)
                st.rerun()
    if st.button("➕ fenómeno", key=K(pref, "addf")):
        nuevo = modelo.nuevo_item_fenomeno()
        nuevo["conector"] = "LUEGO"
        f["items"].append(nuevo)
        st.rerun()


def ui_vis(v, pref):
    st.markdown("**Visibilidad**")
    nombres = lambda k: VIS[k]["es"] if k else "—"
    c = st.columns(3)
    with c[0]:
        sel("Visibilidad", [""] + list(VIS), v, "v1", K(pref, "v1"), fmt=nombres)
    with c[1]:
        sel("…a", [""] + list(VIS), v, "hasta", K(pref, "v2"), fmt=nombres)
    with c[2]:
        sel("…ocasionalmente", [""] + list(VIS), v, "ocnl", K(pref, "v3"), fmt=nombres)
    if v.get("ocnl") and v.get("hasta"):
        chk(
            "Escribir «ocasionalmente» antes del rango (VIS MALA OCNL MUY MALA A REGULAR)",
            v,
            "ocnl_antes",
            K(pref, "oant"),
        )


def ui_zonas(errores):
    col_lista, col_edit = st.columns([1, 3.4])
    ids = list(ZONAS)
    with col_lista:
        zid = st.radio(
            "Zona",
            ids,
            key="zona_sel",
            format_func=lambda k: (
                f"{estado_zona(k, errores)} " + (ZONAS[k].get("aviso_es") or ZONAS[k]["es"].split(" (")[0])
            ),
        )
        st.caption("✅ completa · ⚠️ falta algo · ⏸️ no se incluye")
    with col_edit:
        z, zd = ZONAS[zid], B["zonas"][zid]
        st.subheader(z["es"])
        c = st.columns([2, 2, 1])
        with c[0]:
            chk("Incluir esta zona en el boletín", zd, "incluir", K(zid, "inc"))
        with c[1]:
            origen = st.selectbox(
                "Copiar el pronóstico de…",
                [k for k in ids if k != zid],
                key=K(zid, "copia_de"),
                format_func=lambda k: ZONAS[k]["es"],
            )
        with c[2]:
            st.write("")
            if st.button("Copiar", key=K(zid, "copiar"), help="Reemplaza el pronóstico de esta zona"):
                zd["subzonas"] = modelo.recargar_ids(copy.deepcopy(B["zonas"][origen]["subzonas"]))
                zd["incluir"] = True
                ss.ver += 1
                st.rerun()
        if not zd["incluir"]:
            st.info("Esta zona no va a aparecer en el boletín.")
            return
        subs = zd["subzonas"]
        for i, sz in enumerate(subs):
            pref = f"{zid}:{sz['id']}"
            with st.container(border=True):
                if len(subs) > 1:
                    c = st.columns([6, 1])
                    c[0].markdown(f"#### Subzona {i + 1}")
                    if c[1].button("Quitar subzona", key=K(pref, "del")):
                        subs.pop(i)
                        st.rerun()
                    ui_division(sz, pref)
                ui_viento(sz["viento"], pref)
                ui_fenomenos(sz["fenomenos"], pref)
                ui_vis(sz["vis"], pref)
                t_in("Texto adicional (va al final, antes de la visibilidad)", sz, "obs", K(pref, "obs"))
                vista_previa(lambda lang, z=z, sz=sz: render.linea_subzona(CAT, B, z, sz, len(subs) > 1, lang))
        if st.button("➕ Dividir la zona (agregar subzona)", key=K(zid, "addsub")):
            nueva = modelo.nueva_subzona()
            nueva["division"]["tipo"] = "resto"
            subs.append(nueva)
            st.rerun()


def ui_textos_libres():
    pendientes = render.textos_libres(B)
    if not pendientes:
        st.caption("No hay textos libres en este boletín.")
        return
    st.caption("Traducción al inglés de lo que no entró en los campos estructurados.")
    for p in pendientes:
        c = st.columns(2)
        c[0].text_input("Castellano", value=p, disabled=True, key=K("tl_es", p))
        en = c[1].text_input("Inglés", value=B["traducciones"].get(p, ""), key=K("tl_en", p))
        if en.strip():
            B["traducciones"][p] = render.normalizar(en)
        else:
            B["traducciones"].pop(p, None)
    if ia.disponible() and st.button("🤖 Traducir con IA los que faltan"):
        faltan = [p for p in pendientes if not B["traducciones"].get(p)]
        try:
            B["traducciones"].update(ia.traducir(CAT, faltan))
        except Exception as e:  # noqa: BLE001
            log.exception("No se pudo traducir con IA")
            st.error(f"No se pudo traducir: {e}")
        ss.ver += 1
        st.rerun()


with tab_fino:
    st.caption("Los datos interpretados del texto (o cargados a mano). Si cambiás algo, tocá «Regenerar».")
    if st.button("Regenerar con estos datos", type="primary"):
        generar_salida()
        st.rerun()
    errores_fino, _ = validar.validar(CAT, B)
    s_av, s_sin, s_zon, s_tl = st.tabs(["Avisos", "Sinopsis", "Zonas", "Textos libres"])
    with s_av:
        ui_avisos()
    with s_sin:
        ui_sinopsis()
    with s_zon:
        ui_zonas(errores_fino)
    with s_tl:
        ui_textos_libres()


# ======================================================================
# ARCHIVO: boletines emitidos
# ======================================================================
def rango_fechas(key, dias=30):
    hoy = dt.datetime.now(dt.UTC).date()
    manana = hoy + dt.timedelta(days=1)  # la corrida 00 UTC de mañana ya se emite hoy
    r = st.date_input(
        "Período",
        value=(hoy - dt.timedelta(days=dias), manana),
        format="DD/MM/YYYY",
        key=key,
        help="Fecha de inicio de validez de cada corrida.",
    )
    if isinstance(r, (tuple, list)) and len(r) == 2:
        return r[0], r[1]
    uno = r[0] if isinstance(r, (tuple, list)) and r else (r or hoy)  # mientras se elige la segunda fecha
    return uno, uno


def nombre_corrida(n):
    return f"{almacen.fecha_de(n):%d/%m/%Y} · {n[9:11]} UTC"


with tab_arch:
    st.caption("Boletines emitidos (generados sin errores): castellano, inglés y NAVTEX. Los borradores no se guardan.")
    with st.expander("Copia de seguridad de los datos"):
        st.caption(
            "Todo lo que tiene que durar está en la carpeta de datos (DATA_DIR): este archivo de boletines, "
            "el registro de avisos (numeración y vigentes) y las estadísticas. En Docker es la carpeta "
            "`data/` de la máquina; en Streamlit Cloud se borra en cada reinicio. Para restaurar, se "
            "descomprime en esa carpeta con la app detenida."
        )
        if st.button("Preparar copia (.zip)", key="copia_prep"):
            ss.copia_zip = almacen.copia_de_seguridad()
        if ss.get("copia_zip"):
            st.download_button(
                "⬇ Copia de seguridad (.zip)",
                ss.copia_zip,
                file_name=f"memareavi_datos_{dt.datetime.now(dt.UTC):%Y%m%d_%H%MZ}.zip",
                mime="application/zip",
                key="copia_dl",
            )
    c1, c2 = st.columns([1, 2])
    with c1:
        desde, hasta = rango_fechas("arch_rango")
    buscar_arch = (
        c2.text_input("Buscar en los textos", placeholder="ej.: AVISO 491, DRAKE, TEMPORAL FUERTE…", key="arch_buscar")
        .strip()
        .upper()
    )
    corridas = almacen.listar_entre(desde, hasta)
    if buscar_arch:
        corridas = [n for n in corridas if any(buscar_arch in t.upper() for _, t in almacen.textos(n).values())]
    if not corridas:
        st.info(
            "No hay boletines en ese período." if not buscar_arch else "Ningún boletín del período tiene ese texto."
        )
    else:
        import io
        import zipfile

        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
            for n in corridas:
                for _, (archivo, texto) in almacen.textos(n).items():
                    z.writestr(f"{n}/{archivo}", almacen.a_bytes(texto))
        c_sel, c_zip = st.columns([3, 1], vertical_alignment="bottom")
        elegido = c_sel.selectbox(
            f"Boletín ({len(corridas)} en el período)", corridas, format_func=nombre_corrida, key="arch_sel"
        )
        c_zip.download_button(
            "⬇ Todo el período (.zip)",
            zbuf.getvalue(),
            file_name=f"boletines_{desde:%Y%m%d}_{hasta:%Y%m%d}.zip",
            mime="application/zip",
            width="stretch",
        )
        datos_arch = almacen.cargar(elegido)
        st.caption(
            " · ".join(
                x
                for x in [
                    f"Generado por: **{datos_arch['autor']}**" if datos_arch.get("autor") else "",
                    f"guardado {datos_arch['guardado'][:16].replace('T', ' ')}{' UTC' if '+00:00' in datos_arch['guardado'] else ''}"
                    if datos_arch.get("guardado")
                    else "",
                ]
                if x
            )
        )
        txts = almacen.textos(elegido)
        pes = st.tabs(["WWST01 · castellano", "WWST02 · inglés", "WWST03 · NAVTEX"])
        for pes_i, clave in zip(pes, ("es", "en", "navtex"), strict=False):
            with pes_i:
                if clave not in txts:
                    st.caption("No está guardado.")
                    continue
                archivo, texto = txts[clave]
                st.code(texto, language=None, wrap_lines=True)
                st.download_button(
                    f"⬇ {archivo}",
                    almacen.a_bytes(texto),
                    file_name=archivo,
                    mime="text/plain",
                    key=f"arch_dl_{elegido}_{clave}",
                )
        if st.button(
            "Abrir en el editor",
            help="Carga los datos de este boletín en «Boletín» y «Ajuste fino» "
            "(por ejemplo, para corregirlo y volver a emitirlo).",
        ):
            recargar(almacen.cargar(elegido))

        with st.expander("Envío por FTP (en preparación: todavía no envía)"):
            st.caption(
                "Lo que se mandaría de este boletín a cada destino, con el nombre de archivo que espera "
                "cada servidor (lo leen otros sistemas: no cambiarlo). Destinos en config/envio.yaml. "
                "«Probar conexión» entra al servidor, lista la carpeta y sale: no sube ni borra nada."
            )
            conf_envio = envio.cargar()
            for d in envio.plan(conf_envio, elegido):
                n = len(d["faltan"])
                estado = (
                    "✅ listo para enviar" if d["listo"] else f"⏳ {'falta 1 cosa' if n == 1 else f'faltan {n} cosas'}:"
                )
                st.markdown(
                    f"**{d['nombre']}** · `{d['usuario']}@{d['host']}:{d['puerto']}"
                    f"{d['ruta'] or ' (carpeta sin confirmar)'}`"
                    f"{' · modo pasivo' if d['pasivo'] else ''} · {estado}"
                )
                if d["faltan"]:
                    st.markdown("\n".join(f"- {f}" for f in d["faltan"]))
                st.dataframe(
                    [
                        {
                            "Archivo": a["nombre"],
                            "Sale de": a["origen"],
                            "Tamaño": f"{len(a['datos']) / 1000:.1f} KB" if a["datos"] else "—",
                            "Estado": "listo" if a["datos"] else a["motivo"],
                        }
                        for a in d["archivos"]
                    ],
                    hide_index=True,
                    width="stretch",
                )
                c_clave, c_probar = st.columns([2, 1], vertical_alignment="bottom")
                clave = c_clave.text_input(
                    f"Contraseña de {d['usuario']}",
                    type="password",
                    key=f"envio_clave_{d['id']}",
                    placeholder="Vacío = la de la variable " + conf_envio["destinos"][d["id"]]["clave_env"],
                    help="Solo para esta prueba: no se guarda en ningún lado.",
                )
                if c_probar.button("Probar conexión", key=f"envio_probar_{d['id']}"):
                    with st.spinner(f"Conectando a {d['host']}…"):
                        prueba = envio.probar_conexion(conf_envio, d["id"], clave or None)
                    for p in prueba["pasos"]:
                        st.markdown(
                            f"{'✅' if p['ok'] else '❌'} {p['paso']}"
                            + (f" — `{p['detalle']}`" if p["detalle"] else "")
                        )
                    if prueba["ok"]:
                        st.success(
                            f"Conexión correcta. Carpeta: `{prueba['carpeta']}`. "
                            f"Ya están en el servidor: {', '.join(prueba['presentes']) or 'ninguno'}. "
                            f"No están: {', '.join(prueba['ausentes']) or 'ninguno'}."
                        )
                    else:
                        st.error(
                            "No se pudo completar la prueba. Desde fuera de la red del SMN (o sin VPN) "
                            "los servidores no responden; en Streamlit Cloud no van a andar."
                        )
            st.download_button(
                "⬇ Simulacro (.zip con lo que se subiría a cada destino)",
                envio.simulacro(conf_envio, elegido),
                file_name=f"envio_{elegido}.zip",
                mime="application/zip",
                key=f"envio_zip_{elegido}",
            )
            st.button("Enviar", disabled=True, help="Se habilita cuando se implemente el envío (core/envio.py).")

# ======================================================================
# ESTADÍSTICAS
# ======================================================================
with tab_est:
    c1, _ = st.columns([1, 2])
    with c1:
        e_desde, e_hasta = rango_fechas("est_rango")
    res = tablero.calcular(e_desde, e_hasta)
    if res["vacio"]:
        st.info("No hay boletines emitidos en ese período.")
    else:
        m = st.columns(5)
        m[0].metric("Boletines", res["boletines"], help=f"Emitidos en {res['dias_con_boletin']} días.")
        m[1].metric(
            "Avisos temporal",
            res["avisos_temporal"],
            help="Avisos de temporal: números distintos vigentes en el período.",
        )
        m[2].metric("Avisos olas", res["avisos_olas"], help="Avisos de olas: números distintos vigentes en el período.")
        m[3].metric("Con aviso", res["corridas_con_aviso"], help="Corridas con algún aviso de temporal vigente.")
        m[4].metric(
            "Fuerza máx.",
            res["fuerza_max"] if res["fuerza_max"] is not None else "—",
            help=f"Fuerza máxima pronosticada (Beaufort), en {res['zona_mas_ventosa']}."
            if res["zona_mas_ventosa"]
            else None,
        )

        g1, g2 = st.columns(2)
        dia = res["por_dia"].set_index("fecha")
        with g1:
            st.markdown("**Avisos vigentes por día**")
            st.bar_chart(
                dia[["avisos_temporal", "avisos_olas"]].rename(
                    columns={"avisos_temporal": "Temporal", "avisos_olas": "Olas"}
                ),
                height=260,
            )
        with g2:
            st.markdown("**Fuerza máxima pronosticada por día** (Beaufort, todas las zonas)")
            st.bar_chart(
                dia[["fuerza_max"]].fillna(0).rename(columns={"fuerza_max": "Fuerza máxima"}),
                height=260,
                color="#E0563A",
            )

        st.markdown("**Por zona**")
        st.dataframe(
            res["por_zona"].drop(columns="zona_id"),
            hide_index=True,
            width="stretch",
            column_config={
                "zona": "Zona",
                "corridas": "Corridas",
                "fuerza_max": st.column_config.NumberColumn("Fuerza máx.", format="%d"),
                "fuerza_media": st.column_config.NumberColumn("Fuerza máx. promedio", format="%.1f"),
                "corridas_f8": st.column_config.ProgressColumn(
                    "Con fuerza ≥ 8", format="%d", min_value=0, max_value=int(res["por_zona"]["corridas"].max())
                ),
                "con_aviso": "Con aviso de temporal",
                "con_fenomenos": "Con fenómenos",
                "vis_mala": "Vis. mala o muy mala",
            },
        )

        g3, g4 = st.columns([3, 2])
        with g3:
            st.markdown("**Fenómenos más pronosticados** (zonas × corridas)")
            fen_df = res["fenomenos"].copy()
            fen_df["fenomeno"] = fen_df["fenomeno"].map(lambda k: FEN["lista"].get(k, {}).get("es", k))
            if fen_df.empty:
                st.caption("Sin fenómenos en el período.")
            else:
                st.bar_chart(fen_df.set_index("fenomeno"), horizontal=True, height=max(160, 32 * len(fen_df)))
        with g4:
            st.markdown("**Boletines por cuenta**")
            if (res["por_autor"]["autor"] == "(sin nombre)").all():
                st.caption(
                    "Sin datos: la cuenta de quien genera se registra solo con el ingreso con Microsoft o Google."
                )
            else:
                st.dataframe(
                    res["por_autor"],
                    hide_index=True,
                    width="stretch",
                    column_config={"autor": "Cuenta", "boletines": "Boletines"},
                )

        st.markdown("**Avisos del período**")
        st.dataframe(
            res["avisos"],
            hide_index=True,
            width="stretch",
            column_config={
                "serie": "Serie",
                "numero": "N°",
                "primera": "Primera vez",
                "ultima": "Última vez",
                "corridas": "Corridas",
                "estado_final": "Último estado",
                "fuerza": "Fuerza",
                "zonas": "Zonas",
                "coordenadas": "Coordenadas",
                "texto": st.column_config.TextColumn("Texto (última versión)", width="large"),
            },
        )

    with st.expander("Datos completos (CSV, se abren con Excel)"):
        st.caption("Una fila por aviso y por zona en cada corrida emitida, para análisis y verificación.")
        for ruta in estadisticas.archivos():
            st.download_button(
                f"⬇ {ruta.name}", ruta.read_bytes(), file_name=ruta.name, mime="text/csv", key=f"csv_{ruta.name}"
            )
        if not estadisticas.archivos():
            st.caption("Todavía no hay datos.")

with tab_pal:
    secciones = palabras.cargar()
    st.caption(
        "Formas de escribir el borrador que la app reconoce. Mayúsculas, minúsculas y tildes dan igual. "
        "Lo que no está acá puede no entenderse: la app lo avisa como duda."
    )
    c_bus, c_md, c_csv = st.columns([3, 1, 1], vertical_alignment="bottom")
    buscar = c_bus.text_input("Buscar", placeholder="ej.: temporal, MF, VIS, FF…", key="pal_buscar")
    c_md.download_button(
        "Descargar (.md)", palabras.a_markdown(secciones), "palabras_habilitadas.md", "text/markdown", width="stretch"
    )
    c_csv.download_button(
        "Descargar (.csv)", palabras.a_csv(secciones), "palabras_habilitadas.csv", "text/csv", width="stretch"
    )
    visibles = palabras.filtrar(secciones, buscar)
    if not visibles:
        st.info("No hay ninguna palabra con ese texto.")
    for s in visibles:
        with st.expander(s["titulo"], expanded=bool(buscar.strip())):
            if s.get("nota"):
                st.caption(s["nota"])
            st.dataframe(
                [{"Se puede escribir": f["escribe"], "En el boletín": f["significa"]} for f in s["filas"]],
                hide_index=True,
                width="stretch",
            )

with tab_tut:
    # Video grabado recorriendo la app (scripts/grabar_tutorial.py), con los subtítulos adentro
    VIDEO_TUTORIAL = ESTATICO / "tutorial" / "tutorial_memareavi.mp4"
    st.caption(
        "Recorrido por la app con un borrador inventado: cómo se carga el borrador, qué son los avisos "
        "en amarillo (dudas) y en rojo (errores), los resultados, el mapa, «Ajuste fino» y "
        "«Palabras habilitadas». Tiene subtítulos."
    )
    if VIDEO_TUTORIAL.exists():
        st.video(str(VIDEO_TUTORIAL))
    else:
        st.info("El video todavía no está generado (scripts/grabar_tutorial.py).")
