"""Adónde llevan las palabras de una línea de shell: con esto mira el cortafuegos de agy si alguna llega a ~/secrets.

Cada palabra se sigue como la seguirían bash y después el sistema:
- las llaves, solo las que van sin comillas ({a,b}, {1..300}, unas dentro de otras), desplegadas antes que nada;
- la casa (~, ~+, ~-, $HOME, ${HOME}) y las URL file:, con cualquier host;
- los comodines sin comillas (*, ?, [..]), contra lo que hay en cada carpeta, y lo que va detrás de ellos;
- los enlaces y los «..», como el sistema: el «..» sale de adonde lleva el enlace de delante;
- lo que va tras un «=», una «@» o un «<» (dd if=…, --file=…, curl -d @…, curl -F 'f=<…') y lo que va pegado a una
  opción corta (-f…, -C…), y lo de delante o detrás de «:» o «,» si empieza como una ruta absoluta;
- desde cada carpeta en que puede correr la orden: la suya, adonde llevan los cd y pushd (también con comodines) y
  las opciones que cambian de carpeta (env -C, sudo -D, tar -C, git -C, make -C…), pegadas, agrupadas (-iC),
  abreviadas (--ch, --dir) o dentro de un env -S, con un cd detrás de otro.

Lo que va entre comillas no se expande: '*' es un asterisco. Los argumentos de echo y printf y el patrón de grep no se
leen como rutas, salvo que sean absolutos o lleven comodines (bash los expande igual).

Ante la duda, se niega (Duda): lo que sale demasiado grande para mirarlo (llaves, comodines, carpetas) y lo que no se
entiende. Lo que no se ve: el valor de las variables y de $(…) (solo se niega si lo que va detrás nombra ~/secrets),
el código de los intérpretes (python -c…) y lo que lee una orden recursiva desde una carpeta de arriba (grep -r x ~,
un tar de la casa entera…).
"""

from __future__ import annotations

import os
import re
import urllib.parse
from typing import Any, Dict, Iterator, List, Optional, Pattern, Sequence, Set, Tuple

from . import shell

# Una palabra, letra a letra: (letra, marca) con la marca de shell.Palabra («u» sin comillas, «q» con comillas, «x» de
# una expansión), o (None, (patrón, comodín)) para un grupo de llaves que se mira entero, como un patrón.
Atomo = Tuple[Optional[str], Any]
Estado = Tuple[str, int]             # (ruta real o que no existe, cuántos nombres que no existen van detrás)

MAX_PALABRAS = 1024                  # las que salen de desplegar unas llaves a mano; con más, se miran como patrones
MAX_ESTADOS = 4096                   # caminos que se siguen a la vez
MAX_LISTADOS = 512                   # carpetas que se leen (comodines y llaves grandes) en una línea
MAX_ENTRADAS = 20000                 # entradas de una carpeta
MAX_BASES = 32                       # carpetas en que pueden correr las órdenes de una línea
MAX_CANDIDATAS = 512                 # trozos de una palabra que se miran como rutas
SEPARADORES = "=@<"
SEPARADORES_ABSOLUTOS = ":,"
ESPECIALES = set("/=@<:,~$")         # unas llaves con esto dentro se despliegan siempre a mano
CASA = re.compile(r"^\$(?:HOME|\{HOME\})(?![A-Za-z0-9_])")
AQUI = re.compile(r"^\$(?:PWD|\{PWD\})(?![A-Za-z0-9_])")
ANTES = re.compile(r"^\$(?:OLDPWD|\{OLDPWD\})(?![A-Za-z0-9_])")
VARIABLE_SUELTA = re.compile(r"\$(?:\{[^}]*\}|[A-Za-z_][A-Za-z0-9_]*|[0-9@*#?$!-])")
PROC_CWD = re.compile(r"^/proc/(?:self|thread-self|\d+)(?:/task/\d+)?$")
CD = {"cd", "pushd", "popd"}
BUCLES = {"for", "while", "until", "select"}
ECO = {"echo", "printf"}
GREP = {"grep", "egrep", "fgrep"}
GREP_VALOR = "efmABCdD"
# ripgrep (clap, sin abreviaturas): las opciones que llevan valor, para saber cuál es el patrón (rg secrets ~/dev).
RG_VALOR = "ABCdEefgjMmrtT"
RG_LARGAS = ("--after-context", "--before-context", "--context", "--color", "--colors", "--context-separator",
             "--dfa-size-limit", "--encoding", "--engine", "--field-context-separator", "--field-match-separator",
             "--file", "--generate", "--glob", "--hostname-bin", "--hyperlink-format", "--iglob", "--ignore-file",
             "--max-columns", "--max-count", "--max-depth", "--maxdepth", "--max-filesize", "--path-separator", "--pre",
             "--pre-glob", "--regex-size-limit", "--regexp", "--replace", "--sort", "--sortr", "--threads", "--type",
             "--type-add", "--type-clear", "--type-not")


class Duda(Exception):
    """No se puede comprobar adónde lleva: demasiado grande o no se entiende. Ante la duda, se niega."""


class _Muchas(Exception):
    pass


class Contexto:
    """Lo que se mira de una línea: ~/secrets, las carpetas leídas y las bases (dónde corre cada orden)."""

    def __init__(self, base: str) -> None:
        casa = os.path.expanduser("~")
        lexica = os.path.normpath(os.path.join(casa, "secrets"))
        self.casa = self.real(casa)
        self.secrets = list(dict.fromkeys([lexica, self.real(lexica)]))
        self.nombres_secrets = {os.path.basename(s) for s in self.secrets}
        self.listados: Dict[str, List[str]] = {}
        self.bases: Set[str] = {self.real(base)} if base else set()
        self.desconocida = not base          # alguna orden corre en una carpeta que no se sabe
        self.demasiadas = False              # salen demasiadas carpetas: una ruta relativa no se puede mirar
        self.no_entendida = False
        self.demasiado_hondo = False
        self.bucle = False                   # for, while, until o select: un cd puede correr varias veces

    @staticmethod
    def real(ruta: str) -> str:
        if "\0" in ruta or len(ruta) > 4096:
            raise Duda("una ruta rara")
        return os.path.realpath(ruta)

    def en_secrets(self, ruta: str) -> bool:
        return any(shell.bajo(ruta, s) for s in self.secrets)

    def listar(self, carpeta: str) -> List[str]:
        if carpeta not in self.listados:
            if len(self.listados) >= MAX_LISTADOS:
                raise Duda("demasiadas carpetas que leer")
            try:
                entradas = os.listdir(carpeta)
            except OSError:
                entradas = []
            if len(entradas) > MAX_ENTRADAS:
                raise Duda(f"demasiadas entradas en {carpeta}")
            self.listados[carpeta] = entradas
        return self.listados[carpeta]


# --- Las palabras, con sus marcas ---------------------------------------------------------------------------------
def marcada(p: Any) -> Tuple[str, str]:
    """(texto, marca) de una palabra. Sin marca (lo que parte env -S o una línea que no se entiende), todo va sin
    comillas, y lo que parece una variable sale de una expansión."""
    if isinstance(p, tuple):
        return p
    texto = str(p)
    marca = getattr(p, "marca", None)
    if marca is None or len(marca) != len(texto):
        letras = ["u"] * len(texto)
        for m in VARIABLE_SUELTA.finditer(texto):
            letras[m.start():m.end()] = ["x"] * (m.end() - m.start())
        marca = "".join(letras)
    return texto, marca


# --- Las llaves ---------------------------------------------------------------------------------------------------
def _nodos(t: str, m: str) -> List[tuple]:
    """Los trozos de una palabra como los ve bash: («t», texto, marca), («g», [alternativas]) o («s», valores,
    patrón) para una serie. Solo cuentan las llaves y las comas sin comillas."""
    nodos: List[tuple] = []
    i = inicio = 0
    while i < len(t):
        if t[i] == "{" and m[i] == "u":
            grupo = _grupo(t, m, i)
            if grupo is not None:
                fin, nodo = grupo
                if inicio < i:
                    nodos.append(("t", t[inicio:i], m[inicio:i]))
                nodos.append(nodo)
                i = inicio = fin + 1
                continue
        i += 1
    if inicio < len(t):
        nodos.append(("t", t[inicio:], m[inicio:]))
    return nodos


def _grupo(t: str, m: str, i: int) -> Optional[Tuple[int, tuple]]:
    nivel, comas, j = 0, [], i
    while j < len(t):
        if m[j] == "u":
            if t[j] == "{":
                nivel += 1
            elif t[j] == "}":
                nivel -= 1
                if nivel == 0:
                    break
            elif t[j] == "," and nivel == 1:
                comas.append(j)
        j += 1
    if j >= len(t):
        return None
    if comas:
        cortes = [i] + comas + [j]
        return j, ("g", [_nodos(t[a + 1:b], m[a + 1:b]) for a, b in zip(cortes, cortes[1:])])
    if set(m[i + 1:j]) <= {"u"}:
        serie = _serie(t[i + 1:j])
        if serie is not None:
            return j, serie
    return None


def _serie(cuerpo: str) -> Optional[tuple]:
    """{1..10}, {01..10}, {a..e}, {1..10..2}: («s», valores, patrón); los valores, None si son demasiados (el patrón
    es entonces cualquier número)."""
    s = shell.SERIE.match(cuerpo)
    if not s:
        return None
    paso = abs(int(s.group(5) or 1)) or 1
    if s.group(1) is not None:
        a, b = int(s.group(1)), int(s.group(2))
        if abs(b - a) // paso + 1 > MAX_PALABRAS:
            return ("s", None, r"-?\d+")
        ceros = any(len(x.lstrip("-")) > 1 and x.lstrip("-").startswith("0") for x in (s.group(1), s.group(2)))
        ancho = max(len(s.group(1)), len(s.group(2))) if ceros else 0
        valores = [f"{n:0{ancho}d}" for n in (range(a, b + 1, paso) if a <= b else range(a, b - 1, -paso))]
    else:
        a, b = ord(s.group(3)), ord(s.group(4))
        valores = [chr(n) for n in (range(a, b + 1, paso) if a <= b else range(a, b - 1, -paso))]
    return ("s", valores, "(?:" + "|".join(re.escape(v) for v in valores) + ")")


def _especial(nodo: tuple) -> bool:
    """¿Lleva algo que cambia cómo se lee la ruta (/, =, ~, $…)? Entonces se despliega a mano."""
    if nodo[0] == "t":
        return any(c in ESPECIALES or k == "x" for c, k in zip(nodo[1], nodo[2]))
    if nodo[0] == "s":
        return False
    return any(_especial(n) for alt in nodo[1] for n in alt)


def _patron_nodos(nodos: Sequence[tuple]) -> Tuple[str, bool]:
    """(patrón, ¿con comodines?) de unos trozos que se miran enteros, sin desplegar."""
    partes: List[str] = []
    comodin = False
    for n in nodos:
        if n[0] == "t":
            atomos = list(zip(n[1], n[2]))
            partes.append(_patron_atomos(atomos))
            comodin = comodin or any(k == "u" and c in "*?[" for c, k in atomos)
        elif n[0] == "s":
            partes.append(n[2])
        else:
            alternativas = [_patron_nodos(alt) for alt in n[1]]
            partes.append("(?:" + "|".join(p for p, _ in alternativas) + ")")
            comodin = comodin or any(c for _, c in alternativas)
    return "".join(partes), comodin


def _desplegar(nodos: Sequence[tuple], todo: bool) -> List[List[Atomo]]:
    """Las palabras de unas llaves, en átomos. Con «todo», todas desplegadas; si no, solo las del principio y las que
    llevan algo especial: las demás quedan como un patrón."""
    salida: List[List[Atomo]] = [[]]
    for k, n in enumerate(nodos):
        if n[0] == "t":
            opciones: List[List[Atomo]] = [list(zip(n[1], n[2]))]
        elif n[0] == "s":
            if todo:
                if n[1] is None:
                    raise _Muchas
                opciones = [[(c, "u") for c in v] for v in n[1]]
            else:
                opciones = [[(None, (n[2], False))]]
        elif todo or k == 0 or _especial(n):
            opciones = [p for alt in n[1] for p in _desplegar(alt, todo)]
        else:
            opciones = [[(None, _patron_nodos([n]))]]
        salida = [s + o for s in salida for o in opciones]
        if len(salida) > MAX_PALABRAS:
            raise _Muchas
    return salida


def palabras_de(p: Any) -> List[List[Atomo]]:
    """Las palabras que saca bash de las llaves de «p», en átomos. Primero, todas a mano; si salen demasiadas, las que
    no llevan nada especial se miran como patrones."""
    t, m = marcada(p)
    if "{" not in t:
        return [list(zip(t, m))]
    if len(t) > 16384 and any(c == "{" and k == "u" for c, k in zip(t, m)):
        raise Duda("unas llaves en una palabra demasiado larga")
    nodos = _nodos(t, m)
    try:
        return _desplegar(nodos, True)
    except _Muchas:
        pass
    if (t[:1] == "-" or (t[:1] == "~" and m[:1] == "u" and _llave_antes_de_barra(nodos))
            or any(c == "[" and k == "u" for c, k in zip(t, m))):
        raise Duda("demasiadas palabras en unas llaves")   # sin desplegarlas, no se sabe leer la opción, ~ o [..]
    try:
        return _desplegar(nodos, False)
    except _Muchas:
        raise Duda("demasiadas palabras en unas llaves") from None


def _llave_antes_de_barra(nodos: Sequence[tuple]) -> bool:
    for n in nodos:
        if n[0] != "t":
            return True
        if "/" in n[1]:
            return False
    return False


# --- Los patrones -------------------------------------------------------------------------------------------------
def _patron_atomos(atomos: Sequence[Atomo]) -> str:
    """El patrón (regex) de un nombre: los comodines sin comillas, como bash; lo demás, tal cual."""
    partes: List[str] = []
    i = 0
    while i < len(atomos):
        c, k = atomos[i]
        if c is None:
            partes.append(k[0])
        elif k == "u" and c == "*":
            partes.append(".*")
        elif k == "u" and c == "?":
            partes.append(".")
        elif k == "u" and c == "[":
            fin = _cierre_corchete(atomos, i)
            if fin is not None:
                partes.append(_clase(atomos[i + 1:fin]))
                i = fin + 1
                continue
            partes.append(re.escape(c))
        else:
            partes.append(re.escape(c))
        i += 1
    return "".join(partes)


def _cierre_corchete(atomos: Sequence[Atomo], i: int) -> Optional[int]:
    j = i + 1
    if j < len(atomos) and atomos[j][0] in ("!", "^") and atomos[j][1] == "u":
        j += 1
    if j < len(atomos) and atomos[j][0] == "]":
        j += 1                               # []…] y [!]…]: el primer ] es una letra
    while j < len(atomos):
        c, k = atomos[j]
        if c is None:
            return None
        if c == "]" and k == "u":
            return j
        j += 1
    return None


def _clase(dentro: Sequence[Atomo]) -> str:
    """[abc], [!a-z], [^x]: la clase; con [:alpha:] y compañía, cualquier letra (se mira de más, nunca de menos)."""
    letras = [c for c, _ in dentro]
    if "[" in letras and any(x in "".join(letras) for x in ("[:", "[=", "[.")):
        return "."
    niega = bool(dentro) and dentro[0][0] in ("!", "^") and dentro[0][1] == "u"
    cuerpo = dentro[1:] if niega else dentro
    partes: List[str] = []
    for j, (c, k) in enumerate(cuerpo):
        if c == "-" and k == "u" and 0 < j < len(cuerpo) - 1:
            partes.append("-")
        else:
            partes.append(re.escape(c))
    if not partes:
        return "."
    return "[" + ("^" if niega else "") + "".join(partes) + "]"


def _compilar(patron: str) -> Pattern[str]:
    try:
        return re.compile("(?s:" + patron + r")\Z")
    except re.error:
        return re.compile(r"(?s:.*)\Z")      # un patrón que no se entiende: cualquier nombre


# --- Los trozos de una palabra que pueden ser rutas --------------------------------------------------------------
def candidatas(atomos: List[Atomo]) -> List[Tuple[List[Atomo], bool]]:
    """(átomos, ¿solo si empieza como ruta absoluta?) de cada trozo que puede ser una ruta: la palabra entera, lo de
    detrás de cada «=», «@» o «<», lo de delante o detrás de «:» y «,», y lo que va pegado a una opción corta."""
    salida: List[Tuple[List[Atomo], bool]] = [(atomos, False)]
    for i, (c, _) in enumerate(atomos):
        if c is None:
            continue
        if c in SEPARADORES:
            salida.append((atomos[i + 1:], False))
        elif c in SEPARADORES_ABSOLUTOS:
            salida.append((atomos[i + 1:], True))
            salida.append((atomos[:i], True))
    if len(atomos) > 2 and atomos[0][0] == "-" and atomos[1][0] not in ("-", None):
        k = 1
        while k < len(atomos) and atomos[k][0] is not None and atomos[k][0].isalnum():
            k += 1
            salida.append((atomos[k:], False))   # -fsecrets/key: tras la f; -C./x: tras la C…
    vistas: Set[tuple] = set()
    unicas: List[Tuple[List[Atomo], bool]] = []
    for a, absoluta in salida:
        clave = (tuple(a), absoluta)
        if a and clave not in vistas:
            vistas.add(clave)
            unicas.append((a, absoluta))
    if len(unicas) > MAX_CANDIDATAS:         # un texto largo (python -c '…'): de lo de más, solo lo que es absoluto
        unicas = unicas[:MAX_CANDIDATAS] + [(a, True) for a, _ in unicas[MAX_CANDIDATAS:]]
    return unicas


# --- Por dónde empieza una ruta -----------------------------------------------------------------------------------
def _texto(atomos: Sequence[Atomo]) -> str:
    return "".join(c if c is not None else "\0" for c, _ in atomos)


def inicio(atomos: List[Atomo], ctx: Contexto) -> Tuple[Optional[Set[str]], bool, List[Atomo], bool]:
    """(carpetas de salida, ¿también una que no se sabe?, el resto de la ruta, ¿es absoluta?). Las carpetas, None si
    la ruta es relativa: entonces sale de las bases."""
    texto = _texto(atomos)
    if texto[:5].lower() == "file:":
        resto = atomos[5:]
        if _texto(resto[:2]) == "//":
            fin = _texto(resto).find("/", 2)
            resto = resto[fin:] if fin >= 0 else []
        if "%" in _texto(resto) and all(c is not None for c, _ in resto):
            claro = urllib.parse.unquote(_texto(resto))
            resto = [(c, "u") for c in claro]
        if _texto(resto[:1]) == "/":
            return {"/"}, False, resto, True
        return None, False, resto, False
    if atomos and atomos[0] == ("~", "u"):
        fin = texto.find("/")
        prefijo = texto[1:] if fin < 0 else texto[1:fin]
        resto = [] if fin < 0 else atomos[fin:]
        if "\0" in prefijo:
            raise Duda("unas llaves en la casa (~)")
        if prefijo == "":
            return {ctx.casa}, False, resto, True
        if prefijo == "+":
            return set(ctx.bases), ctx.desconocida, resto, True
        if prefijo == "-":
            return set(ctx.bases), True, resto, True
        otra = os.path.expanduser("~" + prefijo)
        if not otra.startswith("~"):
            return {ctx.real(otra)}, False, resto, True
        return None, False, atomos, False
    for patron, que in ((CASA, "casa"), (AQUI, "aqui"), (ANTES, "antes")):
        m = patron.match(texto)
        if m:
            resto = atomos[m.end():]
            if que == "casa":
                return {ctx.casa}, False, resto, True
            return set(ctx.bases), ctx.desconocida or que == "antes", resto, True
    if texto[:1] == "/":
        return {"/"}, False, atomos, True
    return None, False, atomos, False


# --- El recorrido -------------------------------------------------------------------------------------------------
def componentes(atomos: List[Atomo]) -> List[tuple]:
    """Los nombres de una ruta, sin las barras: («nombre», texto), («patron», regex, ¿comodín?, ¿puede ser «.» o
    «..»?) o («desconocido»,) para uno que sale de una expansión. Un comodín no casa con «.» ni con «..»: en bash, el
    punto del principio de un nombre se escribe (.*, [.]x); «*», «?» y [!a] no lo cogen."""
    salida: List[tuple] = []
    actual: List[Atomo] = []
    for a in atomos + [("/", "u")]:
        if a[0] != "/":
            actual.append(a)
            continue
        if not actual:
            continue
        if any(c is not None and k == "x" for c, k in actual):
            salida.append(("desconocido",))
        elif all(c is not None for c, _ in actual) and not any(k == "u" and c in "*?[" for c, k in actual):
            salida.append(("nombre", "".join(c for c, _ in actual)))
        else:
            comodin = any((c is None and k[1]) or (c is not None and k == "u" and c in "*?[") for c, k in actual)
            c0, k0 = actual[0]
            punto = c0 is None or c0 == "." or (c0 == "[" and k0 == "u")       # .*, [.]*, o unas llaves: puede
            salida.append(("patron", _compilar(_patron_atomos(actual)), comodin, punto))
        actual = []
    return salida


def recorrer(salida: Set[str], desconocida: bool, comps: List[tuple], ctx: Contexto
             ) -> Tuple[Set[Estado], bool, bool, bool]:
    """Sigue una ruta desde las carpetas de «salida» (y desde una que no se sabe, con «desconocida»): (adonde llega,
    ¿también a una carpeta que no se sabe?, ¿llega a ~/secrets?, ¿lee una carpeta de ~/secrets con un comodín?)."""
    estados: Set[Estado] = {(r, 0) for r in salida}
    lista = False
    for comp in comps:
        if comp[0] == "desconocido":
            if any(ctx.en_secrets(r) for r, _ in estados):
                return set(), True, True, lista
            estados, desconocida = set(), True
            continue
        if desconocida and _nombra_secrets(comp, ctx):
            return set(), True, True, lista
        if comp[0] == "patron" and comp[2] and any(ctx.en_secrets(r) for r, _ in estados):
            lista = True
        nuevos: Set[Estado] = set()
        for r, f in estados:
            if PROC_CWD.match(r) and f == 0 and _casa_nombre(comp, "cwd"):
                nuevos |= {(b, 0) for b in ctx.bases}
                desconocida = desconocida or ctx.desconocida
            nuevos |= _paso(r, f, comp, ctx)
            if len(nuevos) > MAX_ESTADOS:
                raise Duda("demasiados caminos")
        estados = nuevos
    return estados, desconocida, any(ctx.en_secrets(r) for r, _ in estados), lista


def _casa_nombre(comp: tuple, nombre: str) -> bool:
    return comp[1] == nombre if comp[0] == "nombre" else bool(comp[1].match(nombre))


def _nombra_secrets(comp: tuple, ctx: Contexto) -> bool:
    return any(_casa_nombre(comp, n) for n in ctx.nombres_secrets)


def _paso(r: str, f: int, comp: tuple, ctx: Contexto) -> Set[Estado]:
    if comp[0] == "nombre":
        n = comp[1]
        if n in ("", "."):
            return {(r, f)}
        if n == "..":
            return {(r, f - 1)} if f else {(os.path.dirname(r) or "/", 0)}
        if f:
            return {(r, f + 1)}
        p = os.path.join(r, n)
        return {(ctx.real(p) if os.path.lexists(p) else p, 0)}
    rx = comp[1]
    salida: Set[Estado] = set()
    if comp[3] and rx.match("."):
        salida.add((r, f))
    if comp[3] and rx.match(".."):
        salida.add((r, f - 1) if f else (os.path.dirname(r) or "/", 0))
    if f:
        salida.add((r, f + 1))
        return salida
    for s in ctx.secrets:                    # el nombre de ~/secrets, aunque no exista
        if os.path.dirname(s) == r and rx.match(os.path.basename(s)):
            salida.add((s, 0))
    if os.path.isdir(r):
        for e in ctx.listar(r):
            if rx.match(e):
                salida.add((ctx.real(os.path.join(r, e)), 0))
    salida.add((r, 1))                       # un nombre que no existe (o el comodín sin nada que case, tal cual)
    return salida


def seguir(atomos: List[Atomo], ctx: Contexto, solo_absoluta: bool = False, hondo: int = 0
           ) -> Optional[Tuple[Set[Estado], bool, bool, bool]]:
    """(adonde llega, ¿por una carpeta que no se sabe?, ¿llega a ~/secrets?, ¿lee ~/secrets con un comodín?) de un
    trozo de palabra, o None si es relativo y solo valía absoluto."""
    salida, desconocida, resto, absoluta = inicio(atomos, ctx)
    if salida is None:
        if solo_absoluta:
            return None
        if ctx.demasiadas:
            raise Duda("demasiadas carpetas en que puede correr la orden")
        salida, desconocida = set(ctx.bases), ctx.desconocida
    if absoluta and _texto(atomos)[:5].lower() == "file:" and hondo == 0 and "{" in _texto(resto):
        estados: Set[Estado] = set()
        llega = lista = False
        for palabra in palabras_de("".join(c for c, _ in resto if c is not None)):   # curl expande sus llaves
            r = seguir(palabra, ctx, solo_absoluta, hondo + 1)
            if r:
                estados |= r[0]
                desconocida, llega, lista = desconocida or r[1], llega or r[2], lista or r[3]
        return estados, desconocida, llega, lista
    return recorrer(salida, desconocida, componentes(resto), ctx)


# --- Las órdenes de una línea --------------------------------------------------------------------------------------
def ordenes(linea: str, ctx: Contexto, hondo: int = 0) -> Iterator[Tuple[List[Any], List[Any]]]:
    """(palabras, orden sin envoltorios) de cada orden simple: también las de dentro de $(…), bash -c, eval, xargs,
    find -exec y env -S. Las palabras: las suyas, las de sus redirecciones y las que salen de partir un env -S."""
    if hondo > shell.PROFUNDIDAD:
        ctx.demasiado_hondo = True
        return
    trozos, entendida = shell.tokens(linea)
    ctx.no_entendida = ctx.no_entendida or not entendida
    for actual, _, otras in shell._simples(trozos):
        if actual and not getattr(actual[0], "citada", False) and str(actual[0]) in BUCLES:
            ctx.bucle = True
        for p in actual + otras:
            for sub in getattr(p, "subs", ()):
                yield from ordenes(sub, ctx, hondo + 1)
        envuelta = shell.sin_envoltorios(actual)
        yield list(actual) + list(otras) + list(envuelta.partidas), envuelta.t
        if envuelta.t:
            yield from _de_dentro(envuelta.t, ctx, hondo)


def _de_dentro(t: List[Any], ctx: Contexto, hondo: int) -> Iterator[Tuple[List[Any], List[Any]]]:
    if t[0] == "git":
        t = shell.git_normal(t)
    sub = shell.subshell(t)
    if sub is not None:
        yield from ordenes(sub, ctx, hondo + 1)
        return
    for interior in shell._interiores(t):
        if hondo + 1 > shell.PROFUNDIDAD:
            ctx.demasiado_hondo = True
            return
        envuelta = shell.sin_envoltorios(interior)
        yield list(interior) + list(envuelta.partidas), envuelta.t
        if envuelta.t:
            yield from _de_dentro(envuelta.t, ctx, hondo + 1)


# --- Las bases: dónde puede correr cada orden ---------------------------------------------------------------------
def _destinos_cd(t: List[Any], ctx: Contexto) -> List[Any]:
    """Adónde va un cd o un pushd (la palabra), o [] si a ninguna carpeta nueva (popd, pushd +1…). cd -, y un cd con
    CDPATH, dejan la carpeta en duda."""
    if t[0] == "popd":
        return []
    args = list(t[1:])
    while args and str(args[0]).startswith("-") and str(args[0]) != "-":
        if str(args.pop(0)) == "--":
            break
    if not args:
        return ["~"] if t[0] == "cd" else []
    destino = args[0]
    texto = str(destino)
    if texto == "-":
        ctx.desconocida = True
        return []
    if t[0] == "pushd" and re.match(r"^[+-]\d+$", texto):
        return []
    if os.environ.get("CDPATH") and not texto.startswith(("/", ".", "~")):
        ctx.desconocida = True
    return [destino]


def _valores_de_carpeta(palabras: List[Any], t: List[Any]) -> List[Tuple[str, str]]:
    """Los valores de las opciones que cambian de carpeta, en cualquier orden: -C y -D (pegadas, agrupadas o en la
    palabra siguiente), --chdir y --directory (también abreviadas) y el C de las letras de tar sin guion (tar cCf)."""
    salida: List[Tuple[str, str]] = []
    marcadas = [marcada(p) for p in palabras]
    for k, (texto, marca) in enumerate(marcadas):
        siguiente = marcadas[k + 1] if k + 1 < len(marcadas) else None
        if texto.startswith("--") and len(texto) > 2:
            nombre, igual, _ = texto.partition("=")
            n = nombre[2:]
            if n and ("chdir".startswith(n) or "directory".startswith(n)):
                if igual:
                    salida.append((texto[len(nombre) + 1:], marca[len(nombre) + 1:]))
                elif siguiente:
                    salida.append(siguiente)
        elif texto.startswith("-") and len(texto) > 1:
            for j in range(1, len(texto)):
                if not texto[j].isalnum():
                    break
                if texto[j] in "CD":
                    if j + 1 < len(texto):
                        salida.append((texto[j + 1:], marca[j + 1:]))
                    elif siguiente:
                        salida.append(siguiente)
    if t and t[0] == "tar" and len(t) > 1 and not str(t[1]).startswith("-"):
        k = 2
        for letra in str(t[1]):
            if letra in shell.TAR_VALOR:
                if letra == "C" and k < len(t):
                    salida.append(marcada(t[k]))
                k += 1
    return salida


def calcular_bases(lista: List[Tuple[List[Any], List[Any]]], ctx: Contexto) -> None:
    """Las carpetas en que pueden correr las órdenes: la de la línea y adonde llevan sus cd y sus -C, unos tras otros
    (cd a && cd b), en cualquier orden: tantas vueltas como cambios de carpeta hay (en un bucle, hasta que no salen
    más). Con demasiadas, una ruta relativa ya no se puede mirar."""
    destinos: List[Any] = []
    for palabras, t in lista:
        if t and t[0] in CD:
            destinos += _destinos_cd(t, ctx)
        destinos += _valores_de_carpeta(palabras, t)
    if not destinos:
        return
    atomos = [a for d in destinos for a in palabras_de(d)]
    for _ in range(MAX_BASES + 1 if ctx.bucle else len(destinos)):
        nuevas: Set[str] = set()
        for a in atomos:
            estados, desconocida, _, _ = seguir(a, ctx)
            nuevas |= {r for r, f in estados if f == 0}
            ctx.desconocida = ctx.desconocida or desconocida
        nuevas -= ctx.bases
        if not nuevas:
            return
        ctx.bases |= nuevas
        if len(ctx.bases) > MAX_BASES:
            ctx.demasiadas = True
            return
    ctx.demasiadas = ctx.bucle


# --- Lo que no es una ruta ------------------------------------------------------------------------------------------
def exentas(t: List[Any]) -> Set[int]:
    """Las palabras (por su id) que la orden no lee como rutas: los argumentos de echo y printf, y el patrón de grep
    y de rg (si no llevan -e ni -f, que lo cambian de sitio, ni rg --files, que no lleva patrón)."""
    if not t:
        return set()
    if t[0] in ECO:
        return {id(w) for w in t[1:]}
    if t[0] in GREP or t[0] == "rg":
        try:
            if t[0] == "rg":
                ops, pos = shell.opciones(t, RG_VALOR, RG_LARGAS, orden="rg")
            else:
                ops, pos = shell.opciones(t, GREP_VALOR, (), orden="grep")
        except shell.OpcionRara:
            return set()
        nombres = {n for n, _ in ops}
        if nombres & {"-e", "--regexp", "-f", "--file", "--files", "--type-list"} or not pos:
            return set()
        return {id(pos[0])}
    return set()


def llega(palabra: Any, exenta: bool, ctx: Contexto) -> bool:
    """¿Lleva «palabra» a ~/secrets, por cualquiera de sus trozos y desde cualquiera de las bases? Si es «exenta» (no
    es una ruta para su orden), solo cuentan lo absoluto y lo que lee ~/secrets con un comodín."""
    for atomos in palabras_de(palabra):
        for trozo, solo_absoluta in candidatas(atomos):
            r = seguir(trozo, ctx, solo_absoluta)
            if r is None:
                continue
            _, _, alcanza, lista = r
            if lista or (alcanza and (not exenta or inicio(trozo, ctx)[3])):
                return True
    return False


def razon(linea: str, base: str) -> Optional[str]:
    """None si ninguna palabra de la línea (corriendo en «base»; «» si no se sabe) llega a ~/secrets; si llega,
    «secrets»; si no se puede saber, por qué."""
    ctx = Contexto(base)
    try:
        lista = list(ordenes(linea, ctx))
        if ctx.demasiado_hondo:
            return "demasiadas órdenes unas dentro de otras"
        if ctx.no_entendida and "secrets" in re.sub(r"[\"'\\\s]", "", linea).lower():
            return "secrets"
        calcular_bases(lista, ctx)
        fuera: Set[int] = set()
        for _, t in lista:
            fuera |= exentas(t)
        for palabras, _ in lista:
            for p in palabras:
                if llega(p, id(p) in fuera, ctx):
                    return "secrets"
    except Duda as e:
        return str(e) or "no se entiende"
    return None
