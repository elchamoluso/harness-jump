"""«sin_agy|<proyectos>» en maquina.conf: los proyectos con los que agy no trabaja en esta máquina, por el RGPD.

Por ejemplo, los de clientes en una máquina donde agy trabaja con el plugin agy. Una carpeta es de esos
proyectos si el mapa del Cerebro (proyectos.json) se la da, si está en una de sus Unidades por cualquier montaje de la
Drive o si casa con uno de sus patrones de ~/dev. Lo usan:
- el cortafuegos de agy: niega el encargo cuya carpeta o raíces son de esos proyectos o los contienen (~/dev entero, ~),
  y la herramienta o la orden que nombra una de sus carpetas (o una que las contiene, si busca o copia por dentro);
- el hook de inicio de agy: en esas carpetas no le da su contexto (AGENTS.md, memoria), que acabaría en Google;
- «agentes puerta agy <ruta>…», que consulta el plugin agy antes de lanzar un trabajo, una revisión o una pregunta: el
  diff de una revisión va en el prompt y no pasa por ninguna herramienta.
Un nombre suelto cuenta si existe (un enlace); un comodín, unas llaves o una variable en medio de una ruta, por todo lo
que pueden nombrar; en la Mac, sin distinguir mayúsculas. La puerta busca además, al empezar un trabajo o una revisión,
enlaces de dentro de sus raíces hacia esas carpetas, que «grep -R» o «rg -L» seguirían (los nuevos los frena el
cortafuegos: «ln -s» nombra su destino), y el cortafuegos los vuelve a mirar antes de cada orden que los sigue (rg -L,
grep -R, find -L, zip…; así ve también los que crea un programa: git checkout, tar x): las carpetas que nombra y,
si puede no tener ninguna, la suya («rg -L src» busca «src» en ella); un comodín de más de 200 carpetas, no se deja.
Las rutas relativas se miran
desde todas las carpetas por las que pasa la línea (cd, pushd, -C), y ninguna puede ser una de esas carpetas ni
contenerlas, como en un cd; un cd a un sitio que no se sabe, se niega. Es una
red, como las reglas del cortafuegos: una ruta que empieza por una variable («$X/a») o lo que hace un script no se ve
(los intérpretes y los scripts los aprueba Claude). Sin el mapa del Cerebro (la Drive no responde) no se sabe qué carpetas son: entonces
se niega (Vetadas lanza ErrorSinMapa).
"""

from __future__ import annotations

import fnmatch
import glob
import itertools
import os
import re
import sys
import time
from typing import List, Optional, Tuple

from .maquina import Maquina
from .proyectos import Mapa
from .util import nfc, nfd, real

MONTAJES = "~/Library/CloudStorage/GoogleDrive-*"          # la Mac: un montaje por cuenta, con sus Unidades dentro


class ErrorSinMapa(RuntimeError):
    pass


SIN_MAYUSCULAS = sys.platform == "darwin"    # el disco de la Mac no distingue mayúsculas: Org-Web = org-web
MAX_COMODIN = 5000                           # lo que nombra un comodín: más, no se deja (no se puede mirar)
MAX_ENTRADAS = 500_000                       # la puerta: lo que mira, por nombres, buscando enlaces
MAX_SEGUNDOS = 20.0
MAX_ENTRADAS_ORDEN = 200_000                 # lo mismo antes de una orden que sigue enlaces (rg -L, zip…)
MAX_SEGUNDOS_ORDEN = 5.0
MAX_CARPETAS_ORDEN = 200                     # las de un comodín en esa orden: más, no se deja (no se pueden mirar)


def _clave(ruta: str) -> str:
    """Para comparar rutas: en NFC y, donde el disco no distingue mayúsculas (la Mac), sin ellas."""
    r = nfc(ruta)
    return r.casefold() if SIN_MAYUSCULAS else r


def _bajo(ruta: str, raiz: str) -> bool:
    """¿Está la clave «ruta» dentro de la clave «raiz» (o es la misma)?"""
    raiz = raiz.rstrip(os.sep) or os.sep
    return ruta == raiz or ruta.startswith(raiz + os.sep) or raiz == os.sep


def _partes(ruta: str) -> List[str]:
    return [x for x in ruta.split(os.sep) if x]


class Vetadas:
    """Las carpetas de los proyectos de «sin_agy» en esta máquina."""

    def __init__(self, maquina: Maquina, mapa: Optional[Mapa] = None):
        self.maquina = maquina
        self.nombres = {nfc(n) for n in maquina.sin_agy}
        self.mapa: Optional[Mapa] = None
        self.raices: List[str] = []
        self._claves: List[str] = []
        self._por_clave = {_clave(n): n for n in self.nombres}
        if not self.nombres:
            return
        mapa = mapa or Mapa(maquina)
        cerebro = os.path.join(maquina.cerebro, "proyectos.json") if maquina.cerebro else None
        if not cerebro or nfc(real(mapa.origen or "")) != nfc(real(cerebro)) or not mapa.locales:
            # La copia del kit (config/proyectos.json) no tiene todos los repos de esos proyectos.
            raise ErrorSinMapa("no puedo leer el mapa de proyectos del Cerebro (¿la Drive no responde?): no se sabe "
                               "qué carpetas son de " + ", ".join(sorted(self.nombres)))
        self.mapa = mapa
        self.raices = self._raices()
        self._claves = [_clave(r) for r in self.raices]

    def __bool__(self) -> bool:
        return bool(self.nombres)

    def _raices(self) -> List[str]:
        casa = os.path.expanduser("~")
        salida: List[str] = []
        for nombre, ruta in self.maquina.unidades().items():
            if nfc(nombre) in self.nombres:
                salida.append(ruta)
        for nombre in self.nombres:                          # por cualquier montaje (y en NFC o NFD)
            for forma in {nombre, nfd(nombre)}:
                salida += glob.glob(os.path.join(os.path.expanduser(MONTAJES), "*", glob.escape(forma)))
        for regla in self.mapa.locales:
            if nfc(regla.get("proyecto", "")) in self.nombres and regla.get("patron"):
                salida += glob.glob(os.path.join(casa, regla["patron"]))
        vistas, unicas = set(), []
        for r in salida:
            r = nfc(real(r))
            if _clave(r) not in vistas:
                vistas.add(_clave(r))
                unicas.append(r)
        return unicas

    def de(self, ruta: str) -> Optional[str]:
        """El proyecto de «sin_agy» al que pertenece la ruta, o None."""
        if not self.nombres or not ruta:
            return None
        p = _real(ruta)
        k = _clave(p)
        for r, kr in zip(self.raices, self._claves):
            if _bajo(k, kr):
                return self._nombre_de(r)
        u = self.mapa.resolver(p)
        if u.proyecto and nfc(u.proyecto.nombre) in self.nombres:
            return nfc(u.proyecto.nombre)
        casa = _clave(real(os.path.expanduser("~")))
        if _bajo(k, casa):                                   # los patrones de ~/dev (sin mayúsculas en la Mac)
            rel = _partes(k[len(casa):])
            for regla in self.mapa.locales:
                nombre = nfc(regla.get("proyecto", ""))
                pat = [x for x in _clave(regla.get("patron") or "").split("/") if x]
                if (nombre in self.nombres and pat and len(rel) >= len(pat)
                        and all(fnmatch.fnmatchcase(a, b) for a, b in zip(rel, pat))):
                    return nombre
        nube = _clave(real(os.path.expanduser("~/Library/CloudStorage")))
        if _bajo(k, nube):
            partes = _partes(k[len(nube):])
            if len(partes) >= 3 and partes[2] in self._por_clave:
                return self._por_clave[partes[2]]           # una Unidad que aún no estaba al hacer la lista
        return None

    def contiene(self, ruta: str) -> Optional[str]:
        """Si la ruta es una carpeta de arriba de las de un proyecto de «sin_agy» (~/dev, ~, la Drive…), ese proyecto."""
        if not self.nombres or not ruta:
            return None
        k = _clave(_real(ruta))
        for r, kr in zip(self.raices, self._claves):
            if kr != k and _bajo(kr, k):
                return self._nombre_de(r)
        return None

    def argumento(self, texto: str, cwd: str, mira_dentro: bool = False) -> Optional[str]:
        """El proyecto de «sin_agy» al que llega un argumento de una orden o de una herramienta, o None; con
        mira_dentro (cd, Cwd, grep -r, rg, find…), también si nombra una carpeta que contiene las suyas. Una palabra
        suelta cuenta si existe en la carpeta («rg x enlace», con un enlace a una vetada); un comodín, unas llaves o una
        variable en medio, por todo lo que pueden nombrar (patron)."""
        if not self.nombres:
            return None
        c = candidato(texto, cwd)
        if c is None:
            return None
        es_patron, t = c
        if es_patron:
            return self.patron(t, mira_dentro)
        if not parece_ruta(texto) and not os.path.lexists(t):
            return None                                     # una palabra que no es nada de la carpeta
        return self.de(t) or (self.contiene(t) if mira_dentro else None)

    def patron(self, t: str, mira_dentro: bool = False) -> Optional[str]:
        """Como argumento(), para una ruta absoluta con comodines («*», «?», «[…]»; «**», cualquier número de
        carpetas): niega si puede nombrar una de sus carpetas (o, con mira_dentro, una que las contiene), y si lo que
        nombra de verdad (por un enlace) es suyo. Un «..» tras un comodín puede ir a cualquier parte: se niega."""
        partes = t.split(os.sep)
        i = next((n for n, x in enumerate(partes) if COMODIN.search(x)), len(partes))
        resto = [x for x in partes[i:] if x and x != "."]
        todos = ", ".join(sorted(self.nombres))
        if ".." in resto:
            return todos
        base = _real(os.sep.join(partes[:i]) or os.sep)
        p = self.de(base)
        if p:
            return p
        pc = _partes(_clave(base)) + [_clave(x) for x in resto]
        for r, kr in zip(self.raices, self._claves):
            a = _alcanza(pc, _partes(kr))
            if a == "dentro" or (a == "arriba" and mira_dentro):
                return self._nombre_de(r)
        for n, m in enumerate(glob.iglob(t)):                # lo que nombra de verdad: «ws/*», con ws/enlace a una vetada
            if n >= MAX_COMODIN:
                return todos
            p = self.de(m) or (self.contiene(m) if mira_dentro else None)
            if p:
                return p
        return None

    def enlace_dentro(self, carpeta: str, max_entradas: Optional[int] = None,
                      max_segundos: Optional[float] = None) -> Optional[Tuple[str, str]]:
        """(enlace, proyecto): el primer enlace de dentro de la carpeta que lleva, directamente o en cadena (un enlace
        a otra carpeta que tiene otro), a una de sus carpetas o a una que las contiene: lo que «grep -R», «rg -L» o
        una búsqueda de agy seguirían. Se da el enlace de la carpeta, no el de la cadena. Mira solo nombres; cada
        carpeta, una vez. ValueError si es demasiado grande para mirarla."""
        max_entradas = MAX_ENTRADAS if max_entradas is None else max_entradas
        max_segundos = MAX_SEGUNDOS if max_segundos is None else max_segundos
        n = 0
        inicio = time.monotonic()
        vistas = set()
        pendientes = [(carpeta, None)]
        while pendientes:
            raiz, origen = pendientes.pop()
            clave = _clave(_real(raiz))
            if clave in vistas:
                continue
            vistas.add(clave)
            for base, dirs, files in os.walk(raiz):
                for x in dirs + files:
                    n += 1
                    if n % 1000 == 0 and (n > max_entradas or time.monotonic() - inicio > max_segundos):
                        raise ValueError(f"{carpeta} es demasiado grande para buscar en ella enlaces a "
                                         f"{', '.join(sorted(self.nombres))} ({n} entradas, "
                                         f"{time.monotonic() - inicio:.0f} s): dale a agy una carpeta más pequeña")
                    ruta = os.path.join(base, x)
                    if os.path.islink(ruta):
                        p = self.de(ruta) or self.contiene(ruta)
                        if p:
                            return origen or ruta, p
                        if os.path.isdir(ruta):
                            pendientes.append((ruta, origen or ruta))
        return None

    def linea(self, linea: str, base: str) -> Optional[Tuple[str, str]]:
        """Una línea de órdenes: ("vetada", proyecto), ("incierta", qué) o None. Las rutas relativas se miran desde
        todas las carpetas por las que puede pasar la línea (cd, pushd, -C…), y cada una se mira como la de un cd; un cd
        a un sitio que no se puede saber (una variable, «cd -») se niega. Los destinos de ln, también si contienen sus
        carpetas y desde la del enlace. Antes de una orden que sigue enlaces (rg -L, grep -R, zip…), se miran los de lo
        que va a recorrer."""
        from . import shell
        crudas = [str(w) for w in shell.tokens(linea)[0] if not isinstance(w, shell.Operador)]
        bases = [base] if base else []
        for carpeta in _carpetas_de_opciones(crudas):        # git -C, env -C, tar -C, make -C, sudo -D…
            nuevas = self._destinos(carpeta, bases)
            if nuevas is None:
                return ("incierta", carpeta)
            for n in nuevas:                                  # como un cd: ni una de ellas ni una que las contenga
                p = self.de(n) or self.contiene(n)
                if p:
                    return ("vetada", p)
            bases += nuevas
        for t in shell.ordenes(linea):
            if not t:
                continue
            o = os.path.basename(t[0])
            enlaza = o in ENLAZAN
            usar = list(bases)
            if enlaza:                                        # «ln -s ../../x sub/e»: ../../x es desde sub
                for x in t[1:]:
                    for b in bases:
                        c = None if x.startswith("-") else candidato(x, b)
                        if c and not c[0]:
                            usar += [c[1], os.path.dirname(c[1])]
            p = self._palabras(t, usar, recursiva(t) or o in CAMBIAN_DE_CARPETA or enlaza)
            if p:
                return ("vetada", p)
            if sigue_enlaces(t):
                r = self._enlaces_de(t, usar)
                if r:
                    return r
            if o in CAMBIAN_DE_CARPETA:
                destinos = [x for x in t[1:] if x not in ("--", "-L", "-P", "-e", "-@")]
                destino = destinos[0] if destinos else "~"
                if destino == "-" or re.match(r"^[+-][0-9]+$", destino):
                    return ("incierta", " ".join(t))
                nuevas = self._destinos(destino, bases)
                if nuevas is None:
                    return ("incierta", " ".join(t))
                for n in nuevas:
                    p = self.de(n) or self.contiene(n)
                    if p:
                        return ("vetada", p)
                bases += nuevas
        p = self._palabras(crudas, bases, False)
        return ("vetada", p) if p else None

    def busqueda(self, rutas: List[str], cwd: str) -> Optional[Tuple[str, str]]:
        """Una búsqueda de agy (grep_search…), que puede seguir enlaces: los de las carpetas que recorre."""
        carpetas = [c[1] for c in (candidato(r, cwd) for r in rutas) if c and not c[0] and os.path.isdir(c[1])]
        return self._enlaces_en(carpetas or ([cwd] if cwd else []))

    def _destinos(self, texto: str, bases: List[str]) -> Optional[List[str]]:
        """Las carpetas reales a las que lleva un cd (o un -C) desde cada base; None si no se puede saber."""
        nuevas = []
        for b in bases or [""]:
            c = candidato(texto, b)
            if c is None or c[0]:
                return None
            nuevas.append(_real(c[1]))
        return nuevas

    def _palabras(self, tokens: List[str], bases: List[str], mira_dentro: bool) -> Optional[str]:
        for t in tokens:
            for parte in (t, t.split("=", 1)[1] if "=" in t else ""):
                for b in (bases or [""]) if parte else ():
                    p = self.argumento(parte, b, mira_dentro)
                    if p:
                        return p
        return None

    def _enlaces_de(self, tokens: List[str], bases: List[str]) -> Optional[Tuple[str, str]]:
        """Los enlaces de lo que va a recorrer una orden que los sigue: las carpetas que nombra (también en el valor
        de una opción, «--search-path=dir») y, si puede no tener ninguna, la suya («rg -L src» busca «src» en ella)."""
        carpetas: List[str] = []
        for x in tokens[1:]:
            if x.startswith("--") and "=" in x:
                x = x.split("=", 1)[1]
            for b in bases:
                c = None if x.startswith("-") else candidato(x, b)
                if c and c[0]:
                    halladas = list(itertools.islice(glob.iglob(c[1]), MAX_CARPETAS_ORDEN + 1))
                    if len(halladas) > MAX_CARPETAS_ORDEN:
                        return ("incierta", f"{x}: más de {MAX_CARPETAS_ORDEN} rutas")
                    carpetas += [m for m in halladas if os.path.isdir(m)]
                elif c and os.path.isdir(c[1]):
                    carpetas.append(c[1])
        if not carpetas or recorre_su_carpeta(tokens):
            carpetas += bases
        return self._enlaces_en(carpetas)

    def _enlaces_en(self, carpetas: List[str]) -> Optional[Tuple[str, str]]:
        for c in carpetas:
            try:
                hallado = self.enlace_dentro(c, MAX_ENTRADAS_ORDEN, MAX_SEGUNDOS_ORDEN)
            except ValueError as e:
                return ("incierta", str(e))
            if hallado:
                return ("vetada", hallado[1])
        return None

    def _nombre_de(self, raiz: str) -> str:
        if self.mapa:
            u = self.mapa.resolver(raiz)
            if u.proyecto and nfc(u.proyecto.nombre) in self.nombres:
                return nfc(u.proyecto.nombre)
        base = os.path.basename(raiz)
        return self._por_clave.get(_clave(base)) or ", ".join(sorted(self.nombres))


def _real(ruta: str) -> str:
    """La ruta real, con los enlaces resueltos antes de cada «..» (realpath, no abspath: «enlace/..» no es «.»)."""
    r = os.path.expanduser(ruta)
    if not os.path.isabs(r):
        r = os.path.join(os.getcwd(), r)
    return nfc(real(r))


def _alcanza(pc: List[str], rc: List[str]) -> Optional[str]:
    """Si un patrón (sus carpetas; «**», cualquier número) puede nombrar la raíz o algo suyo («dentro»), o solo una
    carpeta que la contiene («arriba»)."""
    memo: dict = {}

    def m(i: int, j: int) -> Optional[str]:
        if (i, j) not in memo:
            if j == len(rc):
                r = "dentro"
            elif i == len(pc):
                r = "arriba"
            elif pc[i] == "**":
                a, b = m(i, j + 1), m(i + 1, j)
                r = "dentro" if "dentro" in (a, b) else (a or b)
            else:
                r = m(i + 1, j + 1) if fnmatch.fnmatchcase(rc[j], pc[i]) else None
            memo[(i, j)] = r
        return memo[(i, j)]
    return m(0, 0)


# --- Las rutas de una llamada de agy ---------------------------------------------------------------------------
SIEMPRE_RECURSIVAS = {"rg", "ag", "ack", "find", "fd", "fdfind", "tree", "du", "rsync", "tar", "zip", "7z", "cpio",
                      "rclone", "zipcloak"}
CON_R = {"grep", "egrep", "fgrep", "ls", "cp", "scp", "chmod", "chown", "chgrp", "diff", "rm", "mv"}
BUSQUEDAS = {"grep_search", "find_by_name", "code_search", "codebase_search"}
CAMBIAN_DE_CARPETA = {"cd", "pushd"}
ENLAZAN = {"ln", "link"}
OPCIONES_DE_CARPETA = ("-C", "-D", "--chdir", "--directory", "--cwd", "--prefix", "--work-tree", "--git-dir")
# Las que siguen enlaces al recorrer carpetas: las letras de sus opciones cortas y sus opciones largas que lo hacen.
SIGUEN = {"rg": ("L", {"--follow"}), "ag": ("f", {"--follow"}), "ack": ("", {"--follow"}),
          "fd": ("L", {"--follow"}), "fdfind": ("L", {"--follow"}),
          "grep": ("RS", {"--dereference-recursive"}), "egrep": ("RS", {"--dereference-recursive"}),
          "fgrep": ("RS", {"--dereference-recursive"}), "cp": ("L", {"--dereference"}),
          "tar": ("hL", {"--dereference"}), "rsync": ("Lk", {"--copy-links", "--copy-dirlinks", "--copy-unsafe-links"}),
          "du": ("L", {"--dereference"}), "ls": ("L", {"--dereference"}), "tree": ("l", set()),
          "cpio": ("L", {"--dereference"}), "rclone": ("L", {"--copy-links"}), "chmod": ("L", set()),
          "chown": ("L", set()), "chgrp": ("L", set()), "scp": ("r", set()), "diff": ("r", {"--recursive"})}
CASA = re.compile(r"^(\$HOME|\$\{HOME\})(?=/|$)")
PWD = re.compile(r"^(\$PWD|\$\{PWD\}|\$\(pwd( -[LP])?\)|`pwd( -[LP])?`)(?=/|$)")   # $PWD, $(pwd), `pwd`
COMODIN = re.compile(r"[*?\[]")
SUSTITUCION = re.compile(r"\$\([^()]*\)|`[^`]*`|\$\{[^}]*\}|\$[A-Za-z_][A-Za-z0-9_]*|\$[0-9@*#?$!-]")
LLAVES = re.compile(r"\{([^{}]*)\}")


def puerta(argv: List[str]) -> int:
    """«agentes puerta agy <ruta>…»: 0 si agy puede trabajar con todas (sin la ruta, la carpeta actual); 1 si alguna es
    de un proyecto de «sin_agy» o los contiene; 2 si no se puede saber. La consulta el plugin agy antes de lanzar un
    trabajo, una revisión o una pregunta (~/.config/agy-plugin/gate.json, que pone «agentes sincronizar»). Salvo en
    una pregunta (AGY_GATE_ACTION ask o continue, sin herramientas), busca también enlaces de dentro hacia ellas."""
    from .maquina import cargar
    if not argv or argv[0] != "agy":
        print("uso: agentes puerta agy [<ruta>…]", file=sys.stderr)
        return 2
    rutas = argv[1:] or [os.getcwd()]
    accion = os.environ.get("AGY_GATE_ACTION", "")        # la pone el plugin: exec, review, ask…
    try:
        vetadas = Vetadas(cargar())
        for r in rutas:
            p = vetadas.de(r) or vetadas.contiene(r)
            if p:
                print(f"RGPD: en esta máquina agy no trabaja con «{p}» (sin_agy en maquina.conf), y {r} es suya o "
                      "las contiene.", file=sys.stderr)
                return 1
        if vetadas and accion not in ("ask", "continue"):  # una pregunta suelta no usa herramientas
            for r in rutas:
                hallado = os.path.isdir(r) and vetadas.enlace_dentro(r)
                if hallado:
                    print(f"RGPD: en esta máquina agy no trabaja con «{hallado[1]}» (sin_agy en maquina.conf), y "
                          f"{hallado[0]} es un enlace que lleva (quizá en cadena) a sus carpetas: quítalo o dale a agy "
                          "otra carpeta.", file=sys.stderr)
                    return 1
    except Exception as e:  # noqa: BLE001 — sin saberlo, no se deja
        print(f"agentes puerta: {e}", file=sys.stderr)
        return 2
    return 0


def sigue_enlaces(tokens: List[str]) -> bool:
    """¿Esta orden sigue los enlaces de las carpetas que recorre (rg -L, grep -R, find -L, cp -L, tar -h, zip…)?"""
    if not tokens:
        return False
    o = os.path.basename(tokens[0])
    resto = list(itertools.takewhile(lambda t: t != "--", tokens[1:]))
    cortas = [t[1:] for t in resto if re.match(r"^-[A-Za-z]+$", t)]
    if o == "find":
        return any(t in ("-L", "-follow") for t in resto)
    if o == "zip":                                   # zip sigue los enlaces salvo con -y
        return not any("y" in c for c in cortas) and "--symlinks" not in resto
    if o == "7z":
        return "-snl" not in resto
    if o not in SIGUEN:
        return False
    letras, largas = SIGUEN[o]
    return any(t.split("=", 1)[0] in largas for t in resto) or any(l in c for c in cortas for l in letras)


# Las que toman el patrón del primer argumento suelto, si no va en -e o -f: sin una ruta detrás, recorren su carpeta.
# De cada una, las letras de sus opciones cortas que llevan valor (de más no importa: se mira también la carpeta) y
# las que dan el patrón. Una opción larga sin «=» que no está en LARGAS_SIN_VALOR se toma por una que lleva su valor
# aparte, por la misma razón; las de LARGAS_SIN_VALOR no llevan valor en ninguna de ellas.
PATRON_PRIMERO = {"rg": ("ABCdEefgjMmrTt", "ef"), "grep": ("ABCDdefm", "ef"), "egrep": ("ABCDdefm", "ef"),
                  "fgrep": ("ABCDdefm", "ef"), "ag": ("ABCGgmpW", ""), "ack": ("ABCgmpTt", ""),
                  "fd": ("CcdEejoStXx", ""), "fdfind": ("CcdEejoStXx", "")}
DAN_EL_PATRON = {"--regexp", "--file"}                  # las de rg y grep
LARGAS_SIN_VALOR = {"--follow", "--hidden", "--ignore-case", "--smart-case", "--fixed-strings", "--word-regexp",
                    "--invert-match", "--files-with-matches", "--count", "--line-number", "--no-ignore", "--recursive",
                    "--dereference-recursive", "--files"}


def recorre_su_carpeta(tokens: List[str]) -> bool:
    """¿Puede esta orden recorrer su carpeta, porque no se le da ninguna ruta? Las de PATRON_PRIMERO con un solo
    argumento suelto, el patrón, o ninguno si el patrón va en -e o -f. Ante la duda (el -x de fd, que se lleva lo que
    sigue, o una opción larga que no se conoce), sí."""
    o = os.path.basename(tokens[0]) if tokens else ""
    if o not in PATRON_PRIMERO:
        return False
    con_valor, del_patron = PATRON_PRIMERO[o]
    sueltos, con_patron, i = 0, False, 1
    while i < len(tokens):
        t = tokens[i]
        i += 1
        if t == "--":
            sueltos += len(tokens) - i
            break
        if t.startswith("--"):
            nombre = t.split("=", 1)[0]
            if nombre in ("--exec", "--exec-batch"):
                return True
            con_patron = con_patron or (bool(del_patron) and nombre in DAN_EL_PATRON)
            if "=" not in t and nombre not in LARGAS_SIN_VALOR:
                i += 1
        elif t.startswith("-") and t != "-":
            for k, letra in enumerate(t[1:]):
                if letra in con_valor:
                    if o.startswith("fd") and letra in "xX":
                        return True
                    con_patron = con_patron or letra in del_patron
                    if k == len(t) - 2:                # el valor va aparte
                        i += 1
                    break
        else:
            sueltos += 1
    return sueltos < (1 if con_patron else 2)


def _carpetas_de_opciones(palabras: List[str]) -> List[str]:
    """Las carpetas de «-C dir», «--directory=dir»…: git, env, tar, make y sudo trabajan desde ellas."""
    salida = []
    for i, t in enumerate(palabras):
        if t in OPCIONES_DE_CARPETA and i + 1 < len(palabras):
            salida.append(palabras[i + 1])
        elif "=" in t and t.split("=", 1)[0] in OPCIONES_DE_CARPETA:
            salida.append(t.split("=", 1)[1])
        elif re.match(r"^-C[^-]", t):                   # make -Cdir
            salida.append(t[2:])
    return salida


def recursiva(tokens: List[str]) -> bool:
    """¿Esta orden mira dentro de las carpetas que nombra (grep -r, rg, find, cp -a, tar…)?"""
    if not tokens:
        return False
    o = os.path.basename(tokens[0])
    if o in SIEMPRE_RECURSIVAS:
        return True
    if o not in CON_R:
        return False
    for t in tokens[1:]:
        if t == "--":
            break
        if t.startswith("--recursive") or t.startswith("--directories=r") or t in ("-d", "--archive"):
            return True
        if re.match(r"^-[A-Za-z]+$", t) and ("r" in t or "R" in t or (o == "cp" and "a" in t)):
            return True
    return False


def parece_ruta(texto: str) -> bool:
    t = texto.strip()
    return bool(t) and (t in (".", "..") or t.startswith(("/", "~", "$HOME", "${HOME}", "file:")) or "/" in t)


def candidato(texto: str, cwd: str) -> Optional[Tuple[bool, str]]:
    """(es_patron, ruta absoluta) de un argumento, sin normalizar (los enlaces y los «..» los resuelve Vetadas), o
    None si no se sabe de dónde parte: si empieza por una variable o una sustitución («$X/a», la limitación de
    siempre). Lo que la shell aún cambiaría se mira como comodines: unas llaves con comas («~/dev/{a,b}/x» →
    «~/dev/*/x»; con «/» dentro, «**») y una variable o una sustitución en medio («~/$X/a» → «~/**/a»)."""
    t = CASA.sub(lambda _m: os.path.expanduser("~"), texto.strip())
    if cwd:
        t = PWD.sub(lambda _m: cwd, t)
    if t[:5].lower() == "file:":
        t = re.sub(r"^file://(localhost)?", "", t, flags=re.I)
    if t.startswith("~"):
        t = os.path.expanduser(t)
        if t.startswith("~"):
            return None
    if not t or "\0" in t or t.startswith(("$", "`")):
        return None
    t = SUSTITUCION.sub("**", t)
    while True:
        nuevo = LLAVES.sub(lambda m: (("**" if "/" in m.group(1) else "*")
                                      if ("," in m.group(1) or ".." in m.group(1)) else m.group(0)), t)
        if nuevo == t:
            break
        t = nuevo
    if re.search(r"\{[^}]*,", t):                           # llaves que no se dejan partir: todo lo de en medio
        t = t[:t.index("{")] + "**" + t[t.rindex("}") + 1:] if "}" in t[t.index("{"):] else t
    if not os.path.isabs(t):
        if not cwd:
            return None
        t = os.path.join(cwd, t)
    return bool(COMODIN.search(t)), t
