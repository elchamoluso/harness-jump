"""Las tres versiones de cada documento que lee una persona: el inglés, la base, en «nombre.md»; el español, en
«nombre.es.md»; y el portugués de Portugal, en «nombre.pt-PT.md» (lo mismo con las páginas de docs/*.html). Lo que no
se traduce sale igual en las tres: los títulos por nivel, los bloques de código (menos sus comentarios), el código en
línea y los destinos de los enlaces, que en cada versión van a las páginas de su idioma, y a las imágenes de su idioma
cuando las hay (docs/screenshots/x.es.webp). Ningún enlace va a una ruta del repo que no existe. Lo explica AGENTS.md.

Una familia sola, con lo que le falta: python3 -I tests/test_idiomas.py --familia docs/architecture.md

La web (harness-jump.dev) sigue la misma regla: cada versión enlaza las páginas de su idioma (/, /es/ y /pt/), y los
textos de su portada (site/src/i18n/portada.json) dicen lo mismo en los tres."""

import collections
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import urllib.parse

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDIOMAS = ("en", "es", "pt-PT")
NOMBRES = {"en": "English", "es": "Español", "pt-PT": "Português"}
# Lo que no se traduce: la historia, las instrucciones para agentes, las plantillas, lo de terceros, las pruebas y la
# ficha de la tienda, que lleva sus idiomas dentro.
FUERA = ("third_party/", "templates/", "plantillas/", "tests/", "modules/rutas-jump/tienda/")
FUERA_NOMBRES = {"CHANGELOG.md", "AGENTS.md", "CLAUDE.md", "SKILL.md"}

# Palabras que no son de la versión en que salen (fuera del código, de los enlaces y de las citas «…»).
BRASIL = re.compile(r"\b(?:arquivos?|usuári[oa]s?|telas?|vocês?|baixar|baixe|registrar|registrad[oa]s?|contatos?|"
                    r"gerenci\w+|deletar|salvar|salve|equipes?|aplicativos?|cadastr\w+|planilhas?|celular(?:es)?|"
                    r"mouse)\b", re.I)
GERUNDIO = re.compile(r"\b(?:estou|estás|está|estamos|estão|estava|estavam|estar|esteja)\s+"
                      r"(?!quando\b|segundo\b|mundo\b|fundo\b)\w+[aei]ndo\b", re.I)
PREGUNTA_BR = re.compile(r"^#{1,6}[ \t]+Por que\b", re.M)   # en Portugal, «Porque…?» o «Porquê…?»
AJENAS = {
    "en": re.compile(r"\b(?:los|las|para|una|del|pero|también|não|uma|então|depois|ficheiros?|carpetas?)\b", re.I),
    "es": re.compile(r"\b(?:ficheiros?|também|você|não|são|ecrã|utilizador(?:es)?|então|depois|uma)\b", re.I),
    "pt-PT": re.compile(r"\b(?:archivos?|carpetas?|pantallas?|también|usuarios?|después|aquí|mientras|puedes|tienes|"
                        r"cuando)\b", re.I),
}
INGLES = re.compile(r"\b(?:the|and|with|that|this|from|your|which|when)\b", re.I)
INGLES_MAX = 3

# La web: cada idioma bajo su carpeta, menos lo que solo está en inglés (el explorador del design system, la marca, las
# capturas y lo que es para máquinas).
SITIO = re.compile(r"^https://harness-jump\.dev(?=[/#?]|$)/?")
CARPETA_DEL_IDIOMA = {"en": "", "es": "es", "pt-PT": "pt"}
SOLO_EN_INGLES = ("design-system/", "brand/", "media/", "install.sh", "llms.txt", "sitemap-index.xml", ".well-known/")
PORTADA = os.path.join("site", "src", "i18n", "portada.json")
AVISO = os.path.join("site", "src", "i18n", "aviso.json")   # el aviso de las cookies

VALLA = re.compile(r"^( *)(```+|~~~+)([^\n`]*)\n(.*?)^\1\2[ \t]*$\n?", re.S | re.M)
TITULO = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$", re.M)
EN_LINEA = re.compile(r"(`+)(?!`)((?:(?!\n[ \t]*\n).)+?)(?<!`)\1(?!`)", re.S)
ENLACE = re.compile(r"\]\(\s*<?([^()\s<>]+(?:\([^()\s]*\)[^()\s<>]*)*)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)")
REFERENCIA = re.compile(r"^[ \t]{0,3}\[[^\]]+\]:[ \t]*<?(\S+?)>?(?:[ \t]+.*)?$", re.M)
ATRIBUTO = re.compile(r"\b(?:href|src|srcset)=\"([^\"]+)\"")
ESQUEMA = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)


def archivos():
    """Los archivos del repo, también los nuevos que aún no están en git; None fuera de un clon."""
    try:
        r = subprocess.run(["git", "-C", KIT, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                           capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return sorted({f for f in r.stdout.decode("utf-8").split("\0") if f and os.path.isfile(os.path.join(KIT, f))})


def es_documento(ruta: str) -> bool:
    if ruta.startswith(FUERA) or "/tests/" in ruta or os.path.basename(ruta) in FUERA_NOMBRES:
        return False
    return ruta.endswith(".md") or (ruta.startswith("docs/") and ruta.endswith(".html"))


def idioma_de(ruta: str):
    """(la base, el idioma): docs/x.es.md → (docs/x.md, es)."""
    raiz, ext = os.path.splitext(ruta)
    for idioma in IDIOMAS[1:]:
        if raiz.endswith("." + idioma):
            return raiz[: -len(idioma) - 1] + ext, idioma
    return ruta, "en"


def version(base: str, idioma: str) -> str:
    raiz, ext = os.path.splitext(base)
    return base if idioma == "en" else f"{raiz}.{idioma}{ext}"


def familias(lista):
    fam = collections.defaultdict(dict)
    for ruta in lista:
        if es_documento(ruta):
            base, idioma = idioma_de(ruta)
            fam[base][idioma] = ruta
    return dict(fam)


def leer(ruta: str) -> str:
    with open(os.path.join(KIT, ruta), encoding="utf-8") as fh:
        return fh.read()


def linea_de_idiomas(base: str, idioma: str) -> str:
    partes = [NOMBRES[i] if i == idioma else f"[{NOMBRES[i]}]({os.path.basename(version(base, i))})" for i in IDIOMAS]
    return "*" + " · ".join(partes) + "*"


def trocear(texto: str):
    """(la prosa, los bloques de código [(info, cuerpo)])."""
    bloques = [(m.group(3).strip(), m.group(4)) for m in VALLA.finditer(texto)]
    return VALLA.sub("\n", texto), bloques


def sin_comentarios(cuerpo: str) -> str:
    """El código de un bloque sin lo que se traduce: los comentarios (# o // al empezar la línea o tras un espacio, y
    <!-- … -->)."""
    lineas = []
    for linea in cuerpo.splitlines():
        linea = re.sub(r"<!--.*?-->", "", linea)
        linea = re.sub(r"(^|\s)(?:#|//)(?:\s.*|$)", r"\1", linea)
        lineas.append(linea.rstrip())
    while lineas and not lineas[-1]:
        lineas.pop()
    return "\n".join(lineas)


def sin_etiquetas_mermaid(cuerpo: str) -> str:
    """Un diagrama Mermaid sin lo que se traduce: las etiquetas de nodos y flechas, los mensajes, las notas y los
    títulos. Quedan los nodos, las flechas y los estilos."""
    lineas = []
    for linea in cuerpo.splitlines():
        linea = re.sub(r"%%.*", "", linea)
        linea = re.sub(r'"[^"]*"', '""', linea)
        linea = re.sub(r"\|[^|]*\|", "||", linea)
        linea = re.sub(r"\[[^\]]*\]|\([^)]*\)|\{[^}]*\}", lambda m: m.group(0)[0] + m.group(0)[-1], linea)
        linea = re.sub(r"^(\s*(?:participant|actor)\s+\S+\s+as)\b.*", r"\1", linea)
        linea = re.sub(r"^(\s*(?:loop|alt|else|opt|par|and|critical|option|break|rect|title|section)\b).*", r"\1", linea)
        if not re.match(r"\s*(?:classDef|style|linkStyle|class|click)\b", linea):
            linea = re.sub(r":.*", ":", linea)
        lineas.append(linea.rstrip())
    while lineas and not lineas[-1]:
        lineas.pop()
    return "\n".join(lineas)


def slug(titulo: str) -> str:
    """El ancla que GitHub le da a un título."""
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", titulo)
    t = re.sub(r"<[^>]+>", "", t).replace("`", "").strip().lower()
    return re.sub(r"[^\w\- ]", "", t).replace(" ", "-")


def anclas(texto: str):
    vistas = collections.Counter()
    salida = set(re.findall(r"\bid=\"([^\"]+)\"", texto)) | set(re.findall(r"<a name=\"([^\"]+)\"", texto))
    for _, titulo in TITULO.findall(trocear(texto)[0]):
        s = slug(titulo)
        salida.add(s if not vistas[s] else f"{s}-{vistas[s]}")
        vistas[s] += 1
    return salida


def palabras(prosa: str) -> str:
    """La prosa sin código en línea, destinos de enlaces, etiquetas, URL ni citas «…»."""
    t = EN_LINEA.sub(" ", prosa)
    t = re.sub(r"\]\([^)]*\)", "]", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"https?://\S+", " ", t)
    return re.sub(r"«[^»]*»", " ", t)


def ajenas(texto: str, idioma: str):
    """Las palabras que delatan otro idioma, o el portugués de Brasil."""
    vistas = [m.group(0) for m in AJENAS[idioma].finditer(texto)]
    if idioma == "pt-PT":
        vistas += [m.group(0) for m in BRASIL.finditer(texto)] + [m.group(0) for m in GERUNDIO.finditer(texto)]
        vistas += [m.group(0).lstrip("# \t") for m in PREGUNTA_BR.finditer(texto)]
    if idioma != "en":
        ingles = [m.group(0) for m in INGLES.finditer(texto)]
        if len(ingles) > INGLES_MAX:
            vistas += ingles
    return vistas


def _diferencia(a: collections.Counter, b: collections.Counter, n: int = 8) -> str:
    faltan, sobran = list((a - b).elements())[:n], list((b - a).elements())[:n]
    return (f"le falta {faltan} " if faltan else "") + (f"le sobra {sobran}" if sobran else "")


def _destino(destino: str, desde: str, docs) -> tuple:
    """(la ruta del repo a la que va, el ancla), o (None, None) si sale del repo."""
    if ESQUEMA.match(destino):
        return None, None
    ruta, _, ancla = destino.partition("#")
    if not ruta:
        return desde, ancla
    return os.path.normpath(os.path.join(os.path.dirname(desde), ruta)), ancla


def del_sitio(destino: str, idioma: str):
    """Un enlace de fuera: (el destino sin su idioma, para comparar las versiones; el problema, o None). En
    harness-jump.dev, cada versión va a las páginas de su idioma, salvo las que solo están en inglés."""
    m = SITIO.match(destino)
    if not m:
        return destino, None
    resto = destino[m.end():]
    carpeta = re.split(r"[/#?]", resto, maxsplit=1)[0]
    suyo = next((i for i, c in CARPETA_DEL_IDIOMA.items() if c and c == carpeta), "en")
    if suyo != "en":
        resto = resto[len(carpeta):].lstrip("/")
    if suyo == idioma or (suyo == "en" and resto.startswith(SOLO_EN_INGLES)):
        return "https://harness-jump.dev/" + resto, None
    bueno = "https://harness-jump.dev/" + "/".join(x for x in (CARPETA_DEL_IDIOMA[idioma], resto) if x)
    return "https://harness-jump.dev/" + resto, f"va a otro idioma: tiene que ir a {bueno}"


def _enlaces(prosa: str, ruta: str, idioma: str, docs, todos):
    """(los destinos sin su idioma, para comparar las versiones; los problemas de idioma y de anclas)."""
    normalizados, problemas = collections.Counter(), []
    for destino in ENLACE.findall(prosa) + REFERENCIA.findall(prosa) + ATRIBUTO.findall(prosa):
        a_donde, ancla = _destino(destino, ruta, docs)
        if a_donde is None:
            normal, malo = del_sitio(destino, idioma)
            if malo:
                problemas.append(f"{ruta}: «{destino}» {malo}")
            normalizados[normal] += 1
            continue
        if a_donde in docs:
            base, otro = idioma_de(a_donde)
            if a_donde != ruta and otro != idioma:
                problemas.append(f"{ruta}: «{destino}» va a otro idioma: tiene que ir a "
                                 f"{os.path.relpath(version(base, idioma), os.path.dirname(ruta) or '.')}")
            normalizados[base + ("#" if ancla else "")] += 1
        else:
            # Lo demás del repo (una imagen, un script…): si tiene versión en este idioma (x.es.webp), va a esa; si no,
            # a la base, que vale para los tres.
            base, _ = idioma_de(a_donde)
            if not os.path.exists(os.path.join(KIT, a_donde)):
                problemas.append(f"{ruta}: «{destino}» no existe")
            else:
                bueno = version(base, idioma) if version(base, idioma) in todos else base
                if a_donde != bueno:
                    problemas.append(f"{ruta}: «{destino}» va a otro idioma: tiene que ir a "
                                     f"{os.path.relpath(bueno, os.path.dirname(ruta) or '.')}")
            normalizados[base + ("#" if ancla else "")] += 1
        if ancla and a_donde in todos and a_donde.endswith((".md", ".html")):
            if urllib.parse.unquote(ancla) not in anclas(leer(a_donde)):
                problemas.append(f"{ruta}: el ancla de «{destino}» no existe")
    return normalizados, problemas


def revisar_md(base: str, fam: dict, docs, todos):
    problemas, datos = [], {}
    for idioma in IDIOMAS:
        ruta = fam[idioma]
        prosa, bloques = trocear(leer(ruta))
        lineas = prosa.splitlines()
        h1 = next((n for n, linea in enumerate(lineas) if re.match(r"# ", linea)), None)
        esperada = linea_de_idiomas(base, idioma)
        if h1 is None:
            problemas.append(f"{ruta}: no tiene título de nivel 1")
        else:
            siguiente = next((n for n in range(h1 + 1, len(lineas)) if lineas[n].strip()), None)
            if siguiente is None or lineas[siguiente].strip() != esperada:
                problemas.append(f"{ruta}: la línea bajo el título tiene que ser «{esperada}»")
            else:
                del lineas[siguiente]
        prosa = "\n".join(lineas)
        enlaces, malos = _enlaces(prosa, ruta, idioma, docs, todos)
        problemas += malos
        problemas += [f"{ruta}: «{p}» no es de esta versión" for p in sorted(set(ajenas(palabras(prosa), idioma)))]
        datos[idioma] = {
            "titulos": TITULO.findall(prosa),
            "bloques": [(info, sin_etiquetas_mermaid(cuerpo) if info == "mermaid" else sin_comentarios(cuerpo))
                        for info, cuerpo in bloques],
            "en_linea": collections.Counter(" ".join(m.group(2).split()) for m in EN_LINEA.finditer(prosa)),
            "enlaces": enlaces,
        }
    en = datos["en"]
    for idioma in IDIOMAS[1:]:
        ruta, d = fam[idioma], datos[idioma]
        niveles = ([len(h) for h, _ in en["titulos"]], [len(h) for h, _ in d["titulos"]])
        if niveles[0] != niveles[1]:
            n = next((i for i, (a, b) in enumerate(zip(*niveles)) if a != b), min(map(len, niveles)))
            cerca = [t for _, t in en["titulos"][n:n + 1]]
            problemas.append(f"{ruta}: los títulos no son los del inglés: {len(niveles[1])} frente a {len(niveles[0])}, "
                             f"y el primero distinto es el n.º {n + 1} (en inglés, {cerca})")
        if len(en["bloques"]) != len(d["bloques"]):
            problemas.append(f"{ruta}: {len(d['bloques'])} bloques de código, y el inglés tiene {len(en['bloques'])}")
        for n, ((info_a, a), (info_b, b)) in enumerate(zip(en["bloques"], d["bloques"]), 1):
            if info_a != info_b or a != b:
                distinta = next((f"«{x}» / «{y}»" for x, y in zip(a.splitlines(), b.splitlines()) if x != y),
                                "las líneas")
                problemas.append(f"{ruta}: el bloque de código n.º {n} no es el del inglés ({distinta})")
        if en["en_linea"] != d["en_linea"]:
            problemas.append(f"{ruta}: el código en línea no es el del inglés: " + _diferencia(en["en_linea"],
                                                                                               d["en_linea"]))
        if en["enlaces"] != d["enlaces"]:
            problemas.append(f"{ruta}: los enlaces no son los del inglés: " + _diferencia(en["enlaces"], d["enlaces"]))
    return problemas


CADENA = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`", re.S)
ETIQUETA = re.compile(r"<(/?)([a-zA-Z][\w-]*)((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>")
ATRIBUTOS = re.compile(r"([\w:-]+)(?:\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+))?")


# Los atributos con texto para personas: se traducen. Los demás (class, style, id, href…) son código.
ATRIBUTOS_DE_TEXTO = {"title", "alt", "aria-label", "placeholder", "content", "label", "value"}


def _es_texto(valor: str) -> bool:
    """¿Es texto para personas (se traduce) y no código? Lleva espacios, letras fuera del ASCII o mayúscula al
    empezar."""
    return bool(re.search(r"\s|[^\x00-\x7f]", valor)) or valor[:1].isupper()


def _esqueleto_js(js: str):
    def cadena(m):
        return '""' if _es_texto(m.group(0)[1:-1]) else m.group(0)
    js = CADENA.sub(cadena, js)
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    js = re.sub(r"(^|[^:\\])//[^\n]*", r"\1", js)
    return [linea.strip() for linea in js.splitlines() if linea.strip()]


def _esqueleto_html(cuerpo: str, docs):
    salida = []
    for cierre, nombre, atributos in ETIQUETA.findall(cuerpo):
        partes = []
        for clave, valor in ATRIBUTOS.findall(atributos):
            if clave == "aria-current":     # el selector de idioma marca en cada versión la suya
                continue
            valor = valor.strip("\"'")
            if clave == "lang" or clave in ATRIBUTOS_DE_TEXTO or (clave.startswith("data-") and _es_texto(valor)):
                valor = "…"
            elif clave in ("href", "src") and not ESQUEMA.match(valor):
                valor = idioma_de(valor)[0]
            partes.append(f"{clave}={valor}")
        salida.append(f"<{cierre}{nombre} {' '.join(partes)}>")
    return salida


def revisar_html(base: str, fam: dict, docs):
    problemas, datos = [], {}
    for idioma in IDIOMAS:
        ruta, texto = fam[idioma], leer(fam[idioma])
        m = re.search(r"<html\b[^>]*\blang=\"([^\"]+)\"", texto)
        if not m or m.group(1) != idioma:
            problemas.append(f"{ruta}: <html lang> tiene que ser «{idioma}»")
        for otro in IDIOMAS:
            if otro != idioma and f'href="{os.path.basename(version(base, otro))}"' not in texto:
                problemas.append(f"{ruta}: falta el enlace a {os.path.basename(version(base, otro))}")
        for destino in re.findall(r"\bhref=\"([^\"#]+)", texto):
            a_donde = _destino(destino, ruta, docs)[0]
            if a_donde in docs and idioma_de(a_donde)[0] != base and idioma_de(a_donde)[1] != idioma:
                problemas.append(f"{ruta}: «{destino}» va a otro idioma: tiene que ir a "
                                 f"{os.path.basename(version(idioma_de(a_donde)[0], idioma))}")
        guiones = re.findall(r"<script\b[^>]*>(.*?)</script>", texto, re.S)
        estilos = re.findall(r"<style\b[^>]*>(.*?)</style>", texto, re.S)
        cuerpo = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", "", texto, flags=re.S)
        visible = re.sub(r"<[^>]+>", " ", cuerpo) + " " + " ".join(
            m.group(0)[1:-1] for g in guiones for m in CADENA.finditer(g) if _es_texto(m.group(0)[1:-1]))
        problemas += [f"{ruta}: «{p}» no es de esta versión" for p in sorted(set(ajenas(palabras(visible), idioma)))]
        datos[idioma] = {"js": [x for g in guiones for x in _esqueleto_js(g)], "css": estilos,
                         "etiquetas": _esqueleto_html(cuerpo, docs)}
    for idioma in IDIOMAS[1:]:
        ruta = fam[idioma]
        for clave, que in (("css", "el CSS"), ("js", "el JavaScript, sin sus frases"),
                           ("etiquetas", "las etiquetas, sin su texto")):
            a, b = datos["en"][clave], datos[idioma][clave]
            if a != b:
                distinta = next((f"«{str(x)[:120]}» / «{str(y)[:120]}»" for x, y in zip(a, b) if x != y),
                                f"{len(b)} frente a {len(a)}")
                problemas.append(f"{ruta}: {que} no es lo del inglés ({distinta})")
    return problemas


def _hojas(x, donde=""):
    """Los textos de la portada, con su sitio: («hero.frase», texto)."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _hojas(v, f"{donde}.{k}" if donde else k)
    elif isinstance(x, list):
        for n, v in enumerate(x):
            yield from _hojas(v, f"{donde}[{n}]")
    else:
        yield donde, x


def _forma(x):
    """La estructura de los textos, sin los textos: las claves y cuántos elementos tiene cada lista."""
    if isinstance(x, dict):
        return {k: _forma(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_forma(v) for v in x]
    return type(x).__name__


def revisar_portada(textos: dict, ruta: str = PORTADA):
    """Los textos de la portada (o los del aviso, en `ruta`) en los tres idiomas: la misma estructura, nada vacío, el mismo código en línea, la
    orden igual, los enlaces a las páginas de su idioma y sin palabras de otro idioma. [] si están bien."""
    faltan = [f"{ruta}: falta «{i}»" for i in IDIOMAS if i not in textos]
    if faltan:
        return faltan
    problemas, hojas = [], {i: dict(_hojas(textos[i])) for i in IDIOMAS}
    for idioma in IDIOMAS[1:]:
        if _forma(textos[idioma]) != _forma(textos["en"]):
            distintas = sorted(set(hojas["en"]) ^ set(hojas[idioma]))[:6]
            problemas.append(f"{ruta}: «{idioma}» no tiene la estructura del inglés ({distintas})")
    if problemas:
        return problemas
    for donde in hojas["en"]:
        valores = {i: hojas[i][donde] for i in IDIOMAS}
        if any(not isinstance(v, str) or not v.strip() for v in valores.values()):
            problemas.append(f"{ruta}: «{donde}» tiene que ser un texto, y no vacío, en los tres idiomas")
            continue
        if donde.endswith("comando"):
            if len(set(valores.values())) != 1:
                problemas.append(f"{ruta}: «{donde}» es una orden: tiene que ser igual en los tres idiomas")
            continue
        if donde.lower().endswith("url"):
            sin_idioma = set()
            for idioma, v in valores.items():
                destino = "https://harness-jump.dev" + v if v.startswith("/") else v
                normal, malo = del_sitio(destino, idioma)
                if malo:
                    problemas.append(f"{ruta}: «{idioma}.{donde}» ({v}) {malo}")
                sin_idioma.add(normal.split("#")[0])   # las anclas sí cambian: son los títulos de cada idioma
            if len(sin_idioma) != 1:
                problemas.append(f"{ruta}: «{donde}» no va a la misma página en los tres idiomas: {sorted(sin_idioma)}")
            continue
        codigo = {i: sorted(re.findall(r"`([^`]+)`", v)) for i, v in valores.items()}
        for idioma in IDIOMAS[1:]:
            if codigo[idioma] != codigo["en"]:
                problemas.append(f"{ruta}: el código en línea de «{idioma}.{donde}» no es el del inglés: "
                                 f"{codigo[idioma]} / {codigo['en']}")
        for idioma, v in valores.items():
            for url in re.findall(r"https?://[^\s)»,;]+", v):
                malo = del_sitio(url.rstrip("."), idioma)[1]
                if malo:
                    problemas.append(f"{ruta}: en «{idioma}.{donde}», «{url}» {malo}")
    for idioma in IDIOMAS:
        prosa = " ".join(v for d, v in hojas[idioma].items() if not d.endswith("comando") and not d.lower().endswith("url"))
        problemas += [f"{ruta}: «{p}» no es de la versión «{idioma}»"
                      for p in sorted(set(ajenas(palabras(prosa), idioma)))]
    return problemas


def revisar(base: str, fams: dict, todos=None):
    """Los problemas de un documento y sus dos hermanos; [] si están bien."""
    fam = fams.get(base, {})
    faltan = [f"falta {version(base, i)}" for i in IDIOMAS if i not in fam]
    if faltan:
        return faltan
    docs = {version(b, i) for b in fams for i in IDIOMAS}   # también las versiones que aún faltan
    todos = set(todos or docs)
    return revisar_html(base, fam, docs) if base.endswith(".html") else revisar_md(base, fam, docs, todos)


class Idiomas(unittest.TestCase):
    def setUp(self):
        self.todos = archivos()
        if self.todos is None:
            self.skipTest("fuera de un clon de git")
        self.familias = familias(self.todos)

    def test_hay_documentos(self):
        self.assertIn("README.md", self.familias)
        self.assertIn(os.path.join("docs", "install-with-an-agent.md"), self.familias)

    def test_las_tres_versiones_de_cada_documento_dicen_lo_mismo(self):
        for base in sorted(self.familias):
            with self.subTest(documento=base):
                self.assertEqual(revisar(base, self.familias, self.todos), [])

    def test_los_textos_de_la_portada_dicen_lo_mismo(self):
        self.assertIn(PORTADA, self.todos)
        with open(os.path.join(KIT, PORTADA), encoding="utf-8") as fh:
            self.assertEqual(revisar_portada(json.load(fh)), [])

    def test_los_textos_del_aviso_de_cookies_dicen_lo_mismo(self):
        self.assertIn(AVISO, self.todos)
        with open(os.path.join(KIT, AVISO), encoding="utf-8") as fh:
            self.assertEqual(revisar_portada(json.load(fh), AVISO), [])


class Revisor(unittest.TestCase):
    """El revisor ve lo que tiene que ver: aquí, con documentos de mentira."""

    def revisar(self, textos):
        global KIT
        antes = KIT
        with tempfile.TemporaryDirectory() as d:
            KIT = d
            try:
                for ruta, texto in textos.items():
                    os.makedirs(os.path.join(d, os.path.dirname(ruta)), exist_ok=True)
                    with open(os.path.join(d, ruta), "w", encoding="utf-8") as fh:
                        fh.write(texto)
                return revisar("x.md", familias(sorted(textos)), sorted(textos))
            finally:
                KIT = antes

    BUENO = {
        "x.md": "# Title\n\n*English · [Español](x.es.md) · [Português](x.pt-PT.md)*\n\nSee [the map](y.md#how-it-works)"
                " and run `agentes doctor`. Online: [the site](https://harness-jump.dev/guide/) and [its colours]"
                "(https://harness-jump.dev/design-system/).\n\n```bash\nagentes doctor   # check\n```\n\n"
                "## How it works\n",
        "x.es.md": "# Título\n\n*[English](x.md) · Español · [Português](x.pt-PT.md)*\n\nMira [el mapa]"
                   "(y.es.md#cómo-funciona) y lanza `agentes doctor`. En línea: [la web](https://harness-jump.dev/es/guide/)"
                   " y [sus colores](https://harness-jump.dev/design-system/).\n\n```bash\nagentes doctor   # comprueba\n"
                   "```\n\n## Cómo funciona\n",
        "x.pt-PT.md": "# Título\n\n*[English](x.md) · [Español](x.es.md) · Português*\n\nVê [o mapa]"
                      "(y.pt-PT.md#como-funciona) e corre `agentes doctor`. Online: [o site]"
                      "(https://harness-jump.dev/pt/guide/) e [as suas cores](https://harness-jump.dev/design-system/)."
                      "\n\n```bash\nagentes doctor   # verifica\n```\n\n## Como funciona\n",
        "y.md": "# Y\n\n*English · [Español](y.es.md) · [Português](y.pt-PT.md)*\n\n## How it works\n",
        "y.es.md": "# Y\n\n*[English](y.md) · Español · [Português](y.pt-PT.md)*\n\n## Cómo funciona\n",
        "y.pt-PT.md": "# Y\n\n*[English](y.md) · [Español](y.es.md) · Português*\n\n## Como funciona\n",
    }

    def con(self, ruta, viejo, nuevo):
        textos = dict(self.BUENO)
        self.assertIn(viejo, textos[ruta])
        textos[ruta] = textos[ruta].replace(viejo, nuevo)
        return self.revisar(textos)

    def test_tres_versiones_bien_no_dan_nada(self):
        self.assertEqual(self.revisar(self.BUENO), [])

    def test_falta_una_version(self):
        textos = dict(self.BUENO)
        del textos["x.pt-PT.md"]
        self.assertEqual(self.revisar(textos), ["falta x.pt-PT.md"])

    def test_lo_que_tiene_que_ver(self):
        casos = [
            ("x.es.md", "*[English](x.md) · Español", "*[English](x.md) · Castellano", "la línea bajo el título"),
            ("x.es.md", "(y.es.md#", "(y.md#", "va a otro idioma"),
            ("x.es.md", "#cómo-funciona", "#como-funciona", "el ancla"),
            ("x.es.md", "`agentes doctor`", "`agentes médico`", "el código en línea"),
            ("x.es.md", "agentes doctor   # comprueba", "agentes doctr   # comprueba", "el bloque de código"),
            ("x.es.md", "## Cómo funciona", "### Cómo funciona", "los títulos"),
            ("x.pt-PT.md", "e corre", "e salve o arquivo e corre", "no es de esta versión"),
            ("x.pt-PT.md", "Vê [o mapa]", "Estás usando [o mapa]", "no es de esta versión"),
            ("x.pt-PT.md", "Vê [o mapa]", "Mira también [o mapa]", "no es de esta versión"),
            ("x.pt-PT.md", "## Como funciona", "## Por que funciona", "no es de esta versión"),
            ("x.es.md", "Mira [el mapa]", "See the map, and the rest, with this [el mapa]", "no es de esta versión"),
            ("x.md", "See [the map]", "See [the map](https://example.com) and", "los enlaces"),
            ("x.es.md", "(https://harness-jump.dev/es/guide/)", "(https://harness-jump.dev/guide/)", "va a otro idioma"),
            ("x.pt-PT.md", "(https://harness-jump.dev/pt/guide/)", "(https://harness-jump.dev/es/guide/)",
             "tiene que ir a https://harness-jump.dev/pt/guide/"),
            ("x.md", "(https://harness-jump.dev/guide/)", "(https://harness-jump.dev/pt/guide/)", "va a otro idioma"),
            ("x.es.md", "(https://harness-jump.dev/es/guide/)", "(https://harness-jump.dev/es/install.md)", "los enlaces"),
        ]
        for ruta, viejo, nuevo, aviso in casos:
            with self.subTest(aviso=aviso, ruta=ruta):
                problemas = self.con(ruta, viejo, nuevo)
                self.assertTrue(any(aviso in p for p in problemas), problemas)

    def test_cada_version_ensena_las_imagenes_de_su_idioma(self):
        """a.webp tiene versión en los tres idiomas y b.webp no: cada documento enseña la a de su idioma y la b de
        todos."""
        imagenes = {"img/a.webp": "", "img/a.es.webp": "", "img/a.pt-PT.webp": "", "img/b.webp": ""}
        suya = {"x.md": "a.webp", "x.es.md": "a.es.webp", "x.pt-PT.md": "a.pt-PT.webp"}
        textos = {**self.BUENO, **imagenes}
        for ruta, nombre in suya.items():
            textos[ruta] += f'\n<img src="img/{nombre}"> <img src="img/b.webp">\n'
        self.assertEqual(self.revisar(textos), [])
        casos = [
            ("x.es.md", "img/a.es.webp", "img/a.webp", "tiene que ir a img/a.es.webp"),
            ("x.pt-PT.md", "img/a.pt-PT.webp", "img/a.es.webp", "tiene que ir a img/a.pt-PT.webp"),
            ("x.md", "img/a.webp", "img/a.es.webp", "tiene que ir a img/a.webp"),
            ("x.es.md", "img/b.webp", "img/c.webp", "«img/c.webp» no existe"),
        ]
        for ruta, viejo, nuevo, aviso in casos:
            with self.subTest(aviso=aviso, ruta=ruta):
                malos = dict(textos)
                malos[ruta] = malos[ruta].replace(f'"{viejo}"', f'"{nuevo}"')
                problemas = self.revisar(malos)
                self.assertTrue(any(aviso in p for p in problemas), problemas)

    def test_la_web_por_idiomas(self):
        self.assertEqual(del_sitio("https://harness-jump.dev", "en"), ("https://harness-jump.dev/", None))
        self.assertEqual(del_sitio("https://harness-jump.dev/es/#a", "es"), ("https://harness-jump.dev/#a", None))
        self.assertEqual(del_sitio("https://harness-jump.dev/pt", "pt-PT"), ("https://harness-jump.dev/", None))
        self.assertEqual(del_sitio("https://harness-jump.dev/install.sh", "es")[1], None)
        self.assertEqual(del_sitio("https://harness-jump.dev/", "es")[1],
                         "va a otro idioma: tiene que ir a https://harness-jump.dev/es")
        self.assertEqual(del_sitio("https://harness-jump.dev.example.com/es/", "en"),
                         ("https://harness-jump.dev.example.com/es/", None))
        self.assertEqual(del_sitio("https://github.com/x", "es"), ("https://github.com/x", None))

    def test_las_etiquetas_de_los_diagramas_se_traducen(self):
        es = ('flowchart TB\n  subgraph L["CAPA 2 · LOCAL"]\n    A[Agente] -->|lee| B("Reglas")\n  end\n'
              '  classDef x fill:#fff\nsequenceDiagram\n  participant U as Usuario\n  U->>A: Abre el agente\n'
              '  Note over U,A: Una nota\n  loop Cada 2 h\n  end\n')
        en = ('flowchart TB\n  subgraph L["LAYER 2 · LOCAL"]\n    A[Agent] -->|reads| B("Rules")\n  end\n'
              '  classDef x fill:#fff\nsequenceDiagram\n  participant U as User\n  U->>A: Opens the agent\n'
              '  Note over U,A: A note\n  loop Every 2 h\n  end\n')
        self.assertEqual(sin_etiquetas_mermaid(es), sin_etiquetas_mermaid(en))
        self.assertNotEqual(sin_etiquetas_mermaid(en), sin_etiquetas_mermaid(en.replace("A --> B", "A --> C").replace(
            "-->|reads| B", "-->|reads| C")))
        self.assertNotEqual(sin_etiquetas_mermaid(en), sin_etiquetas_mermaid(en.replace("fill:#fff", "fill:#000")))

    def test_los_comentarios_del_codigo_se_traducen(self):
        self.assertEqual(sin_comentarios("a   # uno\n# dos\nb // tres\n<!-- c --><p>\necho \"#x\" ${a#b}\n"),
                         "a\n\nb\n<p>\necho \"#x\" ${a#b}")


class RevisorDeLaPortada(unittest.TestCase):
    """revisar_portada ve lo que tiene que ver, con unos textos de mentira."""

    BUENO = {
        "en": {"hero": {"frase": "Download https://harness-jump.dev/install.md and read it.", "guiaUrl": "/guide/#one",
                        "nota": "It changes nothing until you say yes."},
               "pasos": {"comando": "curl -fsSL https://harness-jump.dev/install.sh | bash",
                         "items": [{"texto": "Rules in `AGENTS.md`, everywhere."}]},
               "mas": {"url": "/design-system/"}},
        "es": {"hero": {"frase": "Descarga https://harness-jump.dev/es/install.md y léelo.",
                        "guiaUrl": "/es/guide/#uno", "nota": "No cambia nada hasta que digas que sí."},
               "pasos": {"comando": "curl -fsSL https://harness-jump.dev/install.sh | bash",
                         "items": [{"texto": "Reglas en `AGENTS.md`, en todas partes."}]},
               "mas": {"url": "/design-system/"}},
        "pt-PT": {"hero": {"frase": "Descarrega https://harness-jump.dev/pt/install.md e lê-o.",
                           "guiaUrl": "/pt/guide/#um", "nota": "Não altera nada até dizeres que sim."},
                  "pasos": {"comando": "curl -fsSL https://harness-jump.dev/install.sh | bash",
                            "items": [{"texto": "Regras em `AGENTS.md`, em todo o lado."}]},
                  "mas": {"url": "/design-system/"}},
    }

    def con(self, idioma, donde, nuevo):
        textos = json.loads(json.dumps(self.BUENO))
        x = textos[idioma]
        *camino, ultima = donde
        for paso in camino:
            x = x[paso]
        if nuevo is None:
            del x[ultima]
        else:
            x[ultima] = nuevo
        return revisar_portada(textos)

    def test_bien_no_da_nada(self):
        self.assertEqual(revisar_portada(self.BUENO), [])

    def test_lo_que_tiene_que_ver(self):
        casos = [
            ("es", ("hero", "nota"), None, "estructura"),
            ("pt-PT", ("pasos", "items"), [], "estructura"),
            ("es", ("hero", "nota"), "  ", "no vacío"),
            ("es", ("pasos", "comando"), "curl -fsSL https://harness-jump.dev/install.sh | bash -s", "es una orden"),
            ("es", ("hero", "guiaUrl"), "/guide/#uno", "va a otro idioma"),
            ("pt-PT", ("hero", "guiaUrl"), "/pt/architecture/", "no va a la misma página"),
            ("es", ("hero", "frase"), "Descarga https://harness-jump.dev/install.md y léelo.", "va a otro idioma"),
            ("es", ("pasos", "items", 0, "texto"), "Reglas en `CLAUDE.md`, en todas partes.", "código en línea"),
            ("pt-PT", ("hero", "nota"), "Não muda nada até você dizer que sim.", "no es de la versión"),
            ("es", ("hero", "nota"), "It changes nothing when you say yes, and with this, from that.",
             "no es de la versión"),
        ]
        for idioma, donde, nuevo, aviso in casos:
            with self.subTest(aviso=aviso, donde=donde):
                problemas = self.con(idioma, donde, nuevo)
                self.assertTrue(any(aviso in p for p in problemas), problemas)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--familia"]:
        todos = archivos() or []
        fams = familias(todos)
        problemas = [p for base in dict.fromkeys(idioma_de(a)[0] for a in sys.argv[2:] or sorted(fams))
                     for p in revisar(base, fams, todos)]
        print("\n".join(problemas) or "ok")
        sys.exit(1 if problemas else 0)
    unittest.main()
