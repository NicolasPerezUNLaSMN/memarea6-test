"""Graba el video tutorial de meMareaVI recorriendo la app de verdad, con subtítulos.

Levanta una copia de la app en otro puerto con una carpeta de datos temporal (no toca
./data), la maneja con Playwright como lo haría un pronosticador y graba la pantalla.
Los subtítulos van dentro del video. El resultado queda en
app/static/tutorial/tutorial_memareavi.mp4, que la app muestra en la pestaña «Tutorial».

Requisitos (solo para grabar; la app no los necesita):
    pip install playwright imageio-ffmpeg
    python -m playwright install ffmpeg      # usa el Edge (o Chrome) instalado en la máquina

Playwright graba en .webm (unos 40 MB); se pasa a .mp4 (H.264, unos 4 MB) con el ffmpeg de
imageio-ffmpeg, que es el formato que mejor reproducen todos los navegadores.

Uso:
    python scripts/grabar_tutorial.py                 # graba con Edge
    python scripts/grabar_tutorial.py --navegador chrome --ver   # con Chrome y la ventana visible

El borrador de ejemplo (scripts/tutorial_borrador.txt) es inventado: no lleva nombres reales.
Si cambia la app (textos de botones, pestañas), puede hacer falta ajustar los pasos de abajo.
"""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
BORRADOR = (Path(__file__).resolve().parent / "tutorial_borrador.txt").read_text(encoding="utf-8")
SALIDA = RAIZ / "app" / "static" / "tutorial" / "tutorial_memareavi.mp4"
ANCHO, ALTO = 1280, 800

# La corrección que se hace en el video: el aviso 502 no decía qué zona afecta
SIN_AREA = "provoca temporal del SW con rafagas a partir"
CON_AREA = "provoca temporal del SW con rafagas en costa fin del mundo a partir"

# Subtítulos, cursor y marco de resaltado: se dibujan dentro de la página para que queden grabados
AYUDAS_JS = """
() => {
  if (document.getElementById('tut-sub')) return;
  const st = document.createElement('style');
  st.textContent = `
    #tut-sub {position:fixed; left:50%; bottom:26px; transform:translateX(-50%); max-width:86%;
      background:rgba(10,20,28,.86); color:#fff; font:500 21px/1.35 system-ui,'Segoe UI',sans-serif;
      padding:12px 22px; border-radius:10px; z-index:2147483647; text-align:center;
      box-shadow:0 4px 18px rgba(0,0,0,.35); transition:opacity .25s; opacity:0; pointer-events:none}
    #tut-cur {position:fixed; left:640px; top:400px; width:22px; height:22px; margin:-11px 0 0 -11px;
      border:3px solid #E0563A; border-radius:50%; background:rgba(224,86,58,.18); z-index:2147483646;
      transition:left .7s ease, top .7s ease, transform .15s; pointer-events:none}
    #tut-cur.clic {transform:scale(.6)}
    #tut-marco {position:fixed; border:3px solid #FFB300; border-radius:8px; z-index:2147483645;
      box-shadow:0 0 0 9999px rgba(0,0,0,.18), 0 0 14px rgba(255,179,0,.9); transition:all .4s;
      pointer-events:none; opacity:0}
    #tut-titulo {position:fixed; top:10px; right:14px; z-index:2147483647; background:#0E5A7A; color:#fff;
      font:600 13px system-ui,sans-serif; padding:5px 11px; border-radius:6px; pointer-events:none}`;
  document.head.appendChild(st);
  for (const id of ['tut-sub', 'tut-cur', 'tut-marco', 'tut-titulo']) {
    const d = document.createElement('div'); d.id = id; document.body.appendChild(d);
  }
  document.getElementById('tut-titulo').textContent = 'Tutorial meMareaVI';
}
"""


class Tutorial:
    def __init__(self, page: Page):
        self.p = page

    def ayudas(self):
        self.p.evaluate(AYUDAS_JS)

    def decir(self, texto: str, segundos: float | None = None):
        """Muestra el subtítulo y espera lo que lleva leerlo."""
        self.ayudas()
        self.p.evaluate(
            "t => {const s = document.getElementById('tut-sub'); s.textContent = t; s.style.opacity = t ? 1 : 0}", texto
        )
        time.sleep(segundos if segundos is not None else max(3.2, len(texto) / 14))

    def marcar(self, loc, margen: int = 6):
        """Resalta un elemento (lo trae a la vista)."""
        self.ayudas()
        loc.scroll_into_view_if_needed()
        time.sleep(0.3)
        caja = loc.bounding_box()
        if not caja:
            return
        self.p.evaluate(
            "([x, y, w, h]) => {const m = document.getElementById('tut-marco'); "
            "Object.assign(m.style, {left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px', "
            "opacity: 1})}",
            [caja["x"] - margen, caja["y"] - margen, caja["width"] + 2 * margen, caja["height"] + 2 * margen],
        )
        self.mover(caja["x"] + caja["width"] / 2, caja["y"] + caja["height"] / 2)

    def desmarcar(self):
        self.p.evaluate("() => {const m = document.getElementById('tut-marco'); if (m) m.style.opacity = 0}")

    def mover(self, x, y):
        self.p.evaluate(
            "([x, y]) => {const c = document.getElementById('tut-cur'); "
            "c.style.left = x + 'px'; c.style.top = y + 'px'}",
            [x, y],
        )
        self.p.mouse.move(x, y)
        time.sleep(0.75)

    def clic(self, loc):
        self.ayudas()
        loc.scroll_into_view_if_needed()
        caja = loc.bounding_box()
        if caja:
            self.mover(caja["x"] + caja["width"] / 2, caja["y"] + caja["height"] / 2)
            self.p.evaluate(
                "() => {const c = document.getElementById('tut-cur'); c.classList.add('clic'); "
                "setTimeout(() => c.classList.remove('clic'), 180)}"
            )
        loc.click()

    def esperar_app(self):
        """Espera a que Streamlit termine de correr."""
        time.sleep(0.6)
        self.p.wait_for_function("() => !document.querySelector('[data-testid=stStatusWidget]')", timeout=60000)
        time.sleep(0.8)

    def escribir_borrador(self, texto: str):
        caja = self.p.get_by_label("Texto claro")
        self.clic(caja)
        caja.press("Control+a")
        caja.press("Delete")
        primero, resto = texto.split("\n", 1)
        caja.press_sequentially(primero[:70], delay=28)  # se ve tipear el comienzo…
        caja.fill(texto)  # …y se pega el resto
        caja.press("Control+Enter")
        self.esperar_app()

    def pestania(self, nombre: str):
        log(f"pestaña {nombre}")
        tab = self.p.get_by_role("tab", name=nombre, exact=True)
        self.clic(tab)
        self.esperar_app()
        return tab


def guion(t: Tutorial):
    p = t.p
    t.ayudas()
    t.decir(
        "meMareaVI arma el Boletín Meteorológico para Navegantes del METAREA VI: "
        "WWST01 en castellano, WWST02 en inglés y WWST03 para NAVTEX.",
        6,
    )
    t.decir("Parte del borrador en texto claro que escribe el pronosticador, como siempre.", 4)

    # --- barra lateral
    lateral = p.locator("[data-testid=stSidebar]")
    t.marcar(lateral.locator("[data-testid=stDateInput]").first)
    t.decir(
        "A la izquierda se elige la fecha y la corrida (00 o 12 UTC). "
        "Debajo se ve el encabezado y hasta cuándo vale el boletín.",
        5.5,
    )
    numeracion = lateral.get_by_text("Numeración de avisos", exact=True)
    t.clic(numeracion)
    t.esperar_app()
    t.marcar(lateral.locator("[data-testid=stExpander]").filter(has_text="Numeración de avisos"))
    t.decir(
        "«Numeración de avisos» se completa una sola vez: el último número usado. "
        "Después, cada aviso nuevo sin número toma el siguiente.",
        6,
    )
    ult = lateral.get_by_label("Último de temporal")
    ult.fill("500")
    ult.press("Enter")
    t.esperar_app()
    t.clic(lateral.get_by_role("button", name="Guardar punto de partida"))
    t.esperar_app()
    t.decir("Por ejemplo: el último aviso de temporal fue el 500.", 3.5)
    t.clic(numeracion)
    t.esperar_app()
    t.desmarcar()

    # --- borrador
    t.marcar(p.get_by_role("button", name="Template en Word"))
    t.decir(
        "El borrador se puede escribir en el template de Word (resaltando en Word lo que va al NAVTEX), "
        "subir como Word, PDF o .txt, o escribir directamente acá.",
        6.5,
    )
    t.marcar(p.locator("[data-testid=stFileUploader]").first)
    t.decir("Para subir un archivo, se arrastra a este recuadro.", 3.5)
    t.desmarcar()
    t.decir("Escribimos un borrador de ejemplo (inventado): dos avisos, la situación y el pronóstico por zona.", 4.5)
    t.escribir_borrador(BORRADOR)
    t.marcar(p.get_by_label("Texto claro"))
    t.decir(
        "Se escribe con las palabras de siempre: «moderados del SE», «prob de lluvias», «vis buena». "
        "NAVTEX al final del renglón marca lo que va al NAVTEX.",
        6.5,
    )
    t.marcar(p.get_by_text("Información de hielos", exact=True))
    t.decir("Si hay, abajo se adjuntan el informe de hielos y el archivo de olas del SHN.", 4)
    t.desmarcar()

    # --- interpretar
    boton = p.get_by_role("button", name="Interpretar y generar")
    t.marcar(boton)
    t.decir("Con «Interpretar y generar» la app lee el borrador y arma los boletines.", 3.5)
    t.clic(boton)
    t.esperar_app()
    t.desmarcar()
    alertas = p.locator("[data-testid=stAlert]")
    amarillo = alertas.filter(has_text="Revisá estas interpretaciones")
    t.marcar(amarillo)
    t.decir(
        "AMARILLO: dudas. La app interpretó algo con dudas u omitió una palabra que no conoce. "
        "No bloquea, pero hay que revisarlo.",
        6.5,
    )
    t.decir("Acá, «sueltas» no es una palabra habilitada: se omitió. Si estaba bien omitirla, se sigue.", 5.5)
    rojo = alertas.filter(has_text="Falta o está mal")
    t.marcar(rojo)
    t.decir("ROJO: errores. Falta algo o está mal, y mientras haya rojo NO se puede descargar.", 5.5)
    t.decir("Acá, el aviso 502 no dice qué zonas afecta.", 3.5)
    t.marcar(p.get_by_role("button", name="Castellano").first)
    t.decir("Por eso las descargas están bloqueadas.", 3.5)

    # --- corregir y regenerar
    t.desmarcar()
    t.decir("Se corrige en el texto (o en «Ajuste fino») y se vuelve a interpretar.", 4)
    t.escribir_borrador(BORRADOR.replace(SIN_AREA, CON_AREA))
    t.marcar(p.get_by_label("Texto claro"))
    t.decir("Le agregamos al aviso 502: «en costa fin del mundo».", 3.5)
    t.clic(p.get_by_role("button", name="Interpretar y generar"))
    t.esperar_app()
    t.desmarcar()
    t.marcar(p.get_by_role("button", name="Castellano").first)
    t.decir("Ya no hay rojo: se habilitan las descargas.", 3.5)
    otras = p.locator("[data-testid=stExpander]").filter(has_text="Otras advertencias")
    if otras.count():
        t.marcar(otras.first)
        t.decir(
            "«Otras advertencias» son controles de coherencia (por ejemplo, una zona con fuerza 8 sin aviso). "
            "Conviene leerlas; no bloquean.",
            6,
        )
    navtex = alertas.filter(has_text="Van al NAVTEX")
    if navtex.count():
        t.marcar(navtex.first)
        t.decir("En celeste, qué va al NAVTEX: lo marcado en el borrador. Se cambia en la pestaña WWST03.", 5)
    t.desmarcar()

    # --- resultados
    t.marcar(p.get_by_role("tab", name="WWST01 · castellano"))
    t.decir(
        "WWST01: el boletín en castellano, con el formato exacto que se transmite. "
        "Se puede retocar antes de descargar.",
        5.5,
    )
    t.pestania("WWST02 · inglés")
    t.decir("WWST02: el mismo boletín en inglés, armado con las traducciones fijas del catálogo.", 4.5)
    t.pestania("WWST03 · NAVTEX")
    t.decir("WWST03: el NAVTEX, con los avisos y sistemas marcados y el pronóstico de las estaciones.", 4.5)
    t.pestania("Mapa")
    mapa = p.locator("svg[aria-label^='Mapa']").first
    t.marcar(mapa, margen=2)
    t.decir(
        "El mapa: zonas en aviso, situación sinóptica con sus frentes, referencias del mapa del SMN "
        "y la fuente de olas y hielos (SHN). Se descarga en .svg.",
        7,
    )
    t.desmarcar()
    p.mouse.wheel(0, 700)
    time.sleep(1.5)

    # --- descargar
    t.pestania("WWST01 · castellano")
    ambos = p.get_by_role("button", name="Ambos").first
    t.marcar(ambos)
    t.decir(
        "Al descargar, el boletín final queda guardado en «Archivo» y se numeran los avisos. El borrador no se guarda.",
        5.5,
    )
    with p.expect_download():
        t.clic(ambos)
    t.esperar_app()
    t.desmarcar()

    # --- ajuste fino
    t.pestania("Ajuste fino")
    t.decir(
        "AJUSTE FINO: los mismos datos, ya interpretados, campo por campo. "
        "Sirve para corregir sin reescribir el texto.",
        5.5,
    )
    t.marcar(p.locator("[data-testid=stMain]").get_by_text("Detalle de la causa").first, margen=40)
    t.decir("Por ejemplo, el aviso 501: número, estado, causa, fuerza, dirección, zonas y horario.", 5)
    t.desmarcar()
    t.pestania("Sinopsis")
    t.decir("En «Sinopsis», los sistemas con su posición y movimiento.", 3.5)
    t.pestania("Zonas")
    t.decir("En «Zonas», el viento, los fenómenos y la visibilidad de cada zona, y sus subdivisiones.", 4.5)
    t.desmarcar()
    regen = p.get_by_role("button", name="Regenerar con estos datos")
    t.marcar(regen)
    t.decir("Si se cambia algo acá, se toca «Regenerar con estos datos» y el resultado se actualiza.", 5)
    t.desmarcar()

    # --- palabras habilitadas
    t.pestania("Palabras habilitadas")
    t.decir("PALABRAS HABILITADAS: todas las formas de escribir que la app entiende.", 4)
    buscar = p.get_by_label("Buscar", exact=True)
    t.clic(buscar)
    buscar.press_sequentially("rafagas", delay=90)
    buscar.press("Enter")
    t.esperar_app()
    t.decir(
        "Se busca una palabra y se ve cómo escribirla y qué pone en el boletín. "
        "Si algo sale en amarillo como duda, conviene buscarlo acá.",
        6.5,
    )
    t.decir("Las formas nuevas las agrega el equipo de desarrollo, con su prueba.", 4)

    # --- archivo y estadísticas
    t.pestania("Archivo")
    t.decir("ARCHIVO: los boletines emitidos, para consultarlos, descargarlos o abrirlos de nuevo.", 4.5)
    t.pestania("Estadísticas")
    t.decir("ESTADÍSTICAS: avisos, fuerzas y fenómenos entre fechas, y los datos en CSV.", 4.5)
    t.pestania("Boletín")
    t.decir("En resumen: borrador → Interpretar y generar → revisar amarillos y corregir rojos → descargar.", 6)
    t.decir("Este tutorial está siempre en la pestaña «Tutorial».", 4)
    t.decir("", 0.8)


def a_mp4(origen: Path, destino: Path):
    """webm de Playwright → mp4 H.264 liviano (pantallas: casi todo quieto, se comprime mucho)."""
    import imageio_ffmpeg

    destino.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-v",
            "error",
            "-y",
            "-i",
            str(origen),
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "30",
            "-tune",
            "stillimage",
            "-r",
            "15",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-an",
            str(destino),
        ],
        check=True,
    )


def log(texto: str):
    print(f"{time.strftime('%H:%M:%S')} {texto}", flush=True)


def puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--navegador", default="msedge", help="msedge (por defecto) o chrome")
    ap.add_argument("--ver", action="store_true", help="mostrar la ventana mientras graba")
    args = ap.parse_args()

    datos = Path(tempfile.mkdtemp(prefix="memareavi_tutorial_"))
    videos = Path(tempfile.mkdtemp(prefix="memareavi_video_"))
    puerto = puerto_libre()
    env = {**os.environ, "DATA_DIR": str(datos), "INTERPRETE": "reglas"}
    app = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            "app/app.py",
            "--server.headless=true",
            f"--server.port={puerto}",
            "--browser.gatherUsageStats=false",
        ],
        cwd=RAIZ,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        url = f"http://localhost:{puerto}"
        for _ in range(60):
            try:
                urllib.request.urlopen(url + "/_stcore/health", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel=args.navegador, headless=not args.ver, downloads_path=str(videos))
            ctx = nav.new_context(
                viewport={"width": ANCHO, "height": ALTO},
                accept_downloads=True,
                record_video_dir=str(videos),
                record_video_size={"width": ANCHO, "height": ALTO},
                locale="es-AR",
            )
            page = ctx.new_page()
            # Ventanas que abre el navegador solo (la burbuja de descargas de Edge): se cierran
            ctx.on("page", lambda otra: otra.close())
            page.goto(url)
            page.get_by_role("button", name="Interpretar y generar").wait_for(timeout=60000)
            t = Tutorial(page)
            t.esperar_app()
            guion(t)
            crudo = videos / "tutorial.webm"
            page.close()
            page.video.save_as(crudo)
            # Sin ctx.close(): con Edge queda esperando el video de la burbuja de descargas
            nav.close()
        a_mp4(crudo, SALIDA)
        print(f"Video: {SALIDA} ({SALIDA.stat().st_size / 1e6:.1f} MB)")
    finally:
        # streamlit corre en otro proceso (en Windows el python del venv lanza otro): se corta el árbol
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(app.pid)], capture_output=True)
        else:
            app.terminate()
        shutil.rmtree(datos, ignore_errors=True)
        shutil.rmtree(videos, ignore_errors=True)


if __name__ == "__main__":
    main()
