"""La shell del cortafuegos de agy: parte una línea de bash en órdenes y dice dónde escribiría.

Dos usos:
- «ordenes(linea)»: las órdenes simples de una línea, sin envoltorios (sudo, env, timeout…) y con las de dentro (bash -c,
  eval, trap, $(…), `…`, <(…), xargs, find -exec), para las reglas (reglas.REGLAS). Es una red y no falla nunca: si la
  línea no se entiende (unas comillas sin cerrar), se parte a lo bruto.
- «destinos(linea, base)»: las rutas reales en que escribiría la línea. Sigue los cd por todos los caminos posibles:
  con «a && b», b solo corre si a fue bien; con «;», «||», if, bucles y llaves, cualquiera de las carpetas posibles; lo
  de dentro de ( ), de una tubería y de $(…) no cambia la carpeta de fuera. Lo que no se puede saber sale None: una
  línea que no se entiende, variables, comodines en una carpeta intermedia, llaves, entornos que cambian git o la shell
  (GIT_*, HOME, LD_*, PATH…), sudo, un tar o un zip que no se puede mirar por dentro, la entrada de xargs, sed con «e»…

Además, para que un «git status» aprobado no lance nada: git en un repositorio sin árbol que no es el de la carpeta
(HEAD, objects/ y refs/ en una carpeta cualquiera, con su config) sale None; y un enlace que se crea en la misma línea
(ln -s, cp, mv, rsync, tar, unzip, git checkout…) hace dudosa cualquier otra escritura de la línea por debajo de él.

Sustituye al analizador con shlex del cortafuegos tras la revisión adversarial de agy del 2026-12-05 (hallazgos 1-3,
5-10, 13 y 14). Lo que sigue sin verse: los intérpretes y los scripts (python -c, node -e, bash script.sh, source,
make…) y los envoltorios que no conoce (flock, strace…); a esos los ve el broker del plugin y se los pasa a Claude.
"""

from __future__ import annotations

import fnmatch
import os
import re
import shlex
import stat
import tarfile
import urllib.parse
import zipfile
from typing import Any, Iterator, List, NamedTuple, Optional, Sequence, Tuple

from .largas import LARGAS_DE

REMOTO = "remoto:"            # un destino de scp o rsync en otra máquina
ARBOL = "arbol:"              # la ruta y todo lo de debajo (rm, mv, chmod, find -delete…)
ESPECIALES = re.compile(r"^/dev/(null|stdout|stderr|tty)$|^/(dev/fd|proc/self/fd)/\d+$")
COMODIN = re.compile(r"[*?\[]")
LIMITE = 2000                 # entradas que se miran de un árbol, una carpeta o un archivo de tar o zip
PROFUNDIDAD = 4               # sustituciones y bash -c, unas dentro de otras


def llaves(texto: str) -> bool:
    """¿Puede bash expandir unas llaves aquí ({a,b}, {1..3})? «{}» a secas, no."""
    return "{" in texto and "}" in texto and ("," in texto or ".." in texto)


def bajo(ruta: str, raiz: str) -> bool:
    return ruta == raiz or ruta.startswith(raiz.rstrip("/") + "/")


SERIE = re.compile(r"^(?:(-?\d+)\.\.(-?\d+)|([A-Za-z])\.\.([A-Za-z]))(?:\.\.(-?\d+))?$")


class _Demasiadas(Exception):
    pass


def desplegar_llaves(texto: str, limite: int = 256) -> Optional[List[str]]:
    """Las palabras que saca bash de las llaves de «texto», en su orden: listas ({a,b}), series ({1..3}, {a..e..2}),
    unas dentro de otras y seguidas (x{a,b{c,d}}{1,2}). [texto] si no tiene; None si salen más de «limite». Como en
    bash, «${…}» no se despliega, y unas llaves que no son lista ni serie se quedan como están."""
    if len(texto) > 4096:
        return None
    try:
        return _desplegar(texto, limite, 0)
    except _Demasiadas:
        return None


def _desplegar(texto: str, limite: int, hondo: int) -> List[str]:
    if hondo > 64:
        raise _Demasiadas
    llave = _primeras_llaves(texto, limite)
    if llave is None:
        return [texto]
    ini, fin, partes = llave
    colas = _desplegar(texto[fin + 1:], limite, hondo + 1)
    salida: List[str] = []
    for parte in partes:
        for p in _desplegar(parte, limite, hondo + 1):
            for c in colas:
                salida.append(texto[:ini] + p + c)
                if len(salida) > limite:
                    raise _Demasiadas
    return salida


def _primeras_llaves(texto: str, limite: int) -> Optional[Tuple[int, int, List[str]]]:
    """(dónde abren, dónde cierran, sus partes) de las primeras llaves que bash despliega en «texto», o None."""
    i = 0
    while i < len(texto):
        if texto[i] != "{":
            i += 1
            continue
        if i and texto[i - 1] == "$":                       # ${…} es una variable: hasta su «}», nada
            cierre = texto.find("}", i)
            if cierre < 0:
                return None
            i = cierre + 1
            continue
        nivel, comas, j = 0, [], i
        while j < len(texto):
            if texto[j] == "{":
                nivel += 1
            elif texto[j] == "}":
                nivel -= 1
                if not nivel:
                    break
            elif texto[j] == "," and nivel == 1:
                comas.append(j)
            j += 1
        if j < len(texto):
            if comas:
                cortes = [i] + comas + [j]
                return i, j, [texto[a + 1:b] for a, b in zip(cortes, cortes[1:])]
            serie = _serie(texto[i + 1:j], limite)
            if serie is not None:
                return i, j, serie
        i += 1                                              # sin cerrar, o ni lista ni serie: «{» es una letra
    return None


def _serie(cuerpo: str, limite: int) -> Optional[List[str]]:
    """{1..10}, {01..10} (con ceros, todas igual de anchas), {a..e} y su paso ({1..10..2}), como bash; o None."""
    m = SERIE.match(cuerpo)
    if not m:
        return None
    paso = abs(int(m.group(5) or 1)) or 1
    if m.group(1) is not None:
        a, b = int(m.group(1)), int(m.group(2))
        if abs(b - a) // paso + 1 > limite:
            raise _Demasiadas
        ceros = any(len(x.lstrip("-")) > 1 and x.lstrip("-").startswith("0") for x in (m.group(1), m.group(2)))
        ancho = max(len(m.group(1)), len(m.group(2))) if ceros else 0
        return [f"{n:0{ancho}d}" for n in (range(a, b + 1, paso) if a <= b else range(a, b - 1, -paso))]
    a, b = ord(m.group(3)), ord(m.group(4))
    if abs(b - a) // paso + 1 > limite:
        raise _Demasiadas
    return [chr(n) for n in (range(a, b + 1, paso) if a <= b else range(a, b - 1, -paso))]


# --- El lexer ---------------------------------------------------------------------------------------------------
class Palabra(str):
    """Una palabra de la shell, sin comillas. «subs»: las líneas de sus sustituciones ($(…), `…`, <(…), ${…} y las de
    un heredoc sin comillas), que también se ejecutan; «citada»: si llevaba comillas o barras (entonces no es una
    palabra reservada); «marca»: letra a letra, «u» si iba sin comillas (bash la expande: *, {a,b}, ~), «q» si iba
    entre comillas o tras una barra, y «x» si sale de una expansión ($x, $(…), `…`), o None si no se sabe."""
    subs: List[str]
    citada: bool
    marca: Optional[str]

    def __new__(cls, texto: str, subs: Sequence[str] = (), citada: bool = False,
                marca: Optional[str] = None) -> "Palabra":
        p = super().__new__(cls, texto)
        p.subs = list(subs)
        p.citada = citada
        p.marca = marca if marca is not None and len(marca) == len(texto) else None
        return p


class Operador(str):
    """Un operador sin comillas: ; & && || | |& ( ) las redirecciones y el salto de línea."""


class ErrorShell(ValueError):
    """La línea no se entiende: bash tampoco la ejecutaría, o este analizador no sabe seguirla."""


OPERADORES = sorted(["&&", "||", ";;&", ";;", ";&", "|&", "&>>", "&>", ">>", ">|", ">&", "<<<", "<<-", "<<", "<>",
                     "<&", ";", "&", "|", "(", ")", "<", ">"], key=len, reverse=True)
META = set(" \t\n;&|<>()")
SALIDAS = {">", ">>", ">|", ">&", "&>", "&>>", "<>"}
ENTRADAS = {"<", "<<", "<<-", "<<<", "<&"}
REDIRECCIONES = SALIDAS | ENTRADAS
PIEZAS = re.compile(r"\|\||&&|;;|&>>|&>|>>|>\||>&|<<<|<<-|<<|<>|<&|[;|&()<>\n]")
VARIABLE = re.compile(r"\$([A-Za-z_]\w*|\d|[@*#?$!-])")


def tokens(linea: str) -> Tuple[List[str], bool]:
    """(trozos, entendida): Palabra y Operador. Si no se entiende, se parte a lo bruto y entendida es False."""
    try:
        return _tokens(linea), True
    except (ErrorShell, RecursionError):
        return _a_lo_bruto(linea), False


def _a_lo_bruto(linea: str) -> List[str]:
    trozos: List[str] = []
    for t in re.findall(r"[;&|<>()\n]+|[^\s;&|<>()]+", linea):
        if re.fullmatch(r"[;&|<>()\n]+", t):
            trozos += [Operador(p) for p in PIEZAS.findall(t)]
        else:
            trozos.append(Palabra(re.sub(r"\\(.)", r"\1", t).replace("'", "").replace('"', "")))
    return trozos


def _tokens(s: str) -> List[str]:
    n = len(s)
    trozos: List[str] = []
    heredocs: List[Tuple[str, bool, bool, Palabra]] = []
    delimitador = ""                         # el << o <<- que espera su palabra
    i = 0
    while i < n:
        c = s[i]
        if c == "\n":
            trozos.append(Operador("\n"))
            i += 1
            if heredocs:
                i = _cuerpos(s, i, heredocs)
                heredocs = []
            continue
        if c in " \t":
            i += 1
            continue
        if s.startswith("\\\n", i):
            i += 2
            continue
        if c == "#":                         # un comentario, hasta el final de la línea
            fin = s.find("\n", i)
            i = n if fin < 0 else fin
            continue
        if c in "<>&|;()" and not (c in "<>" and s.startswith("(", i + 1)):
            op = next(o for o in OPERADORES if s.startswith(o, i))
            trozos.append(Operador(op))
            i += len(op)
            delimitador = op if op in ("<<", "<<-") else ""
            continue
        texto, subs, citada, i, marca = _palabra(s, i)
        if not citada and i < n and s[i] in "<>" and (texto.isdigit() or re.fullmatch(r"\{[A-Za-z_]\w*\}", texto)):
            continue                         # 2>x, {fd}>x: el número del descriptor, no una palabra
        p = Palabra(texto, subs, citada, marca)
        if delimitador:
            heredocs.append((texto, citada, delimitador == "<<-", p))
            delimitador = ""
        trozos.append(p)
    return trozos


def _cuerpos(s: str, i: int, heredocs: List[Tuple[str, bool, bool, Palabra]]) -> int:
    """Se salta los cuerpos de los heredocs que empiezan en i. Sin comillas en el delimitador, sus $(…) se ejecutan."""
    n = len(s)
    for fin, citado, tabs, palabra in heredocs:
        while True:
            if i >= n:
                raise ErrorShell("un heredoc sin su línea final")
            j = s.find("\n", i)
            j = n if j < 0 else j
            linea = s[i:j]
            i = min(j + 1, n)
            if (linea.lstrip("\t") if tabs else linea) == fin:
                break
            if not citado:
                palabra.subs.extend(_subs_de(linea))
    return i


def _subs_de(texto: str) -> List[str]:
    """Las sustituciones de un texto que bash expande sin partirlo (un heredoc, lo de dentro de ${…})."""
    subs: List[str] = []
    i, n = 0, len(texto)
    while i < n:
        c = texto[i]
        if c == "\\":
            i += 2
        elif c == "$":
            i, sb = _expansion(texto, i)
            subs += sb
        elif c == "`":
            i, dentro = _invertidas(texto, i)
            subs.append(dentro)
        else:
            i += 1
    return subs


def _palabra(s: str, i: int) -> Tuple[str, List[str], bool, int, str]:
    """(texto, sustituciones, citada, fin, marca) de la palabra que empieza en i. Las expansiones se quedan en el texto
    tal cual ($x, $(…)), para que se vea que no se sabe qué valen; «marca» dice, letra a letra, cómo iba (Palabra)."""
    n = len(s)
    buf: List[str] = []
    marcas: List[str] = []
    subs: List[str] = []
    citada = False

    def poner(texto: str, marca: str) -> None:
        buf.append(texto)
        marcas.append(marca * len(texto))

    if s[i] in "<>":                         # <(…) o >(…): una orden, y su /dev/fd/N como palabra
        fin = _cierre(s, i + 2)
        subs.append(s[i + 2:fin])
        poner("/dev/fd/63", "q")
        i = fin + 1
    while i < n:
        c = s[i]
        if c in META:
            break
        if c == "\\":
            if s.startswith("\\\n", i):
                i += 2
            elif i + 1 < n:
                poner(s[i + 1], "q")
                citada = True
                i += 2
            else:
                i += 1
            continue
        if c == "'":
            fin = s.find("'", i + 1)
            if fin < 0:
                raise ErrorShell("una comilla simple sin cerrar")
            poner(s[i + 1:fin], "q")
            citada = True
            i = fin + 1
            continue
        if c == '"':
            texto, sb, i, marca = _dobles(s, i + 1)
            buf.append(texto)
            marcas.append(marca)
            subs += sb
            citada = True
            continue
        if c == "$":
            if s.startswith("$'", i):        # $'…': se queda tal cual (lleva $: no se sabe qué vale)
                fin = _fin_ansi(s, i + 2)
                poner(s[i:fin], "x")
                citada = True
                i = fin
                continue
            if s.startswith('$"', i):
                texto, sb, i, _ = _dobles(s, i + 2)
                poner("$" + texto, "x")
                subs += sb
                citada = True
                continue
            fin, sb = _expansion(s, i)
            poner(s[i:fin], "x")
            subs += sb
            i = fin
            continue
        if c == "`":
            fin, dentro = _invertidas(s, i)
            poner(s[i:fin], "x")
            subs.append(dentro)
            i = fin
            continue
        poner(c, "u")
        i += 1
    return "".join(buf), subs, citada, i, "".join(marcas)


def _dobles(s: str, i: int) -> Tuple[str, List[str], int, str]:
    """Lo de dentro de unas comillas dobles que empiezan antes de i: (texto, sustituciones, fin tras la comilla,
    marca: «q» cada letra, «x» lo que sale de una expansión)."""
    n = len(s)
    buf: List[str] = []
    marcas: List[str] = []
    subs: List[str] = []
    while i < n:
        c = s[i]
        if c == '"':
            return "".join(buf), subs, i + 1, "".join(marcas)
        if c == "\\":
            if i + 1 < n and s[i + 1] in '$`"\\\n':
                if s[i + 1] != "\n":
                    buf.append(s[i + 1])
                    marcas.append("q")
                i += 2
            else:
                buf.append(c)
                marcas.append("q")
                i += 1
            continue
        if c == "$":
            fin, sb = _expansion(s, i)
            buf.append(s[i:fin])
            marcas.append("x" * (fin - i))
            subs += sb
            i = fin
            continue
        if c == "`":
            fin, dentro = _invertidas(s, i)
            buf.append(s[i:fin])
            marcas.append("x" * (fin - i))
            subs.append(dentro)
            i = fin
            continue
        buf.append(c)
        marcas.append("q")
        i += 1
    raise ErrorShell("unas comillas dobles sin cerrar")


def _fin_ansi(s: str, i: int) -> int:
    while i < len(s):
        if s[i] == "\\":
            i += 2
        elif s[i] == "'":
            return i + 1
        else:
            i += 1
    raise ErrorShell("un $'…' sin cerrar")


def _expansion(s: str, i: int) -> Tuple[int, List[str]]:
    """(fin, sustituciones) de la expansión que empieza en el $ de i."""
    if s.startswith("$(", i):                # también $((…)): su contenido, «(…)», es inofensivo como orden
        fin = _cierre(s, i + 2)
        return fin + 1, [s[i + 2:fin]]
    if s.startswith("${", i):
        fin = _cierre_llave(s, i + 2)
        return fin + 1, _subs_de(s[i + 2:fin])
    if s.startswith("$[", i):
        fin = s.find("]", i)
        if fin < 0:
            raise ErrorShell("un $[ sin cerrar")
        return fin + 1, _subs_de(s[i + 2:fin])
    m = VARIABLE.match(s, i)
    return (m.end(), []) if m else (i + 1, [])


def _saltar_comillas(s: str, i: int) -> Optional[int]:
    """Si en i empieza algo entre comillas o una expansión, dónde acaba; si no, None."""
    c = s[i]
    if c == "\\":
        return i + 2
    if c == "'":
        fin = s.find("'", i + 1)
        if fin < 0:
            raise ErrorShell("una comilla simple sin cerrar")
        return fin + 1
    if c == '"':
        return _dobles(s, i + 1)[2]
    if c == "`":
        return _invertidas(s, i)[0]
    if s.startswith("$(", i):
        return _cierre(s, i + 2) + 1
    if s.startswith("${", i):
        return _cierre_llave(s, i + 2) + 1
    if s.startswith("$'", i):
        return _fin_ansi(s, i + 2)
    return None


def _cierre(s: str, k: int) -> int:
    """El ) que cierra el $( o el ( cuyo contenido empieza en k."""
    n = len(s)
    prof = 1
    i = k
    while i < n:
        salto = _saltar_comillas(s, i)
        if salto is not None:
            i = salto
            continue
        c = s[i]
        if c == "#" and (i == k or s[i - 1] in " \t\n;&|()"):
            fin = s.find("\n", i)
            i = n if fin < 0 else fin
            continue
        if c == "(":
            prof += 1
        elif c == ")":
            prof -= 1
            if prof == 0:
                return i
        i += 1
    raise ErrorShell("un $( sin cerrar")


def _cierre_llave(s: str, k: int) -> int:
    i = k
    while i < len(s):
        salto = _saltar_comillas(s, i)
        if salto is not None:
            i = salto
            continue
        if s[i] == "}":
            return i
        i += 1
    raise ErrorShell("un ${ sin cerrar")


def _invertidas(s: str, i: int) -> Tuple[int, str]:
    """(fin, orden de dentro) de unas comillas invertidas que empiezan en i."""
    j = i + 1
    buf: List[str] = []
    while j < len(s):
        c = s[j]
        if c == "\\" and j + 1 < len(s):
            buf.append(s[j + 1] if s[j + 1] in "$`\\" else c + s[j + 1])
            j += 2
            continue
        if c == "`":
            return j + 1, "".join(buf)
        buf.append(c)
        j += 1
    raise ErrorShell("unas comillas invertidas sin cerrar")


# --- Las órdenes simples, para las reglas ----------------------------------------------------------------------
def _simples(trozos: List[str]) -> Iterator[Tuple[List[str], List[str], List[str]]]:
    """(palabras, destinos de las redirecciones de salida, palabras de todas las redirecciones) de cada orden simple,
    partiendo por los operadores de control."""
    actual: List[str] = []
    redir: List[str] = []
    otras: List[str] = []
    siguiente = ""            # «destino», «duplica» (tras >&, un número o «-» es un descriptor) o «entrada»
    for t in trozos + [Operador(";")]:
        if isinstance(t, Operador):
            if t in SALIDAS:
                siguiente = "duplica" if t == ">&" else "destino"
            elif t in ENTRADAS:
                siguiente = "entrada"
            else:
                siguiente = ""
                if actual or redir or otras:
                    yield actual, redir, otras
                actual, redir, otras = [], [], []
            continue
        if siguiente:
            otras.append(t)
            if siguiente == "destino" or (siguiente == "duplica" and not re.fullmatch(r"\d+-?|-", t)):
                redir.append(t)
            siguiente = ""
            continue
        actual.append(t)


def ordenes(linea: str, hondo: int = 0) -> Iterator[List[str]]:
    """Las órdenes simples de una línea de shell, en palabras y sin envoltorios (git, sin sus opciones globales);
    también las de dentro de $(…), bash -c, eval, trap, xargs y find -exec."""
    trozos, _ = tokens(linea)
    for actual, _, otras in _simples(trozos):
        if hondo < PROFUNDIDAD:
            for p in actual + otras:
                for sub in getattr(p, "subs", ()):
                    yield from ordenes(sub, hondo + 1)
        t = sin_envoltorios(actual).t
        if t:
            yield from _con_las_de_dentro(t, hondo)


def palabras(linea: str, hondo: int = 0) -> Iterator[str]:
    """Todas las palabras de una línea, como las verá la shell: las de cada orden (con sus envoltorios y sus VAR=…),
    las de sus redirecciones, las que salen al quitar los envoltorios (env -S 'cat x' parte su texto) y las de lo
    que corre dentro: $(…), <(…), bash -c, eval, xargs y find -exec."""
    trozos, _ = tokens(linea)
    for actual, _, otras in _simples(trozos):
        for p in actual + otras:
            yield p
            if hondo < PROFUNDIDAD:
                for sub in getattr(p, "subs", ()):
                    yield from palabras(sub, hondo + 1)
        t = sin_envoltorios(actual).t
        if t:
            yield from _nuevas(t, actual)
            if hondo < PROFUNDIDAD:
                yield from _palabras_de_dentro(t, hondo)


def _nuevas(t: Sequence[str], vistas: Sequence[str]) -> Iterator[str]:
    """Las palabras de «t» que no estaban en «vistas»: lo que sale de un envoltorio que parte su texto (C20)."""
    ya = set(vistas)
    return (w for w in t if w not in ya)


def _palabras_de_dentro(t: List[str], hondo: int) -> Iterator[str]:
    if t[0] == "git":
        t = git_normal(t)
    sub = subshell(t)
    if sub is not None:
        yield from palabras(sub, hondo + 1)
        return
    for interior in _interiores(t):
        yield from interior
        it = sin_envoltorios(interior).t
        if it:
            yield from _nuevas(it, interior)
            if hondo + 1 < PROFUNDIDAD:
                yield from _palabras_de_dentro(it, hondo + 1)


def _con_las_de_dentro(t: List[str], hondo: int) -> Iterator[List[str]]:
    if t[0] == "git":
        t = git_normal(t)
    sub = subshell(t)
    if sub is not None and hondo < PROFUNDIDAD:
        yield from ordenes(sub, hondo + 1)
        return
    yield t
    if hondo < PROFUNDIDAD:
        for interior in _interiores(t):
            it = sin_envoltorios(interior).t
            if it:
                yield from _con_las_de_dentro(it, hondo + 1)


# --- Envoltorios, subshells, xargs y find ---------------------------------------------------------------------
# Lo que va delante de la orden de verdad: (letras con valor, --largas con valor en la palabra siguiente).
ENVOLTORIOS = {
    "builtin": ("", ()), "command": ("", ()), "exec": ("a", ()), "nohup": ("", ()), "setsid": ("", ()),
    "time": ("of", ("--output", "--format")),
    "env": ("auCS", ("--argv0", "--unset", "--chdir", "--split-string")),
    "nice": ("n", ("--adjustment",)), "timeout": ("sk", ("--signal", "--kill-after")),
    "stdbuf": ("ioe", ("--input", "--output", "--error")),
    "ionice": ("cnpPu", ("--class", "--classdata", "--pid", "--pgid", "--uid")),
    "sudo": ("ugCDhprtUTR", ("--user", "--group", "--close-from", "--chdir", "--host", "--prompt", "--role", "--type",
                             "--other-user", "--command-timeout", "--chroot")),
    "doas": ("uC", ()),
}
# Todas sus opciones largas, también las que no llevan valor (o lo llevan opcional y pegado, --block-signal[=SEÑAL]):
# GNU acepta cualquier abreviatura que solo encaje con una (env --ignore-env, --uns=X, --split-s='git push'), así que
# se leen por su prefijo único, como las lee el programa. Las builtins de bash (builtin, command, exec) no tienen.
LARGAS = {
    "env": ("--ignore-environment", "--null", "--unset", "--chdir", "--split-string", "--block-signal",
            "--default-signal", "--ignore-signal", "--list-signal-handling", "--debug", "--argv0", "--help", "--version"),
    "time": ("--format", "--portability", "--output", "--append", "--verbose", "--quiet", "--help", "--version"),
    "nice": ("--adjustment", "--help", "--version"),
    "timeout": ("--signal", "--kill-after", "--preserve-status", "--foreground", "--verbose", "--help", "--version"),
    "stdbuf": ("--input", "--output", "--error", "--help", "--version"),
    "nohup": ("--help", "--version"),
    "setsid": ("--ctty", "--fork", "--wait", "--help", "--version"),
    "ionice": ("--class", "--classdata", "--pid", "--pgid", "--uid", "--ignore", "--help", "--version"),
    "sudo": ("--askpass", "--background", "--bell", "--close-from", "--chdir", "--preserve-env", "--edit", "--group",
             "--set-home", "--help", "--host", "--login", "--remove-timestamp", "--reset-timestamp", "--list",
             "--non-interactive", "--preserve-groups", "--prompt", "--chroot", "--role", "--stdin", "--shell", "--type",
             "--command-timeout", "--other-user", "--user", "--version", "--validate"),
}


def larga(nombre: str, opciones: Sequence[str]) -> Optional[str]:
    """La opción larga que es «nombre», entera o por un prefijo que solo encaja con una (como getopt_long), o None."""
    if nombre in opciones:
        return nombre
    encajan = [o for o in opciones if o.startswith(nombre)]
    return encajan[0] if len(encajan) == 1 else None
CAMBIAN_CARPETA = {("env", "-C"), ("env", "--chdir"), ("sudo", "-D"), ("sudo", "--chdir")}
# Las que quitan variables del entorno: env -u NOMBRE quita una; env -i, «env -» y exec -c, todas (TODO_EL_ENTORNO).
# Cuentan como una asignación sin valor, y entorno_seguro dice si se puede (el broker de agy pone en el entorno lo que
# apaga los programas de la configuración de git: quitarlo no es seguro).
QUITAN = {("env", "-u"), ("env", "--unset")}
VACIAN = {("env", "-i"), ("env", "--ignore-environment"), ("exec", "-c")}
TODO_EL_ENTORNO = "*"
ESCRIBEN = {("time", "-o"), ("time", "--output")}
PRIVILEGIO = {"sudo", "doas", "su", "pkexec", "run0"}
RESERVADAS = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until", "!", "{", "}"}
SHELLS = {"bash", "sh", "dash", "zsh", "ksh", "mksh", "ash"}
ASIGNACION = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\+?=")


class Envuelta(NamedTuple):
    t: List[str]                             # la orden de verdad (su nombre, sin la ruta)
    carpeta: Optional[str]                   # a la que la cambian env -C o sudo -D
    asignaciones: List[Tuple[str, str]]      # VAR=valor de delante y de env
    escritos: List[str]                      # lo que escriben los envoltorios (time -o, nohup.out)
    privilegio: bool                         # sudo, doas, su…
    rara: bool = False                       # una opción larga de un envoltorio que no se sabe cuál es
    partidas: Tuple[str, ...] = ()           # las palabras que salen de partir un env -S, todas (también -C x…)


def _partir(texto: str) -> List[str]:
    try:
        return shlex.split(texto)
    except ValueError:
        return ["$" + texto]                 # no se entiende: algo que no se sabe qué es


def sin_envoltorios(palabras: Sequence[str]) -> Envuelta:
    """La orden de verdad, sin VAR=…, palabras reservadas ni envoltorios (sudo, timeout, env -S…)."""
    t = list(palabras)
    carpeta: Optional[str] = None
    asignaciones: List[Tuple[str, str]] = []
    escritos: List[str] = []
    privilegio = False
    rara = False
    partidas: List[str] = []
    while t:
        m = ASIGNACION.match(t[0])
        if m:
            asignaciones.append((m.group(1), t[0][m.end():]))
            t.pop(0)
            continue
        if t[0] in RESERVADAS:
            t.pop(0)
            continue
        primero = os.path.basename(t[0])
        privilegio = privilegio or primero in PRIVILEGIO
        if primero not in ENVOLTORIOS:
            break
        cortas, largas = ENVOLTORIOS[primero]
        t.pop(0)
        while t and t[0].startswith("-") and len(t[0]) > 1:
            op = t.pop(0)
            if op == "--":
                break
            pares: List[Tuple[str, Optional[str]]] = []
            if op.startswith("--"):
                nombre, igual, valor = op.partition("=")
                entera = larga(nombre, LARGAS.get(primero, ()))
                if entera is None:
                    rara = True                  # el programa no la acepta, o no se sabe si se come la palabra siguiente
                else:
                    nombre = entera
                pares.append((nombre, valor if igual else (t.pop(0) if nombre in largas and t else None)))
            else:
                for k, ch in enumerate(op[1:], 1):
                    if ch in cortas:
                        resto = op[k + 1:]
                        pares.append(("-" + ch, resto if resto else (t.pop(0) if t else None)))
                        break
                    pares.append(("-" + ch, None))
            for nombre, valor in pares:
                if (primero, nombre) in VACIAN:
                    asignaciones.append((TODO_EL_ENTORNO, None))
                if valor is None:
                    continue
                if (primero, nombre) in QUITAN:
                    asignaciones.append((valor, None))
                elif (primero, nombre) in CAMBIAN_CARPETA:
                    carpeta = valor if carpeta is None else os.path.join(carpeta, valor)
                elif primero == "env" and nombre in ("-S", "--split-string"):
                    nuevas = _partir(valor)
                    partidas += nuevas
                    t = nuevas + t
                elif (primero, nombre) in ESCRIBEN:
                    escritos.append(valor)
        if primero == "env" and t and t[0] == "-":
            t.pop(0)
            asignaciones.append((TODO_EL_ENTORNO, None))
        elif primero == "timeout" and t:
            t.pop(0)                         # la duración, sea cual sea su forma (10, .5, 1m)
        elif primero == "nohup":
            escritos.append("nohup.out")
    if t:
        t[0] = os.path.basename(t[0])
    return Envuelta(t, carpeta, asignaciones, escritos, privilegio, rara, tuple(partidas))


def subshell(t: List[str]) -> Optional[str]:
    """La línea que ejecuta «bash -c …», «eval …» o «trap … SEÑAL», o None."""
    o = t[0]
    if o in SHELLS:
        con_c = False
        i = 1
        while i < len(t):
            a = t[i]
            if a == "--":
                i += 1
                break
            if a in ("-o", "+o", "-O", "+O", "--rcfile", "--init-file"):
                i += 2
                continue
            if a.startswith("--"):
                i += 1
                continue
            if len(a) > 1 and a[0] in "-+":
                con_c = con_c or (a[0] == "-" and "c" in a[1:])
                i += 1
                continue
            break
        return t[i] if con_c and i < len(t) else None
    if o in ("eval", "trap"):
        args = t[1:]
        if args and args[0] == "--":
            args = args[1:]
        if o == "eval":
            return " ".join(args)
        return args[0] if args and not args[0].startswith("-") else None
    return None


def _shell_lee_la_entrada(t: List[str]) -> bool:
    """¿Es «bash» o «sh -s» sin -c ni script, que ejecuta lo que le llega por la entrada?"""
    i = 1
    while i < len(t):
        a = t[i]
        if a == "--":
            i += 1
            break
        if a in ("-o", "+o", "-O", "+O", "--rcfile", "--init-file"):
            i += 2
            continue
        if len(a) > 1 and a[0] in "-+":
            if a[0] == "-" and not a.startswith("--") and "s" in a[1:]:
                return True
            i += 1
            continue
        break
    return i >= len(t)


XARGS_VALOR = "aEdILnPs"           # letras con valor; -e, -i y -l lo llevan opcional y pegado
XARGS_LARGAS = {"--arg-file", "--delimiter", "--max-args", "--max-procs", "--max-chars", "--process-slot-var"}
XARGS_TODAS = ("--null", "--arg-file", "--delimiter", "--eof", "--replace", "--max-lines", "--max-args", "--interactive",
               "--no-run-if-empty", "--max-chars", "--show-limits", "--verbose", "--exit", "--max-procs", "--open-tty",
               "--process-slot-var", "--help", "--version")


def _xargs_interior(t: List[str]) -> List[str]:
    i = 1
    while i < len(t) and t[i].startswith("-") and t[i] != "-":
        a = t[i]
        i += 1
        if a == "--":
            break
        if a.startswith("--"):
            if "=" not in a and larga(a, XARGS_TODAS) in XARGS_LARGAS:    # --arg lista: --arg-file lista
                i += 1
            continue
        for k, ch in enumerate(a[1:], 1):
            if ch in XARGS_VALOR:
                if not a[k + 1:]:
                    i += 1
                break
            if ch in "eil":
                break
    return t[i:]


def _find_partes(t: List[str]) -> Tuple[List[str], bool, List[str]]:
    """(carpetas de inicio, sigue enlaces, expresión) de un find."""
    i = 1
    sigue = False
    while i < len(t):
        a = t[i]
        if a in ("-H", "-L"):
            sigue = True
            i += 1
        elif a == "-P" or re.fullmatch(r"-O\d*", a):
            i += 1
        elif a == "-D":
            i += 2
        else:
            break
    inicios: List[str] = []
    while i < len(t) and not t[i].startswith("-") and t[i] not in ("(", "!", ")", ","):
        inicios.append(t[i])
        i += 1
    expr = t[i:]
    return inicios or ["."], sigue or "-follow" in expr, expr


def _find_ordenes(expr: List[str]) -> Iterator[Tuple[str, List[str]]]:
    i = 0
    while i < len(expr):
        if expr[i] in ("-exec", "-execdir", "-ok", "-okdir"):
            j = i + 1
            while j < len(expr) and expr[j] not in (";", "+"):
                j += 1
            if j > i + 1:
                yield expr[i], expr[i + 1:j]
            i = j
        i += 1


def _interiores(t: List[str]) -> Iterator[List[str]]:
    """Las órdenes que lanzan xargs y find -exec, con los argumentos que se ven."""
    if t[0] == "xargs":
        interior = _xargs_interior(t)
        if interior:
            yield interior
    elif t[0] == "find":
        for _, interior in _find_ordenes(_find_partes(t)[2]):
            yield interior


# --- Las rutas --------------------------------------------------------------------------------------------------
def _ruta_cruda(ruta: Optional[str], base: str, shell: bool) -> Optional[str]:
    """La ruta absoluta de un argumento, sin resolver enlaces; None si no se puede saber. En la shell, una variable,
    $(…), unas llaves o un comodín en una carpeta intermedia la hacen desconocida."""
    if ruta is None:
        return None
    r = ruta.strip()
    if r[:5].lower() == "file:":
        try:
            u = urllib.parse.urlparse(r)
        except ValueError:                   # file://[ : una URL rota es una ruta que no se sabe (C24)
            return None
        if u.netloc not in ("", "localhost"):
            return None
        r = urllib.parse.unquote(u.path)
    if shell:
        r = re.sub(r"^(\$HOME|\$\{HOME\})(?=/|$)", lambda _m: os.path.expanduser("~"), r)
        if "$" in r or "`" in r or llaves(r):
            return None
        if any(COMODIN.search(parte) for parte in r.split("/")[:-1]):
            return None                      # rm */x: el comodín puede pasar por un enlace
    if r.startswith("~"):
        r = os.path.expanduser(r)
        if r.startswith("~"):
            return None
    if not r or "\0" in r:
        return None
    if not os.path.isabs(r):
        if not base:
            return None
        r = os.path.join(base, r)
    return r


def expandir(ruta: Optional[str], base: str, shell: bool = True) -> Optional[str]:
    """La ruta real de un argumento, con los enlaces resueltos antes de cada «..», como hace el sistema; o None si no
    se puede saber. En la shell, un comodín al final tampoco (para eso, expandir_todas); en las herramientas de
    archivos, $, ` y * son letras como las demás."""
    r = _ruta_cruda(ruta, base, shell)
    if r is None or (shell and COMODIN.search(os.path.basename(r))):
        return None
    if ESPECIALES.match(r):                  # /dev/stdout es un enlace al descriptor del hook: se queda así
        return r
    return os.path.realpath(r)


def expandir_todas(ruta: Optional[str], base: str) -> List[Optional[str]]:
    """Las rutas reales de un argumento de la shell. Con un comodín al final, las que casan hoy (también las ocultas)
    y la literal: bash no lo deja para después."""
    r = _ruta_cruda(ruta, base, True)
    if r is None:
        return [None]
    if ESPECIALES.match(r):
        return [r]
    nombre = os.path.basename(r)
    if not COMODIN.search(nombre):
        return [os.path.realpath(r)]
    padre = os.path.realpath(os.path.dirname(r))
    try:
        hijos = os.listdir(padre)
    except OSError:
        hijos = []
    if len(hijos) > LIMITE:
        return [None]
    casan = [h for h in hijos if fnmatch.fnmatchcase(h, nombre)]
    return [os.path.realpath(os.path.join(padre, h)) for h in casan] + [os.path.join(padre, nombre)]


def _fuentes(ruta: str, base: str) -> Optional[List[str]]:
    """Los orígenes que salen de un argumento (con un comodín al final, los que casan y el literal), o None."""
    if "$" in ruta or "`" in ruta or llaves(ruta):
        return None
    nombre = os.path.basename(ruta.rstrip("/"))
    if not COMODIN.search(nombre):
        return [ruta]
    if any(COMODIN.search(p) for p in ruta.rstrip("/").split("/")[:-1]):
        return None
    padre_crudo = os.path.dirname(ruta.rstrip("/"))
    padre = expandir(padre_crudo or ".", base)
    if padre is None:
        return None
    try:
        hijos = os.listdir(padre)
    except OSError:
        hijos = []
    if len(hijos) > LIMITE:
        return None
    return [os.path.join(padre_crudo, h) for h in hijos if fnmatch.fnmatchcase(h, nombre)] + [ruta]


def es_repositorio(carpeta: str) -> bool:
    """Lo que git toma por un repositorio cuando entra en la carpeta: HEAD, objects/ y refs/."""
    return (os.path.isfile(os.path.join(carpeta, "HEAD")) and os.path.isdir(os.path.join(carpeta, "objects"))
            and os.path.isdir(os.path.join(carpeta, "refs")))


def repositorio_falso(carpeta: str) -> bool:
    """¿Usaría git, entrando en esta carpeta, un repositorio sin árbol (HEAD, objects/, refs/ y su config) antes que el
    .git de la carpeta? Uno así lo puede plantar un tar, un cp -r o un checkout, y su config lanza lo que quiera."""
    d = carpeta
    while True:
        if os.path.lexists(os.path.join(d, ".git")):
            return False
        if es_repositorio(d):
            return True
        padre = os.path.dirname(d)
        if padre == d:
            return False
        d = padre


def _remoto(a: str) -> bool:
    """¿Es un destino de scp o rsync en otra máquina («host:ruta», «user@host:»)?"""
    return bool(re.match(r"^(?:[^/@:\s]+@)?[^/:\s]+:", a)) and not a.startswith(("./", "/"))


def _arbol(fuente: str, destino: str, base: str) -> Optional[List[str]]:
    """Lo que deja una copia recursiva de fuente en destino: destino/<cada ruta de dentro>, o None si es demasiado."""
    real = expandir(fuente, base)
    if real is None:
        return None
    if not os.path.isdir(real):
        return []
    salida: List[str] = []
    for raiz, carpetas, archivos in os.walk(real):
        for nombre in carpetas + archivos:
            salida.append(os.path.join(destino, os.path.relpath(os.path.join(raiz, nombre), real)))
            if len(salida) > LIMITE:
                return None
    return salida


# --- Lo que escribe cada orden ----------------------------------------------------------------------------------
class OpcionRara(ValueError):
    """Una --opción abreviada que encaja con varias: el programa no la acepta, y no se sabe qué quería hacer."""


def entera(nombre: str, orden: str) -> str:
    """La --opción «nombre» de «orden» (o «git <sub>») como la lee el programa: entera, o por un prefijo que solo
    encaja con una (getopt_long, argp y parse-options lo aceptan: --target-dir es --target-directory). Una que no es de
    la orden se queda como está; una que encaja con varias lanza OpcionRara."""
    datos = LARGAS_DE.get(orden)
    if datos is None or nombre in datos[0]:
        return nombre
    encajan = [o for o in datos[0] if o.startswith(nombre)]
    if len(encajan) > 1:
        raise OpcionRara(f"{orden} {nombre}: ¿{', '.join(encajan[:4])}…?")
    return encajan[0] if encajan else nombre


def opciones(t: Sequence[str], cortas: str = "", largas: Tuple[str, ...] = (), orden: Optional[str] = None
             ) -> Tuple[List[Tuple[str, Optional[str]]], List[str]]:
    """(opciones [(nombre, valor)], posicionales) de una orden. «cortas»: las letras que llevan valor (pegado o en
    la palabra siguiente); «largas»: las --opciones que lo llevan en la palabra siguiente (con «=», siempre).
    «orden» (por defecto, t[0]; «git <sub>» en git): si se saben sus --largas (LARGAS_DE), cada una sale entera,
    aunque venga abreviada, y lleva valor si la orden lo exige."""
    orden = orden or (t[0] if t else "")
    datos = LARGAS_DE.get(orden)
    con_valor = set(largas) | (datos[1] if datos else set())
    ops: List[Tuple[str, Optional[str]]] = []
    pos: List[str] = []
    i, fin = 1, False
    while i < len(t):
        a = t[i]
        i += 1
        if fin or a == "-" or not a.startswith("-"):
            pos.append(a)
        elif a == "--":
            fin = True
        elif a.startswith("--"):
            nombre, igual, valor = a.partition("=")
            nombre = entera(nombre, orden)
            if igual:
                ops.append((nombre, valor))
            elif nombre in con_valor:
                ops.append((nombre, t[i] if i < len(t) else None))
                i += 1
            else:
                ops.append((nombre, None))
        else:
            for j, c in enumerate(a[1:], 1):
                if c in cortas:
                    resto = a[j + 1:]
                    if resto:
                        ops.append(("-" + c, resto))
                    else:
                        ops.append(("-" + c, t[i] if i < len(t) else None))
                        i += 1
                    break
                ops.append(("-" + c, None))
    return ops, pos


# Las órdenes que escriben, y sus opciones con valor: (letras cortas, --largas sin «=»).
OPCIONES = {
    "rm": ("", ()), "rmdir": ("", ()), "unlink": ("", ()), "tee": ("", ()), "link": ("", ()),
    "mkfifo": ("m", ("--mode",)), "mknod": ("m", ("--mode",)), "mkdir": ("m", ("--mode",)),
    "touch": ("drt", ("--date", "--reference")), "truncate": ("sr", ("--size", "--reference")),
    "fallocate": ("lo", ("--length", "--offset")), "shred": ("ns", ("--iterations", "--size", "--random-source")),
    "chmod": ("", ("--reference",)), "chown": ("", ("--reference", "--from")), "chgrp": ("", ("--reference",)),
    "mv": ("St", ("--suffix", "--target-directory")), "cp": ("St", ("--suffix", "--target-directory")),
    "ln": ("St", ("--suffix", "--target-directory")),
    "install": ("mogSt", ("--mode", "--owner", "--group", "--suffix", "--target-directory", "--strip-program")),
    "rsync": ("efTBM", ("--rsh", "--filter", "--exclude", "--include", "--temp-dir", "--block-size", "--chmod",
                        "--chown", "--rsync-path", "--port", "--password-file", "--exclude-from", "--include-from",
                        "--files-from", "--partial-dir", "--log-file", "--backup-dir", "--compare-dest", "--copy-dest",
                        "--link-dest", "--remote-option", "--info", "--debug", "--out-format", "--max-size",
                        "--min-size", "--timeout", "--contimeout", "--bwlimit", "--iconv", "--suffix",
                        "--modify-window", "--write-batch", "--only-write-batch", "--read-batch", "--usermap",
                        "--groupmap", "--log-file-format", "--outbuf", "--max-alloc", "--checksum-choice",
                        "--compress-choice", "--compress-level", "--skip-compress", "--sockopts", "--address",
                        "--protocol", "--early-input", "--stop-after", "--stop-at")),
    "scp": ("cFiJloPSDX", ()),
}
BORRAN = {"rm", "rmdir", "unlink", "chmod", "chown", "chgrp", "shred"}     # sobre lo que hay debajo, también
TODOS = {"tee", "mkfifo", "mknod", "mkdir", "touch", "truncate", "fallocate"}
COMPRIMEN = {"gzip", "gunzip", "bzip2", "bunzip2", "xz", "unxz", "lzma", "unlzma", "zstd", "unzstd", "zstdmt"}
ZSTD = {"zstd", "unzstd", "zstdmt"}
# zstd lleva el valor de estas en la palabra siguiente o tras «=»; las dos primeras dejan cada archivo en otra carpeta,
# --trace escribe un registro y --filelist lee de una lista los archivos que toca.
ZSTD_LARGAS = ("--output-dir-flat", "--output-dir-mirror", "--trace", "--filelist", "--patch-from")
AWK = {"awk", "gawk", "mawk", "nawk"}
# Las que escriben donde no se puede ver (editores, patch, archivos que se extraen a ciegas…): en un encargo, no.
INCIERTOS = {"ed", "ex", "vi", "vim", "nvim", "view", "emacs", "nano", "patch", "busybox", "toybox", "chroot"} | PRIVILEGIO
ESCRITORES = (set(OPCIONES) | COMPRIMEN | AWK | INCIERTOS | SHELLS
              | {"dd", "eval", "trap", "sed", "perl", "curl", "wget", "sort", "uniq", "tar", "unzip", "find", "mktemp",
                 "git", "zip", "cpio", "split", "csplit", "sponge"})
# Lo que se deja lanzar a xargs: lo que lee y no escribe nada.
XARGS_LECTURA = {"grep", "egrep", "fgrep", "cat", "head", "tail", "wc", "ls", "stat", "file", "sha1sum", "sha256sum",
                 "sha512sum", "md5sum", "echo", "printf", "basename", "dirname", "realpath", "readlink", "test", "[",
                 "true", "false", "du", "diff", "cmp"}
# Las que pueden dejar un enlace simbólico donde escriben (y con él, otra orden de la línea escribiría fuera).
CREAN_ENLACES = {"ln", "cp", "mv", "rsync", "scp", "tar", "unzip", "cpio"}
GIT_ENLAZA = {"checkout", "switch", "restore", "reset", "merge", "pull", "rebase", "cherry-pick", "revert", "stash",
              "apply", "am", "clone", "worktree", "read-tree", "checkout-index", "submodule", "sparse-checkout",
              "bisect"}


def escritos(t: List[str], base: str) -> List[Optional[str]]:
    """Dónde escribiría una orden (ya sin envoltorios): rutas tal cual (sin expandir; «.» es su carpeta), «remoto:…»,
    «arbol:…» (la ruta y lo de debajo), o None si no se puede saber (también con una --opción que encaja con
    varias)."""
    try:
        return _escritos(t, base)
    except OpcionRara:
        return [None]


def _escritos(t: List[str], base: str) -> List[Optional[str]]:
    o = t[0]
    if o in INCIERTOS:
        return [None]
    if o in OPCIONES:
        ops, pos = opciones(t, *OPCIONES[o])
        if o in BORRAN:
            return [ARBOL + p for p in pos]
        if o in TODOS:
            return list(pos)
        return _copia(o, ops, pos, base)
    if o == "sed":
        return _sed(t)
    if o == "perl":
        return _perl(t)
    if o == "dd":
        return [a[3:] for a in t[1:] if a.startswith("of=")]
    if o == "curl":
        return _curl(t)
    if o == "wget":
        return _wget(t)
    if o == "sort":
        ops, _ = opciones(t, "kotST", ("--output", "--key", "--field-separator", "--temporary-directory",
                                        "--buffer-size", "--parallel", "--files0-from", "--batch-size",
                                        "--compress-program", "--random-source", "--sort"))
        if any(n == "--compress-program" for n, _ in ops):
            return [None]                    # lanza un programa
        return ([v for n, v in ops if n in ("-o", "--output")]
                + [os.path.join(v, "sortXXXXXX") if v else None for n, v in ops
                   if n in ("-T", "--temporary-directory")])
    if o == "uniq":
        _, pos = opciones(t, "fsw", ("--skip-fields", "--skip-chars", "--check-chars"))
        return list(pos[1:2])
    if o == "tar":
        return _tar(t, base)
    if o == "unzip":
        return _unzip(t, base)
    if o in COMPRIMEN:
        return _comprime(o, t)
    if o == "find":
        inicios, sigue, expr = _find_partes(t)
        archivos: List[Optional[str]] = [expr[k + 1] for k, a in enumerate(expr[:-1])
                                         if a in ("-fprint", "-fprint0", "-fprintf", "-fls")]
        if "-delete" in expr:
            archivos += [None] if sigue else [ARBOL + x for x in inicios]
        return archivos
    if o == "mktemp":
        return _mktemp(t)
    if o == "git":
        return escritos_git(t, base)
    if o in AWK:
        return _awk(t)
    if o == "zip":
        return _zip(t)
    if o == "cpio":
        ops, _ = opciones(t, "FOIEHMR", ("--file", "--format", "--pattern-file", "--message", "--owner",
                                          "--rsh-command"))
        nombres = {n for n, _ in ops}
        if nombres & {"-i", "--extract", "-p", "--pass-through", "--rsh-command"}:
            return [None]                    # extrae o copia a ciegas, o lanza un programa
        return [v for n, v in ops if n in ("-F", "-O", "--file")]
    if o == "split":
        ops, pos = opciones(t, "abClnt", ("--suffix-length", "--bytes", "--line-bytes", "--lines", "--number",
                                           "--separator", "--additional-suffix"))
        if any(n == "--filter" for n, _ in ops):
            return [None]
        return [(pos[1] if len(pos) > 1 else "x") + "*"]
    if o == "csplit":
        ops, _ = opciones(t, "bfn", ("--suffix-format", "--prefix", "--digits"))
        return [next((v for n, v in ops if n in ("-f", "--prefix")), "xx") + "*"]
    if o == "sponge":
        return list(opciones(t)[1])
    return []


def _comprime(o: str, t: List[str]) -> List[Optional[str]]:
    """gzip, xz, bzip2, zstd y compañía: el archivo que dejan junto a cada uno (o en la carpeta de --output-dir-*), lo
    de -o y el registro de --trace. zstd lee sus números pegados (-T4, -M…): -T no se come la palabra siguiente; y -c
    no le quita su -o. Descomprimiendo, el nombre pierde la .zst."""
    es_zstd = o in ZSTD
    if es_zstd:
        ops, pos = opciones(t, "oD", ZSTD_LARGAS)
    else:
        ops, pos = opciones(t, "SoTMb", ("--suffix", "--output", "--threads", "--memlimit"))
    nombres = {n for n, _ in ops}
    if nombres & {"--filelist", "--files", "--files0"}:
        return [None]                        # los archivos, de una lista: no se sabe cuáles
    registro: List[Optional[str]] = [v for n, v in ops if n == "--trace"]
    salidas: List[Optional[str]] = [v for n, v in ops if n in ("-o", "--output")]
    if nombres & {"-c", "--stdout", "--to-stdout", "-t", "--test", "-l", "--list"}:
        return salidas + registro
    carpetas = [(n, v) for n, v in ops if n in ("--output-dir-flat", "--output-dir-mirror")]
    if not carpetas:
        return list(pos) + salidas + registro
    descomprime = o == "unzstd" or bool(nombres & {"-d", "--decompress", "--uncompress"})
    salida: List[Optional[str]] = salidas + registro
    if nombres & {"--rm"}:
        salida += list(pos)
    for n, v in carpetas:
        if not v or (n == "--output-dir-mirror" and any(".." in p.split("/") for p in pos)):
            return [None]
        for p in pos or ["zstd"]:
            nombre = os.path.basename(p)
            nombres_salida = ([re.sub(r"\.(zst|zstd|tzst)$", "", nombre), nombre] if descomprime
                              else [nombre + ".zst"])
            sitio = v if n == "--output-dir-flat" else os.path.join(v, os.path.dirname(p.lstrip("/")))
            salida += [os.path.join(sitio, x) for x in dict.fromkeys(nombres_salida)]
    return salida


def _copia(o: str, ops: List[Tuple[str, Optional[str]]], pos: List[str], base: str) -> List[Optional[str]]:
    """cp, mv, ln, link, install, rsync y scp: el destino, y si es una carpeta, carpeta/<nombre de cada origen>; en una
    copia recursiva, también lo de dentro de cada origen tal como quedará."""
    nombres = {n for n, _ in ops}
    if (o == "rsync" and nombres & {"-e", "--rsh"}) or (o == "install" and "--strip-program" in nombres):
        return [None]                        # lanza un programa
    recursivo = ((o in ("cp", "scp") and bool(nombres & {"-r", "-R", "--recursive", "-a", "--archive"}))
                 or (o == "rsync" and bool(nombres & {"-r", "--recursive", "-a", "--archive"})))
    carpeta_t = [v for n, v in ops if n in ("-t", "--target-directory")] if o in ("cp", "mv", "ln", "install") else []
    if o == "install" and nombres & {"-d", "--directory"}:
        return list(pos) + carpeta_t
    if carpeta_t:
        if None in carpeta_t:
            return [None]
        carpeta, origenes, es_carpeta = carpeta_t[-1], list(pos), True
    elif o == "ln" and len(pos) == 1:
        carpeta, origenes, es_carpeta = ".", list(pos), True
    elif len(pos) < 2:
        return []
    else:
        carpeta, origenes = pos[-1], list(pos[:-1])
        if o in ("rsync", "scp") and _remoto(carpeta):
            return [REMOTO + carpeta]
        if o != "rsync" and nombres & {"-T", "--no-target-directory"}:
            es_carpeta = False
        else:
            real = None if (carpeta.endswith("/") or len(origenes) > 1) else expandir(carpeta, base)
            es_carpeta = carpeta.endswith("/") or len(origenes) > 1 or bool(real and os.path.isdir(real))
    salida: List[Optional[str]] = []
    duro = (o == "link" or (o == "ln" and not nombres & {"-s", "--symbolic"})
            or (o == "cp" and bool(nombres & {"-l", "--link"})))
    if duro:                 # un enlace duro deja escribir en el archivo de origen: también tiene que estar dentro
        salida += origenes
    if o == "mv":            # mv quita los orígenes de donde estaban, con lo que tengan dentro
        salida += [ARBOL + s for s in origenes]
    for s in origenes:
        remoto = o in ("rsync", "scp") and _remoto(s)
        contenido = (o == "rsync" and s.endswith("/")) or (o == "cp" and (s == "." or s.endswith("/.")))
        if not es_carpeta or contenido:
            pares = [(s, carpeta)]
        elif remoto:
            pares = [(s, os.path.join(carpeta, os.path.basename(s.split(":", 1)[1].rstrip("/")) or "x"))]
        else:
            fuentes = _fuentes(s, base)
            if fuentes is None:
                return [None]
            pares = [(f, os.path.join(carpeta, os.path.basename(f.rstrip("/")))) for f in fuentes]
        for fuente, destino in pares:
            salida.append(destino)
            if recursivo or contenido:
                if remoto:
                    return [None]            # lo de dentro viene de otra máquina: no se ve
                dentro = _arbol(fuente, destino, base)
                if dentro is None:
                    return [None]
                salida += dentro
    if o == "rsync":
        for n, v in ops:
            if n in ("--log-file", "--backup-dir"):
                salida.append(v)
            elif n in ("--write-batch", "--only-write-batch"):
                salida += [v, None if v is None else v + ".sh"]
            elif n in ("-T", "--temp-dir", "--partial-dir"):
                salida.append(None if v is None else os.path.join(v, "rsync-tmp"))
            elif n.startswith("--delete") or n == "--remove-source-files":
                salida += [ARBOL + carpeta] if n.startswith("--delete") else list(origenes)
    return salida


def _sed(t: List[str]) -> List[Optional[str]]:
    """sed: los archivos de -i (y sus copias), y los de los comandos w/W y del s///w. Con e, o un programa en un
    archivo (-f), no se sabe."""
    programas: List[str] = []
    archivos: List[str] = []
    en_sitio = False
    sufijo = ""
    i, fin = 1, False
    while i < len(t):
        a = t[i]
        i += 1
        if fin or a == "-" or not a.startswith("-"):
            archivos.append(a)
            continue
        if a == "--":
            fin = True
            continue
        if a.startswith("--"):
            nombre, igual, valor = a.partition("=")
            nombre = entera(nombre, "sed")
            if nombre == "--expression":
                if not igual:
                    valor = t[i] if i < len(t) else ""
                    i += 1
                programas.append(valor)
            elif nombre == "--file":
                return [None]
            elif nombre == "--in-place":
                en_sitio, sufijo = True, valor
            elif nombre == "--line-length" and not igual:
                i += 1
            continue
        letras = a[1:]
        for k, ch in enumerate(letras):
            if ch == "i":                    # -i[SUFIJO]: lo que sigue pegado es el sufijo (sed -ie → sufijo «e»)
                en_sitio, sufijo = True, letras[k + 1:]
                break
            if ch in "efl":
                resto = letras[k + 1:]
                valor = resto if resto else (t[i] if i < len(t) else "")
                if not resto:
                    i += 1
                if ch == "f":
                    return [None]
                if ch == "e":
                    programas.append(valor)
                break
    if not programas:
        if not archivos:
            return []
        programas.append(archivos.pop(0))
    escribe = _sed_programa("\n".join(programas))
    if escribe is None:
        return [None]
    salida: List[Optional[str]] = list(escribe)
    if en_sitio:
        salida += archivos
        for f in archivos:
            if sufijo:
                copia = sufijo.replace("*", os.path.basename(f)) if "*" in sufijo else f + sufijo
                if "*" in sufijo and "/" not in copia:
                    copia = os.path.join(os.path.dirname(f), copia)
                salida.append(copia)
    return salida


def _sed_programa(p: str) -> Optional[List[str]]:
    """Los archivos en que escribe un programa de sed ([] si ninguno), o None si ejecuta algo o no se entiende."""
    n = len(p)
    salidas: List[str] = []

    def fin_de_linea(j: int) -> int:
        k = p.find("\n", j)
        return n if k < 0 else k

    def hasta(j: int, d: str) -> int:
        while j < n:
            if p[j] == "\\":
                j += 2
                continue
            if p[j] == d:
                return j + 1
            if p[j] == "\n":
                break
            j += 1
        raise ErrorShell("sed sin cerrar")

    def direccion(j: int) -> int:
        if j < n and p[j].isdigit():
            while j < n and p[j].isdigit():
                j += 1
            if j < n and p[j] == "~":
                j += 1
                while j < n and p[j].isdigit():
                    j += 1
        elif j < n and p[j] == "$":
            j += 1
        elif j < n and p[j] == "/":
            j = hasta(j + 1, "/")
            while j < n and p[j] in "IM":
                j += 1
        elif j + 1 < n and p[j] == "\\":
            j = hasta(j + 2, p[j + 1])
            while j < n and p[j] in "IM":
                j += 1
        return j

    try:
        i = 0
        while i < n:
            if p[i] in " \t\n;":
                i += 1
                continue
            if p[i] == "#":
                i = fin_de_linea(i)
                continue
            i = direccion(i)
            if i < n and p[i] == ",":
                i += 1
                while i < n and p[i] in " \t":
                    i += 1
                if i < n and p[i] in "+~":
                    i += 1
                    while i < n and p[i].isdigit():
                        i += 1
                else:
                    i = direccion(i)
            while i < n and p[i] in " \t!":
                i += 1
            if i >= n:
                return None
            c = p[i]
            i += 1
            if c in "{}=dDgGhHnNpPxzF":
                continue
            if c in "lLqQ":
                while i < n and p[i] in " \t0123456789":
                    i += 1
                continue
            if c in "btT:v":
                while i < n and p[i] not in ";\n":
                    i += 1
                continue
            if c in "aicrR":                 # texto o un archivo que se lee: hasta el final de la línea
                while i < n and p[i] != "\n":
                    i += 2 if p[i] == "\\" else 1
                continue
            if c in "wW":
                j = fin_de_linea(i)
                salidas.append(p[i:j].strip())
                i = j
                continue
            if c == "e":
                return None
            if c in "sy":
                if i >= n or p[i] in "\\\n":
                    return None
                d = p[i]
                i = hasta(hasta(i + 1, d), d)
                if c == "y":
                    continue
                while i < n and p[i] not in ";\n}":
                    f = p[i]
                    if f == "w":
                        j = fin_de_linea(i)
                        salidas.append(p[i + 1:j].strip())
                        i = j
                        break
                    if f == "e" or f not in "gpiImM0123456789 \t":
                        return None
                    i += 1
                continue
            return None
    except ErrorShell:
        return None
    return salidas


def _perl(t: List[str]) -> List[Optional[str]]:
    """perl -i: los archivos y sus copias (-i.bak). Lo demás que haga el programa no se ve: es un intérprete."""
    sufijo = None
    for a in t[1:]:
        if not a.startswith("-") or a.startswith("--") or a == "-":
            continue
        letras = a[1:]
        k = 0
        while k < len(letras):
            ch = letras[k]
            if ch == "i":                    # -i[EXT]: lo que sigue pegado es la extensión (perl -pie → «e»)
                sufijo = letras[k + 1:]
                break
            if ch in "eEIMmxCdDF":           # llevan valor: lo que sigue es suyo
                break
            k += 1
            if ch in "l0":
                while k < len(letras) and letras[k].isdigit():
                    k += 1
        if sufijo is not None:
            break
    if sufijo is None:
        return []
    ops, pos = opciones(t, "eEIMm")
    programa = {"-e", "-E"} & {n for n, _ in ops}
    archivos = list(pos) if programa else list(pos[1:])     # sin -e, la primera es el programa, no un archivo
    salida: List[Optional[str]] = list(archivos)
    if sufijo:
        salida += [sufijo.replace("*", os.path.basename(f)) if "*" in sufijo else f + sufijo for f in archivos]
    return salida


CURL_VALOR = "AbcCdDeEFHKmoPQrtTuUwxXyYz"
CURL_LARGAS = ("--output", "--dump-header", "--cookie-jar", "--trace", "--trace-ascii", "--stderr", "--etag-save",
               "--output-dir", "--hsts", "--alt-svc", "--data", "--data-raw", "--data-binary", "--data-urlencode",
               "--json", "--header", "--request", "--user", "--user-agent", "--referer", "--cookie", "--form",
               "--upload-file", "--config", "--max-time", "--write-out", "--proxy", "--range", "--url",
               "--connect-timeout", "--retry", "--cacert", "--cert", "--key", "--resolve", "--libcurl", "--variable",
               "--url-query", "--etag-compare", "--netrc-file", "--form-string")


def _curl(t: List[str]) -> List[Optional[str]]:
    ops, pos = opciones(t, CURL_VALOR, CURL_LARGAS)
    nombres = {n for n, _ in ops}
    if nombres & {"-K", "--config", "-J", "--remote-header-name"}:
        return [None]                        # un archivo de opciones, o el nombre lo pone el servidor
    if any(n in ("-w", "--write-out") and v and "%output{" in v for n, v in ops):
        return [None]
    carpeta = next((v for n, v in reversed(ops) if n == "--output-dir"), None)

    def en_carpeta(v: str) -> str:
        return v if carpeta is None or os.path.isabs(v) or v.startswith("~") else os.path.join(carpeta, v)

    archivos: List[Optional[str]] = []
    for n, v in ops:
        if n in ("-o", "--output"):
            if v is None or "#" in v:
                return [None]                # «-o x_#1»: un nombre por cada URL del patrón
            if v != "-":
                archivos.append(en_carpeta(v))
        elif n in ("-D", "--dump-header", "-c", "--cookie-jar", "--trace", "--trace-ascii", "--stderr",
                   "--etag-save", "--hsts", "--alt-svc", "--libcurl") and v != "-":
            archivos.append(v)
    urls = list(pos) + [v for n, v in ops if n == "--url" and v]
    if nombres & {"-T", "--upload-file"} and any(u[:5].lower() == "file:" for u in urls):
        return [None]                        # curl -T a file:///ruta escribe en el disco
    if nombres & {"-O", "--remote-name", "--remote-name-all"}:
        for u in urls:
            if re.search(r"[\[\]{}]", u):
                return [None]
            nombre = os.path.basename(urllib.parse.urlparse(u).path)
            if nombre:
                archivos.append(en_carpeta(nombre))
    return archivos


WGET_VALOR = "aBeiloOPQtTUwADIRX"
WGET_LARGAS = ("--output-document", "--output-file", "--append-output", "--directory-prefix", "--save-cookies",
               "--execute", "--input-file", "--base", "--tries", "--timeout", "--user-agent", "--wait", "--quota",
               "--level", "--domains", "--accept", "--reject", "--include-directories", "--exclude-directories",
               "--load-cookies", "--header", "--post-data", "--post-file", "--user", "--password", "--warc-file",
               "--warc-tempdir", "--config", "--rejected-log", "--default-page", "--hsts-file", "--use-askpass")


def _wget(t: List[str]) -> List[Optional[str]]:
    ops, pos = opciones(t, WGET_VALOR, WGET_LARGAS)
    nombres = {n for n, _ in ops}
    if nombres & {"--config", "-e", "--execute", "-r", "--recursive", "-m", "--mirror", "-p", "--page-requisites",
                  "--content-disposition", "--trust-server-names", "-i", "--input-file", "-x", "--force-directories",
                  "--protocol-directories", "--use-askpass"}:
        return [None]                        # el archivo de opciones, un programa que lanza (--use-askpass=ORDEN, que
                                             # se come la palabra siguiente), o nombres y carpetas que pone el servidor
    archivos: List[Optional[str]] = [v for n, v in ops if v != "-" and n in (
        "-O", "--output-document", "-o", "--output-file", "-a", "--append-output", "--save-cookies",
        "--rejected-log", "--hsts-file")]
    archivos += [v + "*" if v else None for n, v in ops if n == "--warc-file"]
    archivos += [os.path.join(v, "warcXXXXXX") if v else None for n, v in ops if n == "--warc-tempdir"]
    if not nombres & {"-O", "--output-document", "--spider"}:
        carpeta = next((v for n, v in reversed(ops) if n in ("-P", "--directory-prefix")), ".")
        pagina = next((v for n, v in reversed(ops) if n == "--default-page"), "index.html")
        for u in pos:
            nombre = os.path.basename(urllib.parse.urlparse(u).path) or pagina
            archivos.append(None if carpeta is None else os.path.join(carpeta, nombre + "*"))   # x, x.1, x.2…
    return archivos


TAR_VALOR = "bCfFgHIKLNTVX"
TAR_LARGAS = ("--file", "--directory", "--files-from", "--exclude-from", "--label", "--newer", "--after-date",
              "--use-compress-program", "--blocking-factor", "--listed-incremental", "--format", "--owner", "--group",
              "--mode", "--transform", "--xform", "--exclude", "--strip-components", "--to-command", "--info-script",
              "--new-volume-script", "--checkpoint-action", "--index-file", "--volno-file", "--rsh-command",
              "--rmt-command", "--one-top-level")
TAR_PELIGRO = {"--checkpoint-action", "--to-command", "-F", "--info-script", "--new-volume-script", "-I",
               "--use-compress-program", "--rsh-command", "--rmt-command", "--transform", "--xform",
               "--one-top-level"}


def _tar(t: List[str], base: str) -> List[Optional[str]]:
    args = list(t[1:])
    if args and not args[0].startswith("-"):  # tar cfz x.tgz . → -c -f x.tgz -z .: cada letra con valor, por orden
        letras, resto = args[0], args[1:]
        nuevo: List[str] = []
        for ch in letras:
            if ch in TAR_VALOR:
                if not resto:
                    return [None]
                nuevo += ["-" + ch, resto.pop(0)]
            else:
                nuevo.append("-" + ch)
        args = nuevo + resto
    ops, pos = opciones(["tar"] + args, TAR_VALOR, TAR_LARGAS)
    nombres = {n for n, _ in ops}
    if nombres & TAR_PELIGRO:
        return [None]                        # lanzan programas o cambian los nombres
    salidas: List[Optional[str]] = [v for n, v in ops if n in ("-g", "--listed-incremental", "--index-file",
                                                                "--volno-file")]
    archivos = [v for n, v in ops if n in ("-f", "--file")]
    if nombres & {"-c", "-r", "-u", "-A", "--create", "--append", "--update", "--catenate", "--concatenate",
                  "--delete"}:
        salidas += [v for v in archivos if v != "-"]
        if "--remove-files" in nombres:
            if nombres & {"-C", "--directory", "-T", "--files-from"}:
                return [None]                # borra según por dónde lleven los -C, o lo que diga una lista (C25)
            salidas += [ARBOL + p for p in pos]
            salidas += [ARBOL + v if v else None for n, v in ops if n == "--add-file"]    # también lo que añade (C25)
        return salidas
    if nombres & {"-x", "--extract", "--get"}:
        if nombres & {"-O", "--to-stdout"}:
            return salidas
        if nombres & {"-P", "--absolute-names"} or len(archivos) != 1 or archivos[0] in (None, "-"):
            return [None]
        carpetas = [v for n, v in ops if n in ("-C", "--directory")]
        if len(carpetas) > 1 or None in carpetas:
            return [None]
        carpeta = carpetas[0] if carpetas else "."
        quitar = 0
        for n, v in ops:
            if n == "--strip-components":
                try:
                    quitar = int(v or "")
                except ValueError:
                    return [None]
        miembros = _miembros_tar(expandir(archivos[0], base))
        if miembros is None:
            return [None]
        for nombre in miembros:
            partes = [x for x in nombre.split("/") if x not in ("", ".")][quitar:]
            if partes:
                salidas.append(os.path.join(carpeta, *partes))
        return salidas
    return salidas


def _miembros_tar(ruta: Optional[str]) -> Optional[List[str]]:
    """Los nombres de un tar, o None si no se puede leer, es muy grande o trae enlaces o rutas que salen."""
    if not ruta or not os.path.isfile(ruta):
        return None
    try:
        with tarfile.open(ruta, "r:*") as tf:
            nombres = []
            for m in tf:
                if m.issym() or m.islnk() or m.isdev() or m.name.startswith("/") or ".." in m.name.split("/"):
                    return None
                nombres.append(m.name)
                if len(nombres) > LIMITE:
                    return None
            return nombres
    except (tarfile.TarError, OSError, EOFError, ValueError):
        return None


def _unzip(t: List[str], base: str) -> List[Optional[str]]:
    ops, pos = opciones(t, "dPx")
    nombres = {n for n, _ in ops}
    if nombres & {"-l", "-v", "-t", "-p", "-c", "-z", "-Z"}:
        return []
    if nombres & {"-:", "-^"} or not pos:
        return [None]
    real = expandir(pos[0], base)
    if real and not os.path.isfile(real) and os.path.isfile(real + ".zip"):
        real += ".zip"
    miembros = _miembros_zip(real)
    if miembros is None:
        return [None]
    carpeta = next((v for n, v in ops if n == "-d"), ".")
    if carpeta is None:
        return [None]
    salida: List[Optional[str]] = []
    for m in miembros:
        partes = [x for x in m.split("/") if x not in ("", ".")]
        if partes:
            salida.append(os.path.join(carpeta, partes[-1]) if "-j" in nombres else os.path.join(carpeta, *partes))
    return salida


def _miembros_zip(ruta: Optional[str]) -> Optional[List[str]]:
    if not ruta or not os.path.isfile(ruta):
        return None
    try:
        with zipfile.ZipFile(ruta) as zf:
            infos = zf.infolist()
    except (zipfile.BadZipFile, OSError, ValueError):
        return None
    if len(infos) > LIMITE:
        return None
    nombres = []
    for info in infos:
        nombre = info.filename.replace("\\", "/")
        if stat.S_ISLNK(info.external_attr >> 16) or nombre.startswith("/") or ".." in nombre.split("/"):
            return None
        nombres.append(nombre)
    return nombres


def _mktemp(t: List[str]) -> List[Optional[str]]:
    ops, pos = opciones(t, "p", ("--suffix",))
    nombres = {n for n, _ in ops}
    if nombres & {"-u", "--dry-run"}:
        return []
    plantilla = pos[0] if pos else "tmp.XXXXXXXXXX"
    carpetas = [v for n, v in ops if n in ("-p", "--tmpdir")]
    if carpetas or nombres & {"-t", "--tmpdir"} or not pos:
        carpeta = (carpetas[-1] if carpetas else None) or os.environ.get("TMPDIR") or "/tmp"
        return [os.path.join(carpeta, plantilla)]
    return [plantilla]                       # mktemp XXXX: en la carpeta actual


def _awk(t: List[str]) -> List[Optional[str]]:
    """awk: escribe con print > archivo y lanza órdenes con system() o «… | getline»: si el programa lleva >, | o
    system, o va en un archivo, no se sabe."""
    ops, pos = opciones(t, "FvfEilWe", ("--field-separator", "--assign", "--file", "--exec", "--include", "--load",
                                         "--source"))
    nombres = {n for n, _ in ops}
    if nombres & {"-f", "--file", "-E", "--exec", "-i", "--include", "-l", "--load", "-W", "-o", "--pretty-print",
                  "-p", "--profile", "-d", "--dump-variables", "--dump", "--persist", "-D", "--debug"}:
        return [None]                        # gawk lee --dump como --dump-variables[=archivo]; --persist, su memoria
    programas = [v or "" for n, v in ops if n in ("-e", "--source")] or pos[:1]
    if any(re.search(r"[>|]|system", p) for p in programas):
        return [None]
    return []


# zip lee enteras sus opciones cortas de dos letras (-lf, -tt, -sf…), también dentro de un grupo (-qlf): no son dos
# letras sueltas. Se pasan a su --larga antes de mirar la orden (C22).
ZIP_DOS_LETRAS = {
    "-AC": "--archive-clear", "-AS": "--archive-set", "-DF": "--difference-archive", "-FF": "--fixfix",
    "-FI": "--fifo", "-FS": "--filesync", "-MM": "--must-match", "-RE": "--regex", "-TT": "--unzip-command",
    "-UN": "--unicode", "-db": "--display-bytes", "-dc": "--display-counts", "-dd": "--display-dots",
    "-dg": "--display-globaldots", "-ds": "--dot-size", "-du": "--display-usize", "-dv": "--display-volume",
    "-h2": "--more-help", "-ic": "--ignore-case", "-la": "--log-append", "-lf": "--logfile-path",
    "-li": "--log-info", "-ll": "--from-crlf", "-nw": "--no-wild", "-sb": "--split-bell", "-sc": "--show-command",
    "-sd": "--show-debug", "-sf": "--show-files", "-so": "--show-options", "-sp": "--split-pause",
    "-su": "--show-unicode", "-sU": "--show-just-unicode", "-sv": "--split-verbose", "-tt": "--before-date",
    "-ws": "--wild-stop-dirs", "-ww": "--VMS-dot-versions",
}
ZIP_VALOR = "bnOtxiPZs"
ZIP_LARGAS_VALOR = ("--temp-path", "--output-file", "--suffixes", "--exclude", "--include", "--password",
                    "--compression-method", "--split-size", "--logfile-path", "--before-date", "--from-date",
                    "--dot-size", "--unicode", "--unzip-command")


def _zip_cortas(t: List[str]) -> List[str]:
    """La orden de zip con sus opciones cortas de dos letras pasadas a su --larga, y las demás, una a una. Un «-»
    dentro de un grupo niega la opción de delante (-db-): no es el «--» que acaba las opciones. Un valor pegado puede
    llevar un «=» delante (-lf=ruta): se quita, por si zip lo quita. Una opción que espera su valor en la palabra
    siguiente (-P, -lf, --password…) se la lleva entera, aunque empiece por «-» (C27)."""
    datos = LARGAS_DE.get("zip")
    con_valor = set(ZIP_LARGAS_VALOR) | (datos[1] if datos else set())
    salida = t[:1]
    espera = False
    for i, a in enumerate(t[1:], 1):
        if espera:                           # el valor de la opción de delante, tal cual
            salida.append(a)
            espera = False
            continue
        if a == "--":
            return salida + t[i:]
        if a.startswith("--"):
            salida.append(a)
            espera = "=" not in a and entera(a, "zip") in con_valor
            continue
        if len(a) < 2 or a[0] != "-":
            salida.append(a)
            continue
        j = 1
        while j < len(a):
            larga = ZIP_DOS_LETRAS.get("-" + a[j:j + 2]) if j + 2 <= len(a) else None
            if larga in ZIP_LARGAS_VALOR:                   # -lf ruta, -lfruta, -tt fecha…: lo de detrás es su valor
                salida.append(larga + ("=" + _sin_igual(a[j + 2:]) if a[j + 2:] else ""))
                espera = not a[j + 2:]
                break
            if larga:
                salida.append(larga)
                j += 2
            elif a[j] in ZIP_VALOR:                         # -b ruta, -bruta: lo de detrás es su valor
                salida.append("-" + a[j] + _sin_igual(a[j + 1:]))
                espera = not a[j + 1:]
                break
            elif a[j] == "-":                               # -db-: la negación de -db
                j += 1
            else:
                salida.append("-" + a[j])
                j += 1
    return salida


def _sin_igual(valor: str) -> str:
    return valor[1:] if valor.startswith("=") and len(valor) > 1 else valor


def _zip_listas(t: List[str]) -> List[str]:
    """La orden de zip leída como lee zip -x e -i: su lista sigue hasta la siguiente palabra que empieza por «-» o que
    es «@» (zip -x a b.zip -r fuera.zip: b.zip se excluye, y el archivo es fuera.zip). Se quitan los valores de más.
    El valor de una opción (-P --) no acaba las opciones: se lo lleva su opción (C27)."""
    datos = LARGAS_DE.get("zip")
    con_valor = set(ZIP_LARGAS_VALOR) | (datos[1] if datos else set())
    salida, i = t[:1], 1
    while i < len(t):
        a = t[i]
        salida.append(a)
        i += 1
        if a == "--":
            return salida + t[i:]
        larga = entera(a.partition("=")[0], "zip") if a.startswith("--") else ""
        if (not a.startswith("--") and a[:2] in ("-x", "-i")) or larga in ("--exclude", "--include"):
            if a in ("-x", "-i") or (larga and "=" not in a):     # el primer valor va en la palabra siguiente
                if i < len(t):
                    salida.append(t[i])
                    i += 1
            while i < len(t) and not t[i].startswith("-") and t[i] != "@":
                i += 1
        elif i < len(t) and ((larga and "=" not in a and larga in con_valor)
                             or (not larga and len(a) == 2 and a[0] == "-" and a[1] in ZIP_VALOR)):
            salida.append(t[i])              # -P --, --password --: el valor, no el final de las opciones
            i += 1
    return salida


def _zip(t: List[str]) -> List[Optional[str]]:
    t = _zip_cortas(t)
    listas = _zip_listas(t)
    for lectura in (t, listas):              # -TT, en lo que zip lee como opción: un «--» puede ser una contraseña
        if any(n == "--unzip-command" for n, _ in opciones(lectura, ZIP_VALOR, ZIP_LARGAS_VALOR)[0]):
            return [None]
    salida = _zip_escribe(t)
    if listas != t:                          # las dos lecturas: lo que escriba cualquiera de ellas
        salida += [s for s in _zip_escribe(listas) if s not in salida]
    return salida


def _zip_escribe(t: List[str]) -> List[Optional[str]]:
    ops, pos = opciones(t, ZIP_VALOR, ZIP_LARGAS_VALOR)
    nombres = {n for n, _ in ops}
    registro: List[Optional[str]] = [v for n, v in ops if n == "--logfile-path"]     # -lf y --logfile-path (C22)
    if pos and pos[0] == "@":                # «@»: los nombres, de la entrada; el archivo es el siguiente (o «@.zip»)
        registro.append("@.zip")
        pos = pos[1:]
    if not pos:
        return registro
    archivo = pos[0] if os.path.splitext(pos[0])[1] else pos[0] + ".zip"
    salida: List[Optional[str]] = [archivo] + [v for n, v in ops if n in ("-O", "--output-file")] + registro
    salida += [os.path.join(v, "ziXXXXXX") if v else None for n, v in ops if n in ("-b", "--temp-path")]
    if nombres & {"-m", "--move"}:
        salida += [ARBOL + p for p in pos[1:]]
    return salida


# --- git ---------------------------------------------------------------------------------------------------------
GIT_LIBRES = {"--no-pager", "-P", "-p", "--paginate", "--no-optional-locks", "--literal-pathspecs", "--glob-pathspecs",
              "--noglob-pathspecs", "--icase-pathspecs", "--no-replace-objects", "--no-lazy-fetch", "--no-advice",
              "--html-path", "--man-path", "--info-path", "--version", "--help", "-h", "-v"}
GIT_SEPARADO = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
GIT_LECTURA = {"status", "log", "diff", "show", "grep", "ls-files", "ls-tree", "rev-parse", "rev-list", "blame",
               "describe", "shortlog", "cat-file", "whatchanged", "for-each-ref", "merge-base", "name-rev",
               "show-ref", "count-objects", "help", "version", "var", "check-ignore", "check-attr", "cherry",
               "range-diff", "diff-tree", "diff-files", "diff-index", "ls-remote", "show-branch", "annotate",
               "verify-commit", "verify-tag", ""}
# Las que lanzan programas por su cuenta (herramientas, editores, demonios, correo…): en un encargo, no.
GIT_EJECUTAN = {"filter-branch", "difftool", "mergetool", "send-email", "imap-send", "daemon", "instaweb",
                "web--browse", "fsmonitor--daemon", "credential", "credential-store", "credential-cache", "p4", "svn",
                "cvsimport", "cvsserver", "cvsexportcommit", "archimport", "quiltimport", "upload-pack",
                "receive-pack", "upload-archive", "shell", "remote-ext", "remote-fd", "http-backend", "hook"}
GIT_OPCIONES_EJECUTAN = {"--upload-pack", "--receive-pack", "--exec", "--unsafe-paths", "--template",
                         "--open-files-in-pager", "--extcmd", "--config"}
GIT_ABREVIABLES = GIT_OPCIONES_EJECUTAN | {"--output"}
# Las opciones cortas que llevan su valor en la palabra siguiente, por suborden («git grep -e --c»: «--c» es el patrón;
# «git clone -b --»: «--» es la rama). Solo las seguras: una de más escondería la opción que va detrás.
GIT_CORTAS_VALOR = {
    "grep": "efABCm", "diff": "SGO", "diff-tree": "SGO", "diff-files": "SGO", "diff-index": "SGO",
    "log": "SGOnL", "show": "SGOn", "whatchanged": "SGOn", "reflog": "SGOn", "stash": "SGOm", "range-diff": "SGO",
    "format-patch": "SGOov", "clone": "bocuj", "fetch": "oj", "pull": "oj", "push": "o", "ls-remote": "o",
    "commit": "mFcCt", "tag": "mFu", "merge": "mFsX", "checkout": "bB", "switch": "cC", "worktree": "bB",
    "config": "f", "archive": "o", "notes": "mFcC",
}


def git_partes(t: List[str]) -> Tuple[List[str], bool, str, List[str]]:
    """(carpetas de -C, peligro, suborden, lo que sigue). «peligro»: una opción global que cambia el repositorio o la
    configuración (-c, --git-dir, --work-tree, --namespace…) o que no se conoce."""
    args = t[1:]
    i = 0
    carpetas: List[str] = []
    peligro = False
    while i < len(args) and args[i].startswith("-"):
        a = args[i]
        i += 1
        if a in GIT_LIBRES:
            continue
        nombre, igual, valor = a.partition("=")
        if nombre in GIT_SEPARADO and not igual:
            valor = args[i] if i < len(args) else ""
            i += 1
        if nombre == "-C" and not igual:
            carpetas.append(valor)
        else:
            peligro = True
    return carpetas, peligro, (args[i] if i < len(args) else ""), args[i + 1:]


def git_normal(t: List[str]) -> List[str]:
    """git sin sus opciones globales, para las reglas: «git -C . push» es «git push»."""
    _, _, sub, resto = git_partes(t)
    return [t[0], sub] + resto if sub else list(t)


def _git_enteras(sub: str, resto: List[str]) -> List[str]:
    """Las opciones de la suborden como las lee git: cada --larga entera aunque venga abreviada, con su «=valor». Una
    que no está en la lista de opciones de la suborden (o sin lista) y abrevia una opción que lanza programas, o
    --output, cuenta como ella: git la acepta entre las de diff, que no salen en esa lista. --output tal cual se queda
    así (git format-patch también tiene --output-directory). Los valores de las opciones (-e --c, -b --, --branch --)
    se saltan: no son opciones; detrás de «--» se sigue mirando, por si «--» era el valor de una opción que no se
    sabe. Las guardas miran esto (C26)."""
    orden = "git " + sub
    datos = LARGAS_DE.get(orden)
    cortas = GIT_CORTAS_VALOR.get(sub, "")
    salida: List[str] = []
    saltar = fin = False
    for a in resto:
        if saltar:
            salida.append(a)
            saltar = False
            continue
        if a == "--":
            fin = True
            salida.append(a)
            continue
        if a.startswith("--") and len(a) > 2:
            nombre, igual, valor = a.partition("=")
            entero = nombre if nombre in GIT_ABREVIABLES else entera(nombre, orden)
            if entero == nombre and nombre not in GIT_ABREVIABLES and (datos is None or nombre not in datos[0]):
                encajan = sorted(o for o in GIT_ABREVIABLES if o.startswith(nombre))
                if encajan:
                    entero = next((o for o in encajan if o in GIT_OPCIONES_EJECUTAN), encajan[0])
            salida.append(entero + igual + valor)
            saltar = not igual and not fin and datos is not None and entero in datos[1]
            continue
        if not fin and re.match(r"^-[A-Za-z]", a):
            letra = next((j for j, c in enumerate(a[1:], 1) if c in cortas), None)
            saltar = letra == len(a) - 1     # -b sola, -qb: su valor es la palabra siguiente
        salida.append(a)
    return salida


def _casa(ruta: str) -> str:
    """La «~» del principio, como la expande bash antes de que la vea git (~usuario que no existe se queda igual)."""
    return os.path.expanduser(ruta) if ruta.startswith("~") else ruta


def _en(repo: str, *partes: str) -> str:
    """_en(repo, …) con la «~» de cada parte expandida: «git clone URL ~/x» escribe en la casa, no en una
    carpeta «~» del repositorio."""
    return os.path.join(repo, *(_casa(p) for p in partes))


def escritos_git(t: List[str], base: str) -> List[Optional[str]]:
    """Dónde escribe git: en su repo (git -C; si no, la carpeta), salvo las subórdenes de lectura, y donde digan sus
    opciones. Lo que cambia la configuración o lanza programas (-c, --upload-pack, rebase -x, difftool…), y git en un
    repositorio falso, no se sabe."""
    carpetas, peligro, sub, resto = git_partes(t)
    if peligro or sub in GIT_EJECUTAN:
        return [None]
    repo = os.path.join(*(_casa(c) for c in carpetas)) if carpetas else "."
    real = expandir(repo, base)
    if real is None or repositorio_falso(real):
        return [None]
    enteras = _git_enteras(sub, resto)
    if any(a.split("=", 1)[0] in GIT_OPCIONES_EJECUTAN for a in enteras):
        return [None]
    cortas = [a for a in resto if re.match(r"^-[A-Za-z]", a)]
    if ((sub == "rebase" and any(a.startswith("-x") for a in cortas))
            or (sub == "grep" and any(a.startswith("-O") for a in cortas))
            or (sub == "clone" and any(re.match(r"^-[a-zA-Z]*[cu]", a) for a in cortas))
            or (sub == "bisect" and resto[:1] == ["run"])
            or (sub == "submodule" and "foreach" in resto)
            or (sub == "maintenance" and resto[:1] != ["run"])):
        return [None]
    salidas: List[Optional[str]] = [_en(repo, enteras[k + 1]) for k, a in enumerate(enteras[:-1])
                                    if a == "--output"]
    salidas += [_en(repo, a.split("=", 1)[1]) for a in enteras if a.startswith("--output=")]
    if sub in GIT_LECTURA:
        return salidas
    lee, extra = _git_lee(sub, resto, repo, base)
    if lee:
        return salidas + extra
    return [repo] + salidas + extra


def _git_lee(sub: str, resto: List[str], repo: str, base: str) -> Tuple[bool, List[Optional[str]]]:
    """(solo lee, otros destinos) de las subórdenes que unas veces listan y otras escriben."""
    if sub == "config":
        ops, pos = opciones(["config"] + resto, "f", ("--file", "--blob", "--type", "--default", "--comment",
                                                      "--value"), orden="git config")
        nombres = {n for n, _ in ops}
        escribe = nombres & {"--add", "--replace-all", "--unset", "--unset-all", "--rename-section",
                             "--remove-section", "-e", "--edit"}
        orden = pos[0] if pos and pos[0] in ("list", "get", "set", "unset", "rename-section", "remove-section",
                                             "edit") else None
        if orden in ("list", "get") or (not escribe and not orden and (
                nombres & {"--get", "--get-all", "--get-regexp", "--get-urlmatch", "-l", "--list", "--get-color",
                           "--get-colorbool"} or len(pos) <= 1)):
            return True, []
        archivo = next((v for n, v in ops if n in ("-f", "--file")), None)
        if archivo is not None:
            return True, [archivo]
        if "--global" in nombres:
            return True, ["~/.gitconfig", "~/.config/git/config"]
        if "--system" in nombres:
            return True, ["/etc/gitconfig"]
        return True, [_en(repo, ".git", "config")]
    if sub == "branch":
        ops, pos = opciones(["branch"] + resto, "", ("--contains", "--no-contains", "--merged", "--no-merged",
                                                     "--points-at", "--sort", "--format"), orden="git branch")
        nombres = {n for n, _ in ops}
        if _git_falla_el_commit(ops):
            return True, []
        listar = {"-l", "--list"}
        return (nombres <= {"-a", "--all", "-r", "--remotes", "-v", "--verbose", "-q", "--quiet", "--show-current",
                            "--contains", "--no-contains", "--merged", "--no-merged", "--points-at", "--sort",
                            "--format", "--color", "--no-color", "--column", "--no-column", "-i", "--ignore-case",
                            "--abbrev", "--no-abbrev", "--omit-empty"} | listar
                and (not pos or bool(nombres & listar))), []
    if sub == "tag":
        ops, pos = opciones(["tag"] + resto, "", ("--sort", "--contains", "--no-contains", "--merged", "--no-merged",
                                                  "--points-at", "--format"), orden="git tag")
        nombres = {n for n, _ in ops if not re.fullmatch(r"-\d", n)}
        if _git_falla_el_commit(ops):
            return True, []
        listar = {"-l", "--list", "-v", "--verify"}
        return (nombres <= {"-n", "--sort", "--contains", "--no-contains", "--merged", "--no-merged", "--points-at",
                            "--format", "--color", "--column", "--no-column", "-i", "--ignore-case", "--omit-empty"}
                | listar and (not pos or bool(nombres & listar))), []
    _, pos = opciones([sub] + resto, "", ("--ref",), orden="git " + sub)
    primero = pos[0] if pos else ""
    if sub == "remote":
        return (primero in ("show", "get-url") or (not pos and set(resto) <= {"-v", "--verbose"})), []
    if sub == "stash":
        return primero in ("list", "show"), []
    if sub == "notes":
        return primero in ("", "list", "show"), []
    if sub == "reflog":
        return primero not in ("expire", "delete", "drop"), []
    if sub == "submodule":
        return primero in ("", "status", "summary"), []
    if sub == "worktree":
        _, pos2 = opciones(["worktree"] + resto[1:], "bB", ("--reason",), orden="git worktree")
        accion = resto[0] if resto else ""
        if accion in ("", "list"):
            return True, []
        if accion == "add":
            return False, [_en(repo, pos2[0]) if pos2 else None]
        if accion == "move":
            return False, ([ARBOL + _en(repo, pos2[0]), _en(repo, pos2[1])] if len(pos2) > 1
                           else [None])
        if accion == "remove":
            return False, [ARBOL + _en(repo, pos2[0]) if pos2 else None]
        return False, []
    if sub == "clone":
        ops, pos = opciones(["clone"] + resto, "boj", (
            "--branch", "--origin", "--depth", "--shallow-since", "--shallow-exclude", "--reference",
            "--reference-if-able", "--jobs", "--filter", "--bundle-uri", "--server-option", "--revision",
            "--separate-git-dir"), orden="git clone")
        if not pos:
            return False, [None]
        destino = pos[1] if len(pos) > 1 else _git_humano(pos[0])
        return True, ([_en(repo, destino) if destino else None]
                      + [_en(repo, v) if v else None for n, v in ops if n == "--separate-git-dir"])
    if sub == "init":
        ops, pos = opciones(["init"] + resto, "b", ("--separate-git-dir", "--initial-branch", "--object-format",
                                                    "--ref-format"), orden="git init")
        nombres = {n for n, _ in ops}
        carpeta = _en(repo, pos[0]) if pos else repo
        separada = [_en(repo, v) if v else None for n, v in ops if n == "--separate-git-dir"]
        gitdir = separada[-1] if separada else (carpeta if "--bare" in nombres else os.path.join(carpeta, ".git"))
        real = expandir(gitdir, base) if gitdir else None
        if real is None or (os.path.lexists(os.path.join(real, "config"))
                            and not os.path.lexists(os.path.join(real, "HEAD"))):
            return True, [None]              # una config que ya estaba ahí: git init la haría de un repositorio
        return True, [carpeta] + separada
    if sub == "archive":
        ops, _ = opciones(["archive"] + resto, "o", ("--output", "--format", "--prefix", "--remote", "--add-file",
                                                     "--add-virtual-file", "--mtime"), orden="git archive")
        return True, [_en(repo, v) if v else None for n, v in ops if n in ("-o", "--output")]
    if sub == "format-patch":
        ops, _ = opciones(["format-patch"] + resto, "o", ("--output-directory",), orden="git format-patch")
        if any(n == "--stdout" for n, _ in ops):
            return True, []
        carpeta = next((v for n, v in reversed(ops) if n in ("-o", "--output-directory")), "")
        if carpeta is None:
            return True, [None]
        carpeta = _en(repo, carpeta)
        return True, [os.path.join(carpeta, "*.patch"), os.path.join(carpeta, "0001.patch")]
    if sub == "bundle":
        if primero == "create":
            return True, [_en(repo, pos[1]) if len(pos) > 1 else None]
        return primero != "unbundle", []
    return False, []


def _git_falla_el_commit(ops: List[Tuple[str, Optional[str]]]) -> bool:
    """git branch/tag --merged --list: --merged se come «--list» como su commit, y git falla («malformed object name»)
    sin escribir nada (comprobado con git 2.47)."""
    return any(n in ("--contains", "--no-contains", "--merged", "--no-merged", "--points-at") and v is not None
               and v.startswith("-") for n, v in ops)


def _git_humano(url: str) -> Optional[str]:
    """La carpeta que crea «git clone URL» sin destino: el último trozo, sin .git."""
    u = url.rstrip("/")
    if u.endswith("/.git"):
        u = u[:-5].rstrip("/")
    nombre = re.split(r"[/:]", u)[-1]
    for fin in (".git", ".bundle"):
        if nombre.endswith(fin):
            nombre = nombre[:-len(fin)]
    return nombre or None


def git_enlaza(t: List[str]) -> bool:
    """¿Puede esta orden de git sacar enlaces simbólicos al árbol (checkout, merge, stash…)?"""
    return git_partes(t)[2] in GIT_ENLAZA


# --- Las variables de entorno ------------------------------------------------------------------------------------
ENTORNO_SEGURO = re.compile(r"^(LANG|LANGUAGE|LC_[A-Z]+|TZ|TERM|COLUMNS|LINES|NO_COLOR|FORCE_COLOR|CLICOLOR|"
                            r"CLICOLOR_FORCE|CI|NODE_ENV|DEBUG|VERBOSE|RUST_BACKTRACE|RUST_LOG|PYTHONUNBUFFERED|"
                            r"PYTHONDONTWRITEBYTECODE|PYTHONIOENCODING|PYTHONHASHSEED|GIT_TERMINAL_PROMPT)$")
PAGINADORES = {"PAGER", "GIT_PAGER", "MANPAGER", "SYSTEMD_PAGER"}


def entorno_seguro(nombre: str, valor: Optional[str]) -> bool:
    """¿Se puede dar este valor a esta variable sin cambiar qué ejecutan git o la shell, ni dónde escriben? Las de
    minúsculas son de la shell; de las del entorno, solo una lista (GIT_*, HOME, PATH, LD_*, TMPDIR… no). Valor None:
    la variable se quita (unset, env -u); TODO_EL_ENTORNO: se quitan todas (env -i)."""
    if any(c.islower() for c in nombre) or ENTORNO_SEGURO.match(nombre):
        return True
    if nombre == "GIT_OPTIONAL_LOCKS":
        return valor == "0"                  # con 1 (o sin ella), git status vuelve a reescribir el índice
    return nombre in PAGINADORES and valor in ("", "cat")


def _variables(t: List[str]) -> List[Tuple[str, Optional[str]]]:
    """Las variables que cambian los builtins (export, declare, read, printf -v, unset…)."""
    o = t[0]
    nombres: List[Tuple[str, Optional[str]]] = []
    if o in ("export", "declare", "typeset", "local", "readonly"):
        for a in t[1:]:
            if a[:1] in ("-", "+"):
                continue
            nombre, igual, valor = a.partition("=")
            nombres.append((nombre.rstrip("+"), valor if igual else None))
    elif o == "read":
        ops, pos = opciones(t, "adinNptu")
        nombres += [(p, None) for p in pos] + [(v, None) for n, v in ops if n == "-a" and v]
    elif o in ("mapfile", "readarray"):
        nombres += [(p, None) for p in opciones(t, "dnOsuCc")[1]]
    elif o == "getopts" and len(t) > 2:
        nombres.append((t[2], None))
    elif o == "printf":
        nombres += [(v, None) for n, v in opciones(t, "v")[0] if n == "-v" and v]
    elif o == "unset" and "-f" not in t:
        nombres += [(a, None) for a in t[1:] if not a.startswith("-")]
    return [(n, v) for n, v in nombres if re.fullmatch(r"[A-Za-z_]\w*", n)]


def _builtin_peligroso(t: List[str]) -> bool:
    """alias, hash -p, enable y shopt cambian qué ejecuta una palabra o cómo corre la línea (lastpipe)."""
    o = t[0]
    return ((o == "alias" and len(t) > 1) or (o == "hash" and "-p" in t) or (o == "enable" and len(t) > 1)
            or (o == "shopt" and any(a in ("-s", "-u", "-o") for a in t[1:])))


# --- El parser ---------------------------------------------------------------------------------------------------
class _Simple(NamedTuple):
    palabras: List[str]
    redirs: List[Tuple[str, str]]


class _Compuesta(NamedTuple):
    tipo: str                                # subshell, grupo, if o bucle
    listas: List[Any]
    redirs: List[Tuple[str, str]]
    variable: Optional[str]                  # la de for
    palabras: List[str]                      # las de «for x in …»


INICIOS = {"{", "if", "while", "until", "for", "case", "select", "function", "coproc", "[["}
FINALES = {"}", "then", "elif", "else", "fi", "do", "done", "esac", "in"}


class _Parser:
    """Lista := y-o ((; & \\n) y-o)*; y-o := tubería ((&& ||) tubería)*; tubería := [!] orden (| orden)*;
    orden := simple | ( lista ) | { lista } | if | while | until | for. case, select, funciones y coproc no se
    entienden (ErrorShell)."""

    def __init__(self, trozos: List[str]):
        self.trozos = trozos
        self.i = 0

    def ver(self) -> Optional[str]:
        return self.trozos[self.i] if self.i < len(self.trozos) else None

    def es(self, *palabras: str) -> bool:
        t = self.ver()
        return isinstance(t, Palabra) and not t.citada and t in palabras

    def op(self, *ops: str) -> bool:
        t = self.ver()
        return isinstance(t, Operador) and t in ops

    def lineas(self) -> None:
        while self.op("\n"):
            self.i += 1

    def esperar(self, palabra: str) -> None:
        if not self.es(palabra):
            raise ErrorShell(f"falta «{palabra}»")
        self.i += 1

    def lista(self, fines: Sequence[str] = (), parentesis: bool = False) -> List[Any]:
        items: List[Any] = []
        self.lineas()
        while self.ver() is not None and not self.es(*fines) and not (parentesis and self.op(")")):
            y_o = self.y_o()
            sep = None
            if self.op(";", "&", "\n"):
                sep = str(self.ver())
                self.i += 1
            items.append((y_o, sep))
            self.lineas()
            if sep is None:
                break
        return items

    def y_o(self) -> List[Any]:
        res = [(None, self.tuberia())]
        while self.op("&&", "||"):
            op = str(self.ver())
            self.i += 1
            self.lineas()
            res.append((op, self.tuberia()))
        return res

    def tuberia(self) -> Tuple[bool, List[Any]]:
        negada = False
        while self.es("!"):
            negada = True
            self.i += 1
        ordenes_ = [self.orden()]
        while self.op("|", "|&"):
            self.i += 1
            self.lineas()
            ordenes_.append(self.orden())
        return negada, ordenes_

    def orden(self) -> Any:
        t = self.ver()
        if t is None:
            raise ErrorShell("falta una orden")
        if self.op("("):
            self.i += 1
            dentro = self.lista(parentesis=True)
            if not self.op(")"):
                raise ErrorShell("un ( sin cerrar")
            self.i += 1
            return _Compuesta("subshell", [dentro], self.redirecciones(), None, [])
        if self.es("{"):
            self.i += 1
            dentro = self.lista(("}",))
            self.esperar("}")
            return _Compuesta("grupo", [dentro], self.redirecciones(), None, [])
        if self.es("if"):
            self.i += 1
            partes = [self.lista(("then",))]
            self.esperar("then")
            partes.append(self.lista(("elif", "else", "fi")))
            while self.es("elif"):
                self.i += 1
                partes.append(self.lista(("then",)))
                self.esperar("then")
                partes.append(self.lista(("elif", "else", "fi")))
            if self.es("else"):
                self.i += 1
                partes.append(self.lista(("fi",)))
            self.esperar("fi")
            return _Compuesta("if", partes, self.redirecciones(), None, [])
        if self.es("while", "until"):
            self.i += 1
            condicion = self.lista(("do",))
            self.esperar("do")
            cuerpo = self.lista(("done",))
            self.esperar("done")
            return _Compuesta("bucle", [condicion, cuerpo], self.redirecciones(), None, [])
        if self.es("for"):
            self.i += 1
            variable = self.ver()
            if not isinstance(variable, Palabra) or not re.fullmatch(r"[A-Za-z_]\w*", variable):
                raise ErrorShell("un for que no se entiende")
            self.i += 1
            palabras: List[str] = []
            self.lineas()
            if self.es("in"):
                self.i += 1
                while isinstance(self.ver(), Palabra):
                    palabras.append(self.ver())  # type: ignore[arg-type]
                    self.i += 1
            if self.op(";", "\n"):
                self.i += 1
            self.lineas()
            self.esperar("do")
            cuerpo = self.lista(("done",))
            self.esperar("done")
            return _Compuesta("bucle", [cuerpo], self.redirecciones(), str(variable), palabras)
        if self.es("[["):                    # una prueba: < > && || de dentro no son de la shell
            inicio = self.i
            self.i += 1
            while not self.es("]]"):
                if self.ver() is None:
                    raise ErrorShell("un [[ sin cerrar")
                self.i += 1
            self.i += 1
            return _Simple([p for p in self.trozos[inicio:self.i] if isinstance(p, Palabra)], self.redirecciones())
        if isinstance(t, Palabra) and not t.citada and (t in INICIOS or t in FINALES):
            raise ErrorShell(f"«{t}» aquí no se entiende")
        return self.simple()

    def simple(self) -> _Simple:
        palabras: List[str] = []
        redirs: List[Tuple[str, str]] = []
        while True:
            t = self.ver()
            if t is None:
                break
            if isinstance(t, Operador):
                if t in REDIRECCIONES:
                    self.i += 1
                    destino = self.ver()
                    if not isinstance(destino, Palabra):
                        raise ErrorShell("una redirección sin destino")
                    self.i += 1
                    redirs.append((str(t), destino))
                    continue
                if t == "(" and len(palabras) == 1 and not redirs:
                    raise ErrorShell("una función")
                break
            palabras.append(t)
            self.i += 1
        if not palabras and not redirs:
            raise ErrorShell("una orden vacía")
        return _Simple(palabras, redirs)

    def redirecciones(self) -> List[Tuple[str, str]]:
        redirs: List[Tuple[str, str]] = []
        while self.op(*REDIRECCIONES):
            op = str(self.ver())
            self.i += 1
            destino = self.ver()
            if not isinstance(destino, Palabra):
                raise ErrorShell("una redirección sin destino")
            self.i += 1
            redirs.append((op, destino))
        return redirs


def analizar(linea: str) -> List[Any]:
    """El árbol de una línea de shell; ErrorShell si no se entiende."""
    p = _Parser(_tokens(linea))
    arbol = p.lista()
    if p.i < len(p.trozos):
        raise ErrorShell(f"sobra «{p.ver()}»")
    return arbol


# --- Los destinos ----------------------------------------------------------------------------------------------
class _Ctx:
    def __init__(self) -> None:
        self.rutas: List[Tuple[Optional[str], int, bool]] = []      # (ruta, orden, es de git)
        self.enlaces: List[Tuple[str, int]] = []                    # (ruta real, orden) que pudo quedar como enlace
        self.n = 0

    def orden(self) -> int:
        self.n += 1
        return self.n

    def poner(self, crudas: Sequence[Optional[str]], base: str, orden: int, git: bool = False) -> List[str]:
        """Apunta las rutas en que escribe una orden; devuelve las reales."""
        reales: List[str] = []
        for cruda in crudas:
            if cruda is None or cruda.startswith(REMOTO):
                self.rutas.append((cruda, orden, git))
                continue
            arbol = cruda.startswith(ARBOL)
            for r in expandir_todas(cruda[len(ARBOL):] if arbol else cruda, base):
                self.rutas.append((None if r is None else (ARBOL + r if arbol else r), orden, git))
                if r:
                    reales.append(r)
        return reales

    def dudosa(self, orden: int) -> None:
        self.rutas.append((None, orden, False))


def destinos(linea: str, base: str, hondo: int = 0) -> List[Optional[str]]:
    """Las rutas reales en que escribiría una línea de shell que corre en «base» («» si no se sabe): rutas, «remoto:…»,
    «arbol:…» o None (no se sabe)."""
    ctx = _Ctx()
    _linea(linea, frozenset([base or ""]), ctx, hondo)
    salida: List[Optional[str]] = []
    for ruta, orden, git in ctx.rutas:
        if ruta and not git and not ruta.startswith(REMOTO):
            limpia = ruta[len(ARBOL):] if ruta.startswith(ARBOL) else ruta
            if not ESPECIALES.match(limpia) and any(bajo(limpia, e) for e, o in ctx.enlaces if o != orden):
                ruta = None                  # ln -s /fuera x && echo > x: el enlace aún no está cuando se mira
        salida.append(ruta)
    return salida


Bases = frozenset


def _linea(linea: str, bases: Bases, ctx: _Ctx, hondo: int) -> Bases:
    if hondo > PROFUNDIDAD:
        ctx.dudosa(0)
        return bases
    try:
        arbol = analizar(linea)
    except (ErrorShell, RecursionError):
        ctx.dudosa(0)
        return bases
    return _lista(arbol, bases, ctx, hondo)


def _lista(lista: List[Any], bases: Bases, ctx: _Ctx, hondo: int) -> Bases:
    for y_o, sep in lista:
        if sep == "&":                       # en segundo plano: en otra shell
            _y_o(y_o, bases, ctx, hondo)
        else:
            bases = _y_o(y_o, bases, ctx, hondo)
    return bases


def _y_o(y_o: List[Any], bases: Bases, ctx: _Ctx, hondo: int) -> Bases:
    """Con «a && b», b corre en las carpetas en que a fue bien; con «a || b», en las que fue mal."""
    bien, mal = _tuberia(y_o[0][1], bases, ctx, hondo)
    for op, tuberia in y_o[1:]:
        if op == "&&":
            b, m = _tuberia(tuberia, bien, ctx, hondo)
            bien, mal = b, mal | m
        else:
            b, m = _tuberia(tuberia, mal, ctx, hondo)
            bien, mal = bien | b, m
    return bien | mal


def _tuberia(tuberia: Tuple[bool, List[Any]], bases: Bases, ctx: _Ctx, hondo: int) -> Tuple[Bases, Bases]:
    negada, ordenes_ = tuberia
    if len(ordenes_) > 1:                    # cada trozo, en su propia shell
        for o in ordenes_:
            _orden(o, bases, ctx, hondo)
        return bases, bases
    bien, mal = _orden(ordenes_[0], bases, ctx, hondo)
    if negada:
        return bien | mal, bien | mal
    return bien, mal


def _orden(o: Any, bases: Bases, ctx: _Ctx, hondo: int) -> Tuple[Bases, Bases]:
    if isinstance(o, _Simple):
        return _simple(o, bases, ctx, hondo)
    n = ctx.orden()
    _redirigir(o.redirs, bases, ctx, n, hondo)
    if o.tipo == "subshell":
        _lista(o.listas[0], bases, ctx, hondo)
        return bases, bases
    if o.variable is not None and not entorno_seguro(o.variable, None):
        ctx.dudosa(n)
    for p in o.palabras:
        _subs(p, bases, ctx, hondo)
    todas = _cierre_de_cd(o, bases)          # if, bucles y llaves: cualquier cd de dentro, las veces que sea
    for lista in o.listas:
        _lista(lista, todas, ctx, hondo)
    return todas, todas


def _cds(nodo: Any) -> Iterator[List[str]]:
    if isinstance(nodo, _Simple):
        t = sin_envoltorios(nodo.palabras).t
        if t and t[0] in ("cd", "pushd", "popd", "eval"):
            yield t
    elif isinstance(nodo, _Compuesta):
        for lista in nodo.listas:
            yield from _cds(lista)
    else:
        for y_o, _ in nodo:
            for _, (_, ordenes_) in y_o:
                for o in ordenes_:
                    yield from _cds(o)


def _cierre_de_cd(o: _Compuesta, bases: Bases) -> Bases:
    cds = list(_cds(o))
    todas = set(bases)
    if not cds:
        return frozenset(todas)
    for _ in range(8):
        nuevas = {("" if t[0] == "eval" else otra_carpeta(t, b)) for t in cds for b in todas}
        if nuevas <= todas:
            return frozenset(todas)
        todas |= nuevas
    todas.add("")
    return frozenset(todas)


def _subs(palabra: str, bases: Bases, ctx: _Ctx, hondo: int) -> None:
    for sub in getattr(palabra, "subs", ()):
        _linea(sub, bases, ctx, hondo + 1)   # en otra shell: sus cd no cuentan fuera


def _redirigir(redirs: List[Tuple[str, str]], bases: Bases, ctx: _Ctx, n: int, hondo: int) -> None:
    for op, destino in redirs:
        _subs(destino, bases, ctx, hondo)
        if op in SALIDAS and not (op == ">&" and re.fullmatch(r"\d+-?|-", destino)):
            for b in bases:
                ctx.poner([destino], b, n)


def _simple(o: _Simple, bases: Bases, ctx: _Ctx, hondo: int) -> Tuple[Bases, Bases]:
    n = ctx.orden()
    for p in o.palabras:
        _subs(p, bases, ctx, hondo)
    _redirigir(o.redirs, bases, ctx, n, hondo)   # la redirección se abre antes de la orden (también antes de un cd)
    env = sin_envoltorios(o.palabras)
    if env.privilegio or env.rara or any(not entorno_seguro(k, v) for k, v in env.asignaciones):
        ctx.dudosa(n)
    t = env.t
    if not t:
        return bases, bases
    if t[0] in ("cd", "pushd", "popd") and env.carpeta is None:
        return frozenset(otra_carpeta(t, b) for b in bases), bases
    if t[0] == "eval":                       # en esta misma shell: sus cd cuentan
        try:
            if hondo >= PROFUNDIDAD:
                raise ErrorShell("demasiado hondo")
            arbol = analizar(subshell(t) or "")
        except (ErrorShell, RecursionError):
            ctx.dudosa(n)
            return bases, bases
        despues = _lista(arbol, bases, ctx, hondo + 1)
        return despues, despues | bases
    if _builtin_peligroso(t) or any(not entorno_seguro(k, v) for k, v in _variables(t)):
        ctx.dudosa(n)
    for b in bases:
        aqui = b if env.carpeta is None else (expandir(env.carpeta, b) or "")
        ctx.poner(env.escritos, b, n)
        _de_la_orden(t, aqui, ctx, n, hondo)
    return bases, bases


def _de_la_orden(t: List[str], base: str, ctx: _Ctx, n: int, hondo: int) -> None:
    """Las rutas en que escribe una orden simple ya sin envoltorios, que corre en «base»."""
    o = t[0]
    if o in ("[", "[["):                     # una prueba: no escribe
        return
    if "$" in o or "`" in o or COMODIN.search(o) or llaves(o):
        ctx.dudosa(n)                        # la orden misma no se sabe cuál es
        return
    if o in SHELLS:
        linea = subshell(t)
        if linea is not None:
            _linea(linea, frozenset([base]), ctx, hondo + 1)
        elif _shell_lee_la_entrada(t):
            ctx.dudosa(n)                    # echo 'rm -rf /x' | bash
        return
    if o == "trap":                          # corre más tarde, en la carpeta que haya entonces
        linea = subshell(t)
        if linea is not None:
            _linea(linea, frozenset([""]), ctx, hondo + 1)
        return
    git = o == "git"
    reales = ctx.poner(escritos(t, base), base, n, git)
    if o in CREAN_ENLACES or (git and git_enlaza(t)):
        ctx.enlaces += [(r, n) for r in reales if not ESPECIALES.match(r)]
    if o == "xargs":
        _xargs(t, base, ctx, n, hondo)
    elif o == "find":
        _find(t, base, ctx, n, hondo)


def _interior(palabras: List[str], base: str, ctx: _Ctx, n: int, hondo: int) -> Tuple[Optional[List[str]], int]:
    """(orden de verdad, rutas que añadió) de una orden que lanza otra (xargs, find -exec)."""
    env = sin_envoltorios(palabras)
    if env.privilegio or env.rara or any(not entorno_seguro(k, v) for k, v in env.asignaciones):
        ctx.dudosa(n)
    if not env.t:
        return None, 0
    antes = len(ctx.rutas)
    if hondo >= PROFUNDIDAD:
        ctx.dudosa(n)
    else:
        aqui = base if env.carpeta is None else (expandir(env.carpeta, base) or "")
        _de_la_orden(env.t, aqui, ctx, n, hondo + 1)
    return env.t, len(ctx.rutas) - antes


def _xargs(t: List[str], base: str, ctx: _Ctx, n: int, hondo: int) -> None:
    interior, nuevas = _interior(_xargs_interior(t), base, ctx, n, hondo)
    if interior and (nuevas or interior[0] not in XARGS_LECTURA):
        ctx.dudosa(n)                        # escribe en lo que le llega por la entrada: no se ve


def _find(t: List[str], base: str, ctx: _Ctx, n: int, hondo: int) -> None:
    inicios, sigue, expr = _find_partes(t)
    escribe = False
    for clase, palabras in _find_ordenes(expr):
        aqui = base if clase in ("-exec", "-ok") else ""         # -execdir corre en la carpeta de cada archivo
        for inicio in inicios:
            real = expandir(inicio, base)
            cambio = os.path.join(real, "x") if real else "$"
            interior, nuevas = _interior([p.replace("{}", cambio) for p in palabras], aqui, ctx, n, hondo)
            if interior and (nuevas or interior[0] in ESCRITORES):
                escribe = True
    if escribe:
        ctx.poner([ARBOL + x for x in inicios], base, n)
        if sigue:
            ctx.dudosa(n)


def otra_carpeta(t: List[str], base: str) -> str:
    """La carpeta tras un cd, pushd o popd; «» si no se puede saber (cd -, popd, una variable, CDPATH…)."""
    if t[0] == "popd":
        return ""
    args = t[1:]
    while args and args[0].startswith("-") and args[0] != "-":
        if args.pop(0) == "--":
            break
    if not args:
        return "" if t[0] == "pushd" else os.path.realpath(os.path.expanduser("~"))
    destino = args[0]
    if destino == "-" or destino.startswith("+"):
        return ""
    if os.environ.get("CDPATH") and not destino.startswith(("/", ".", "~")):
        return ""
    return expandir(destino, base) or ""
