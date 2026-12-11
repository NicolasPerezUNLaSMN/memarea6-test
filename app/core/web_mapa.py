"""Páginas web del mapa: el pronóstico de cada zona como texto sobre el mapa.

- pronostico_navegante_mapa.html (anterior): como lo armaba el sistema viejo. Una imagen fija del
  servidor web (`pronos/imagenes/sectorizado.jpg`) con un «image map»: un círculo por zona (o par de
  zonas) cuyo `title` lleva el pronóstico en castellano y en inglés, y aparece al pasar el mouse.
- pronostico_navegante_mapa_nuevo.html (nuevo): la misma idea sobre el mapa de avisos de la app
  (zonas, avisos, sinopsis, hielos). Cada zona del mapa muestra su texto al pasar el mouse o al
  tocarla, y debajo va el pronóstico de todas las zonas.

Se arman desde los datos del boletín (como el mapa .svg); los renglones son los mismos de WWST01/02.
Los textos fijos de las páginas están en `catalogo.yaml` → `web_mapa`.
"""
import html
import json

from . import mapa, render
from .catalogo import todas_las_zonas


def _esc(t: str) -> str:
    """Texto para HTML, solo ASCII (tildes, Ñ y º como referencias): no depende de la codificación."""
    return html.escape(t, quote=True).encode("ascii", "xmlcharrefreplace").decode("ascii")


def renglones_zonas(cat: dict, b: dict) -> dict:
    """{id de zona: {"es": [renglones], "en": [renglones]}} de las zonas incluidas.

    Una zona dividida da un renglón por parte, con el nombre de la zona delante de cada una
    («AREA NORTE (35S- 40S Y 20W- 55W) E DE 25W: …»), como en el mapa del sistema viejo.
    """
    out = {}
    for z in todas_las_zonas(cat):
        zd = b["zonas"].get(z["id"])
        if not zd or not zd.get("incluir"):
            continue
        dividida = len(zd["subzonas"]) > 1
        out[z["id"]] = {lang: [render.linea_subzona(cat, b, z, sz, dividida, lang) for sz in zd["subzonas"]]
                        for lang in ("es", "en")}
    return out


def _texto(renglones: dict, zonas: list[str]) -> str:
    """Texto de un círculo: renglones en castellano, después « » y los de inglés (formato del sistema viejo)."""
    es = [r for z in zonas for r in renglones.get(z, {}).get("es", [])]
    en = [r for z in zonas for r in renglones.get(z, {}).get("en", [])]
    return "\n".join(es) + "\n " + "\n".join(en) + "\n" if es else ""


def anterior(cat: dict, b: dict) -> str:
    """pronostico_navegante_mapa.html con la estructura del sistema viejo."""
    wc = cat["web_mapa"]["anterior"]
    renglones = renglones_zonas(cat, b)
    areas = []
    for a in wc["areas"]:
        texto = _texto(renglones, a["zonas"])
        if texto:
            areas.append(f'<area shape="circle" coords="{a["coords"]}" href="#" title="{_esc(texto)}">')
    enlaces = "\n".join(f'<p><img src="{wc["icono"]}" width="12" height="16" border="0">\n'
                        f'<a href="{_esc(e["url"])}" style="text-decoration:none">{_esc(e["texto"])}</a></p>'
                        for e in wc["enlaces"])
    return f"""<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN">
<html>
<head>
<style type="text/css">
 a:link {{
         color: #666699;
         text-decoration: none;
 }}
 a:visited {{
         text-decoration: none;
         color: #006699;
 }}
 a:hover {{
         text-decoration: underline;
         color: #666666;
 }}
 a:active {{
         text-decoration: none;
         color: #666699;
 }}
 </style>
<title>{_esc(wc["titulo_pagina"])}</title>
<meta http-equiv="Content-Type" content="text/html; charset=iso-8859-1">
</head>

<body leftmargin="5" topmargin="0" marginwidth="0" marginheight="0">
<table width="100%">
 <tr>
  <td class="tdtitulo">{_esc(wc["titulo"])}</td></tr>
</table>
<table width="600" border="0" cellpadding="0" cellspacing="0">
  <tr>
    <td colspan="2">&nbsp;</td>
  </tr>
  <tr>
    <td><h2 align="center" style="text-transform:uppercase">{_esc(wc["subtitulo"])}
</h2>     <div align="center"><img src="{wc["imagen"]}" border="0" usemap="#Map">
 <map name="Map">
{chr(10).join(areas)}
</map>
    </div>
  </tr>
<TR><TD colspan="2">
<CENTER>
{enlaces}
</CENTER>
</TD></TR>
</table>
</body>
</html>
"""


_ESTILO = """body{max-width:820px;margin:1em auto;padding:0 1em;font-family:Georgia,'Times New Roman',serif;line-height:1.4}
svg{display:block;max-width:100%;height:auto;max-height:85vh;margin:0 auto}
h1{font-size:1.3em;margin:0}.validez{font-weight:bold;margin:.2em 0 .8em}.ayuda{font-style:italic;margin:.4em 0}
.zona{cursor:pointer;outline:none}.zona:hover>*,.zona:focus>*,.zona.elegida>*{fill-opacity:.12;stroke:#14232B;stroke-width:2}
#texto{min-height:4.5em;border:1px solid #888;padding:.5em .8em;margin:.6em 0;white-space:pre-line}
#texto .en{font-style:italic;margin-top:.5em}dt{font-weight:bold;margin-top:.6em}dd{margin:0 0 0 2em}
details{margin:1em 0}summary{cursor:pointer;font-weight:bold}"""

_SCRIPT = """(function(){
var t=JSON.parse(document.getElementById('textos').textContent),c=document.getElementById('texto');
function ver(g){document.querySelectorAll('.zona.elegida').forEach(function(x){x.classList.remove('elegida')});
g.classList.add('elegida');var z=t[g.getAttribute('data-zona')];
c.innerHTML='';var p=document.createElement('div');p.textContent=z.es.join('\\n');c.appendChild(p);
var q=document.createElement('div');q.className='en';q.textContent=z.en.join('\\n');c.appendChild(q);}
document.querySelectorAll('.zona').forEach(function(g){
g.addEventListener('click',function(){ver(g)});g.addEventListener('mouseenter',function(){ver(g)});
g.addEventListener('focus',function(){ver(g)});});
})();"""


def nuevo(cat: dict, b: dict, tipo: str | None = None) -> str:
    """pronostico_navegante_mapa_nuevo.html: el mapa de avisos de la app con el texto de cada zona."""
    wc = cat["web_mapa"]["nuevo"]
    renglones = renglones_zonas(cat, b)
    textos = {z: "\n".join(r["es"]) + "\n\n" + "\n".join(r["en"]) for z, r in renglones.items()}
    dibujo = mapa.svg(cat, b, sinopsis=True, tipo=tipo, textos=textos)
    t = render.tiempos(b)
    e = cat["encabezado"]["es"]
    validez = e["parte3"].format(ini=t["ini"], fin=t["fin_hora"], fecha_fin=render.fecha_txt(e["fecha_fin"], t["fin"]))
    validez = validez.split(" ", 2)[2] if validez[:1].isdigit() else validez      # sin «3 PARTE»
    emision = render.fecha_txt(e["linea_fecha"], t["emision"], f"{t['emision']:%H:%M}")
    lista = []
    for z in todas_las_zonas(cat):
        if z["id"] in renglones:
            lista.append(f"<dt>{_esc(z['es'])}</dt>")
            # sin el nombre de la zona: «texto» o, en una zona dividida, «E DE 25W: texto»
            lista += [f"<dd>{_esc(x[len(z['es']):].lstrip(' :'))}</dd>" for x in renglones[z["id"]]["es"]]
    datos = json.dumps(renglones, ensure_ascii=True).replace("</", "<\\/")
    # La página va en un iframe del sitio: los enlaces abren en otra pestaña, no adentro del recuadro.
    enlaces = " &middot; ".join(f'<a href="{_esc(x["url"])}" target="_blank" rel="noopener">{_esc(x["texto"])}</a>'
                                for x in wc["enlaces"])
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(wc["titulo"])}</title>
<style>{_ESTILO}</style>
</head>
<body>
<h1>{_esc(wc["titulo"])}</h1>
<p class="validez">{_esc(emision)} {_esc(validez)}</p>
<p class="ayuda">{_esc(wc["ayuda"])}</p>
{dibujo.encode("ascii", "xmlcharrefreplace").decode("ascii")}
<div id="texto" aria-live="polite"></div>
<details><summary>{_esc(wc["todas"])}</summary>
<dl>
{chr(10).join(lista)}
</dl>
</details>
<p>{enlaces}</p>
<script type="application/json" id="textos">{datos}</script>
<script>{_SCRIPT}</script>
</body>
</html>
"""
