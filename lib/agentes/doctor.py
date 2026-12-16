"""«agentes doctor»: ¿está bien montado harness-jump en esta máquina?

Cada línea es ✓ (bien), ✗ (fallo), ⚠ (aviso) o · (información). Cada ✗ y cada ⚠ dicen qué ejecutar o qué hacer
para arreglarlo («→ …»). Solo los ✗ cuentan como fallo. Con --json sale lo mismo para un script o una CI.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import sys
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

from . import KIT, claude, codex, generar, instalar, mcp, surface, validar, version, versiones
from .ficha import ruta_ficha
from .maquina import Maquina, ruta_conf
from .util import bonita, leer_texto


class Linea(NamedTuple):
    simbolo: str                    # ✓ | ✗ | ⚠ | ·
    texto: str
    remedio: Optional[str] = None   # la orden o el paso que lo arregla


ESTADOS = {"✓": "ok", "✗": "fallo", "⚠": "aviso", "·": "info"}
SINCRONIZAR = "agentes sincronizar"


def bien(texto: str) -> Linea:
    return Linea("✓", texto)


def fallo(texto: str, remedio: str) -> Linea:
    return Linea("✗", texto, remedio)


def aviso(texto: str, remedio: Optional[str]) -> Linea:
    return Linea("⚠", texto, remedio)


def info(texto: str, remedio: Optional[str] = None) -> Linea:
    return Linea("·", texto, remedio)


def _version_probada(agente: str, v: Optional[str], texto_ok: str) -> Linea:
    """✓ con la versión, o ⚠ si no es de las probadas (no es un fallo: es lo primero que mirar si algo no va)."""
    nota = versiones.aviso(agente, v)
    if nota:
        return aviso(nota, "puede ir bien; si algo falla, mira esto primero y dilo en un issue con «agentes doctor --json»")
    return bien(texto_ok)


def _desde_un_clon() -> bool:
    """¿Corre desde un clon del repo (con install.sh y modules/)? Instalado como paquete (pipx), KIT es la copia que
    va en el wheel, sin ellos: un remedio no puede nombrarlos ahí."""
    return os.path.isfile(os.path.join(KIT, "install.sh"))


def _modulo_opcional(modulo: str) -> str:
    """Cómo se instala un módulo opcional: desde este clon o, si se instaló el paquete, desde un clon del repo."""
    if os.path.isfile(os.path.join(KIT, "modules", modulo, "install.sh")):
        return f"bash {bonita(os.path.join(KIT, 'modules', modulo, 'install.sh'))}"
    return f"desde un clon del repo, bash modules/{modulo}/install.sh"


def _instalacion(maquina: Maquina) -> List[Linea]:
    s: List[Linea] = [bien(f"harness-jump {version()} en {bonita(KIT)}")]
    if sys.version_info >= (3, 9):
        s.append(bien(f"Python {sys.version.split()[0]}"))
    else:
        s.append(fallo(f"Python {sys.version.split()[0]}: hace falta 3.9 o más", "instala Python 3.9 o más"))
    enlace = os.path.expanduser("~/.local/bin/agentes")
    destino = os.path.join(KIT, "bin", "agentes")
    en_path = shutil.which("agentes")
    if os.path.islink(enlace) and os.path.realpath(enlace) == os.path.realpath(destino):
        s.append(bien(f"«agentes» → {bonita(destino)}"))
    elif en_path and os.path.exists(enlace):
        s.append(bien(f"«agentes» en el PATH ({bonita(en_path)})"))
    elif en_path:
        # Los hooks y el temporizador que escribe «agentes sincronizar» lo llaman por esa ruta fija.
        s.append(aviso(f"«agentes» está en el PATH ({bonita(en_path)}), pero no en ~/.local/bin, que es donde lo "
                       "llaman los hooks y el temporizador", f"ln -sf {en_path} ~/.local/bin/agentes"))
    elif _desde_un_clon():
        s.append(fallo("«agentes» no está en el PATH",
                       f"./install.sh desde {bonita(KIT)}, o «pipx install {bonita(KIT)}»"))
    else:
        s.append(fallo("«agentes» no está en el PATH",
                       "pipx ensurepath, y abre otra terminal (o añade al PATH la carpeta donde pipx deja «agentes»)"))
    if maquina.conf:
        s.append(bien(f"máquina «{maquina.id}» ({bonita(maquina.conf)})"))
    else:
        s.append(aviso(f"sin {bonita(ruta_conf())}: uso los valores por defecto (máquina «{maquina.id}»)",
                       "agentes init --drive <carpeta> (Google Drive o una carpeta local)"))
    for e in maquina.errores:
        s.append(fallo(e, f"corrige esa línea de {bonita(maquina.conf or ruta_conf())}"))
    return s


def _drive(maquina: Maquina) -> List[Linea]:
    s: List[Linea] = []
    caida = maquina.aviso_drive()
    if caida:
        s.append(fallo(caida, "cierra esos procesos o vuelve a montar la Drive; después, «agentes doctor»"))
    elif maquina.drive_montada():
        s.append(bien(f"Drive montada en {maquina.drive or maquina.compartidas} ({len(maquina.unidades())} Unidades)"))
    else:
        # «drive|» solo, sin «compartidas|», busca las Unidades en <drive>/SharedDrives: una carpeta local necesita
        # las dos líneas (es lo que escribe «agentes init --drive <carpeta>»).
        s.append(fallo(f"no encuentro la carpeta de las Unidades ({bonita(maquina.compartidas or '?')})",
                       "monta Google Drive o, si trabajas en una carpeta local, pon en maquina.conf «drive|<carpeta>» "
                       "y «compartidas|<carpeta>»"))
    cerebro_ok = bool(maquina.cerebro and os.path.isdir(maquina.cerebro))
    if cerebro_ok:
        s.append(bien(f"Unidad Cerebro en {maquina.cerebro}"))
    else:
        s.append(aviso(f"no encuentro la Unidad Cerebro ({bonita(maquina.cerebro or '?')}): sin ella no hay reglas "
                       "comunes ni catálogo de MCP", "agentes init --brain-template la crea a partir de la plantilla"))
    rf = ruta_ficha(maquina)
    if rf and os.path.isfile(rf):
        s.append(bien(f"ficha de esta máquina: Cerebro/maquinas/{maquina.id}.md"))
    elif cerebro_ok:
        s.append(fallo(f"falta la ficha Cerebro/maquinas/{maquina.id}.md", "agentes maquina --escribir"))
    return s


def _reglas(maquina: Maquina) -> List[Linea]:
    if not (maquina.cerebro and os.path.isfile(os.path.join(maquina.cerebro, "AGENTS.md"))):
        return [aviso("sin Cerebro/AGENTS.md: no hay reglas comunes que generar",
                      "agentes init --brain-template, o escribe tu Cerebro/AGENTS.md")]
    s: List[Linea] = []
    estado = generar.al_dia(maquina)
    for agente, ok in estado.items():
        ruta = bonita(generar.destino(agente, maquina))
        if ok:
            s.append(bien(f"{agente}: {ruta} generado y al día"))
        elif ok is None:
            s.append(fallo(f"{agente}: {ruta} no está generado", SINCRONIZAR))
        else:
            s.append(fallo(f"{agente}: {ruta} desfasado respecto al Cerebro", SINCRONIZAR))
    # Con reglas_claude en otro archivo, Claude Code solo las lee si su CLAUDE.md las importa.
    reglas = generar.destino("claude", maquina)
    claude_md = os.path.join(claude.dir_claude(), "CLAUDE.md")
    if "claude" in estado and os.path.realpath(reglas) != os.path.realpath(claude_md):
        if _importa(claude_md, reglas):
            s.append(bien(f"claude: {bonita(claude_md)} importa {bonita(reglas)}"))
        else:
            s.append(fallo(f"claude: {bonita(claude_md)} no importa {bonita(reglas)}, así que Claude Code no lee "
                           "esas reglas", f"pon en {bonita(claude_md)} una línea «@{bonita(reglas)}»"))
    return s


_VALLA = re.compile(r"\s*(`{3,}|~{3,})")
_EN_LINEA = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)


def _sin_codigo(texto: str) -> str:
    """«texto» sin el código de Markdown, donde Claude Code no lee importaciones: los bloques entre vallas de ``` o de
    ~~~ (las cierra una valla del mismo carácter y al menos igual de larga) y el código en línea, que puede seguir en la
    línea siguiente, pero no sale de su párrafo."""
    lineas, valla = [], ""
    for linea in texto.splitlines():
        m = _VALLA.match(linea)
        if valla:
            if m and m.group(1)[0] == valla[0] and len(m.group(1)) >= len(valla) and not linea[m.end():].strip():
                valla = ""
            lineas.append("")
        elif m and not (m.group(1)[0] == "`" and "`" in linea[m.end():]):
            valla = m.group(1)
            lineas.append("")
        else:
            lineas.append(linea)
    return "\n\n".join(_EN_LINEA.sub(" ", p) for p in re.split(r"\n[ \t]*\n", "\n".join(lineas)))


def _importa(ruta: str, objetivo: str, vistos: Optional[set] = None, saltos: int = 0) -> bool:
    """Si el archivo de memoria «ruta» importa «objetivo», como lo hace Claude Code: «@ruta» fuera del código,
    relativa a su archivo o con «~», directamente o a través de otros importados (hasta cinco saltos)."""
    vistos = set() if vistos is None else vistos
    real = os.path.realpath(ruta)
    if saltos > 5 or real in vistos:
        return False
    vistos.add(real)
    for linea in _sin_codigo(leer_texto(ruta) or "").splitlines():
        for palabra in linea.split():
            if len(palabra) < 2 or not palabra.startswith("@"):
                continue
            destino = os.path.join(os.path.dirname(ruta), os.path.expanduser(palabra[1:]))
            if os.path.realpath(destino) == os.path.realpath(objetivo):
                return True
            if os.path.isfile(destino) and _importa(destino, objetivo, vistos, saltos + 1):
                return True
    return False


def _version_claude() -> Optional[str]:
    b = claude.binario()
    if not b:
        return None
    destino = os.path.realpath(b)
    # El instalador nativo deja cada versión en …/versions/<versión>: el nombre ya la dice. Con nvm, la ruta también
    # lleva «/versions/» (…/versions/node/v22/…/cli.js), pero ahí hay que preguntársela.
    if os.path.basename(os.path.dirname(destino)) == "versions":
        v = versiones.de_texto(os.path.basename(destino))
        if v:
            return v
    return versiones.preguntar(b)


def _agentes(maquina: Maquina) -> List[Linea]:
    s: List[Linea] = []
    permitidos = ",".join(maquina.agentes)
    # Ninguno es obligatorio, tampoco Claude Code: el fallo es no tener ninguno de los que se permiten aquí.
    if not any(instalar.aqui(a, maquina) for a in maquina.agentes):
        s.append(fallo(f"ningún agente instalado de los que se permiten aquí (agentes|{permitidos}): el kit no tiene "
                       "a quién darle las reglas",
                       "instala uno y lanza «agentes sincronizar»: Claude Code, con «curl -fsSL "
                       "https://claude.ai/install.sh | bash»; Codex, con «npm i -g @openai/codex --prefix "
                       "~/.local/opt/codex»; o agy, la Antigravity CLI de Google"))
    if not maquina.permite("claude"):
        s.append(info(f"Claude Code no se permite en esta máquina (agentes|{permitidos})"))
    elif instalar.instalado("claude"):
        v = _version_claude()
        s.append(_version_probada("claude", v, f"Claude Code {v or '?'}"))
    else:
        # Opcional, como agy y Codex: sin Claude Code, el kit no le escribe nada, y lo monta cuando se instale.
        s.append(info("Claude Code no está instalado (es opcional)",
                      "si lo quieres: «curl -fsSL https://claude.ai/install.sh | bash» (o «brew install --cask "
                      "claude-code»), entra una vez con «claude» y lanza «agentes sincronizar»"))
    if not maquina.permite("agy"):
        s.append(info("agy no se permite en esta máquina"))
    elif shutil.which("agy"):
        v = versiones.preguntar(shutil.which("agy") or "agy")    # solo si se permite: si no, ni se ejecuta
        solo = " (solo en encargos de Claude)" if maquina.solo_en_encargos("agy") else ""
        s.append(_version_probada("agy", v, f"agy {v or '?'} en el PATH{solo}"))
    elif instalar.agy_instalado():
        s.append(aviso("agy no está en el PATH",
                       f"ponlo en el PATH, o quítalo de «agentes|{','.join(maquina.agentes)}» en maquina.conf"))
    else:
        # Opcional, como Codex: sin agy, el kit no le escribe nada, y lo monta cuando se instale.
        s.append(info("agy no está instalado (es opcional)",
                      f"si no lo vas a usar, quítalo de «agentes|{','.join(maquina.agentes)}» en maquina.conf"))
    if maquina.solo_en_encargos("agy") and not instalar.aqui("claude", maquina):
        s.append(aviso("solo_encargos|agy sin Claude Code: agy no recibe ningún encargo",
                       "instala Claude Code, o quita «solo_encargos|agy» de maquina.conf para que agy trabaje por su "
                       "cuenta"))
    elif maquina.solo_en_encargos("agy") and not instalar.plugin_agy():
        s.append(aviso("solo_encargos|agy sin el plugin agy en Claude Code: agy no recibe ningún encargo",
                       "en tu terminal: claude plugin marketplace add elchamoluso/agy-plugin-cc && claude plugin "
                       "install agy@agy-marketplace --scope user; después, /agy:setup en Claude Code"))
    for herramienta, para, modulo in (("gcuenta", "la cuenta de cada carpeta", "gws-cuentas"),
                                      ("grafo", "los grafos", "graphify-global")):
        if shutil.which(herramienta):
            s.append(bien(f"«{herramienta}» para {para}"))
        elif sys.platform == "darwin":
            s.append(info(f"sin «{herramienta}»: {modulo} es para Linux y ChromeOS"))
        else:
            s.append(aviso(f"sin «{herramienta}»: el contexto no dirá {para}", f"opcional: {_modulo_opcional(modulo)}"))
    return s


def credenciales() -> List[Tuple[str, str]]:
    """(agente, ruta) de los archivos donde guardan sus credenciales. El doctor solo mira sus permisos: no los abre."""
    gemini = instalar.dir_gemini()
    return [("Claude Code", os.path.join(claude.dir_claude(), ".credentials.json")),
            ("Claude Code", claude.ruta_claude_json()),
            ("Codex", os.path.join(codex.home_codex(), "auth.json")),
            ("Gemini CLI", os.path.join(gemini, "oauth_creds.json")),
            ("agy", os.path.join(gemini, "antigravity-cli", "mcp_oauth_tokens.json"))]


def _credenciales() -> List[Linea]:
    """⚠ por cada archivo de credenciales que no es solo del usuario (600). Avisa y nada más: el chmod lo decide él."""
    s: List[Linea] = []
    vistas = 0
    for agente, ruta in credenciales():
        try:
            modo = stat.S_IMODE(os.stat(ruta).st_mode)
        except OSError:
            continue
        vistas += 1
        if modo & 0o066:
            s.append(aviso(f"{agente}: {bonita(ruta)} no es solo tuya (permisos {modo:o}; lo seguro es 600)",
                           f"chmod 600 {bonita(ruta)}"))
    if not s:
        s.append(bien(f"las credenciales de los agentes solo las lees tú ({vistas} archivos)") if vistas else
                 info("no hay credenciales de los agentes en archivos (en macOS, Claude Code las guarda en el llavero)"))
    return s


def _hooks(maquina: Maquina) -> List[Linea]:
    s: List[Linea] = []
    h = claude.hooks()
    e = instalar.estado()
    con_claude = instalar.aqui("claude", maquina)      # sin Claude Code, nada suyo que mirar
    if con_claude:
        s.append(bien("Claude: hook SessionStart «agentes hook claude»") if e["hook_claude"]
                 else fallo("Claude: falta el hook SessionStart de agentes", SINCRONIZAR))
        s.append(bien("Claude: lee todos los AGENTS.md (claude-md-and-agents-md)") if e["modo_claude"]
                 else fallo("Claude: un CLAUDE.md de arriba le apaga los AGENTS.md", SINCRONIZAR))
    if not instalar.temporizador_posible():
        s.append(aviso("sin temporizador: aquí no hay launchd ni systemd de usuario, y nada pone al día las reglas solo",
                       "un cron que lance «agentes mantener» cada 2 h, o «agentes sincronizar» a mano cuando cambie "
                       "el Cerebro"))
    else:
        atasco = None if e["temporizador"] else instalar.temporizador_atascado()
        s.append(bien("temporizador agentes-mantener (cada 2 h y al arrancar)") if e["temporizador"]
                 else aviso(f"el temporizador agentes-mantener {atasco}", SINCRONIZAR) if atasco
                 else aviso("falta el temporizador agentes-mantener", SINCRONIZAR))
    if instalar.agy_aqui(maquina) and maquina.solo_en_encargos("agy"):
        s.append(bien("agy: hooks SessionStart y PreToolUse (el cortafuegos) en ~/.gemini/config/hooks.json")
                 if e["hook_agy"] else fallo("agy: le faltan sus hooks, y con ellos el cortafuegos", SINCRONIZAR))
        s.append(info("agy: solo en encargos de Claude (solo_encargos|agy): el cortafuegos niega todo fuera de ellos "
                      "y los MCP; sin skills, MCP del catálogo ni figma-puente"))
    elif instalar.agy_aqui(maquina):
        s.append(bien("agy: hooks SessionStart y PreToolUse (el cortafuegos) en ~/.gemini/config/hooks.json")
                 if e["hook_agy"] else fallo("agy: le faltan sus hooks", SINCRONIZAR))
        s.append(bien(f"agy: skills globales en su carpeta curada ({instalar.DIR_SKILLS_AGY})") if e["skills_agy"]
                 else fallo("agy: su carpeta curada de skills o skills.json, desfasados", SINCRONIZAR))
        if instalar.figma_por_puente(maquina):       # solo si el catálogo le da Figma a Codex o a Claude
            s.append(bien("agy: «figma-puente» para Figma, a través de Codex o de Claude") if e["puente_figma"]
                     else fallo("agy: falta ~/.local/bin/figma-puente", SINCRONIZAR))
    elif maquina.permite("agy"):
        if maquina.solo_en_encargos("agy"):
            que = "sus reglas y sus hooks, con el cortafuegos"
        else:
            que = "sus reglas, sus hooks, sus skills y sus MCP" + (
                ", y figma-puente" if instalar.figma_por_puente(maquina) else "")
        s.append(info(f"agy no está instalado aquí: cuando lo esté, «agentes sincronizar» le pone {que}"))
    else:
        s.append(info(f"agy no se permite en esta máquina (agentes|{','.join(maquina.agentes)})"))
    if maquina.permite("agy") and maquina.sin_agy:
        s += _sin_agy(maquina)
    if con_claude and any("graphify hook-guard" in c for c in h.get("PreToolUse", [])):
        s.append(aviso("Claude: siguen los avisos PreToolUse de graphify",
                       f"{_modulo_opcional('graphify-global')} los quita"))
    elif con_claude:
        s.append(bien("Claude: sin avisos de graphify antes de cada herramienta (a propósito)"))
    for ruta_hk, sup_nombre in (
        (os.path.join(claude.dir_claude(), "settings.json"), "claude") if con_claude else (None, ""),
        (os.path.join(instalar.dir_gemini(), "config", "hooks.json"), "agy") if instalar.agy_aqui(maquina) else (None, ""),
    ):
        if ruta_hk and os.path.isfile(ruta_hk):
            for prob in validar.check_hooks(ruta_hk, surface.get_surface(sup_nombre)):
                if prob.nivel == "error":
                    s.append(fallo(f"hooks inválidos en {bonita(ruta_hk)}: {prob.mensaje}",
                                   f"corrige ese archivo; los hooks del kit los rehace «{SINCRONIZAR}»"))
    return s


def _sin_agy(maquina: Maquina) -> List[Linea]:
    from . import sin_agy
    nombres = ", ".join(maquina.sin_agy)
    try:
        v = sin_agy.Vetadas(maquina)
        s: List[Linea] = [bien(f"agy: RGPD, nada con {nombres} (sin_agy): {len(v.raices)} carpetas")]
    except Exception as e:  # noqa: BLE001
        s = [fallo(f"agy: RGPD (sin_agy), sin saber qué carpetas son: {e}. Mientras, el cortafuegos lo niega todo",
                   "comprueba que la Drive responde; después, «agentes doctor»")]
    s.append(bien("plugin agy: la puerta de sin_agy en ~/.config/agy-plugin/gate.json")
             if instalar.puerta_plugin_agy(maquina) is None
             else fallo("plugin agy: le falta la puerta de sin_agy", SINCRONIZAR))
    return s


def _mcp(maquina: Maquina) -> List[Linea]:
    cat = mcp.catalogo(maquina)
    if cat is None and (mcp.ruta_catalogo(maquina) or maquina.fallo_drive()):     # está, pero no se deja leer
        return [fallo("no puedo leer el catálogo de MCP (Cerebro/mcp.json): mientras, los MCP de agy y de Codex "
                      "se quedan como están", "comprueba que la Drive responde y que Cerebro/mcp.json es JSON válido")]
    servidores = mcp.servidores_de(cat or {})
    if not servidores:
        return [info("sin catálogo de MCP (Cerebro/mcp.json)")]
    faltan = [x.nombre for x in servidores if not x.disponible]
    s: List[Linea] = [bien(f"catálogo Cerebro/mcp.json: {len(servidores)} servidores"
                           + (f" ({len(faltan)} sin instalar aquí: {', '.join(faltan)})" if faltan else ""))]
    huecos = mcp.huecos_claude(maquina) if instalar.aqui("claude", maquina) else None    # None: sin Claude Code
    if huecos:
        n = sum(len(c) for _, c in huecos)
        s.append(aviso(f"Claude: faltan {n} registro(s) de {len(huecos)} servidor(es)", "agentes mcp claude --aplicar"))
    elif huecos is not None:
        s.append(bien("Claude: registrados en las carpetas de su alcance que conoce"))
    # Si agy no se permite, no está instalado o va solo en encargos de Claude (sin MCP), ni se mira.
    if instalar.agy_aqui(maquina) and not maquina.solo_en_encargos("agy"):
        s.append(bien("agy: los del catálogo en ~/.gemini/config/mcp_config.json") if mcp.planear_agy(maquina) is None
                 else fallo("agy: mcp_config.json desfasado", SINCRONIZAR))
    return s


def _codex(maquina: Maquina) -> List[Linea]:
    if not maquina.permite("codex"):
        return [info(f"Codex no se permite en esta máquina (agentes|{','.join(maquina.agentes)})")]
    b = codex.real()
    if not b:
        return [info(f"Codex no está instalado (ni en {bonita(codex.prefijo())} ni en el PATH)",
                     "si lo quieres: npm i -g @openai/codex --prefix ~/.local/opt/codex, y «agentes sincronizar»")]
    v = codex.version()
    s: List[Linea] = [_version_probada("codex", v, f"Codex {v or '?'} ({bonita(b)})")]
    if codex.sin_tomllib():
        s.append(aviso(f"Python {sys.version.split()[0]} no trae tomllib: el kit no gestiona el config.toml de Codex",
                       "usa Python 3.11 o más para «agentes sincronizar»"))
    e = codex.estado(maquina)
    sandbox = "sin sandbox (sandbox_codex|apagar)" if maquina.apaga_sandbox_codex else "su sandbox, sin tocar"
    for clave, texto_bien, texto_mal in (
        ("shim", "«codex» → el shim del kit", "«codex» no es el shim del kit"),
        ("config", f"config.toml con las claves de agentes (cascada, sin memorias propias, MCP; {sandbox})",
         "config.toml desfasado"),
        ("mcp", "el shim enciende los MCP de cada carpeta (~/.config/agentes/mcp-codex.tsv)", "tabla de MCP del shim desfasada"),
        ("hook", "hook SessionStart en ~/.codex/hooks.json", "falta su hook SessionStart"),
        ("reglas", "reglas en ~/.codex/rules/agentes.rules", "reglas desfasadas"),
        ("skills", "skills globales en ~/.codex/skills", "skills desfasadas"),
    ):
        if e[clave] is None:
            continue                       # no se puede saber (config.toml sin tomllib): ya lo dice su aviso
        s.append(bien(texto_bien) if e[clave] else fallo(texto_mal, SINCRONIZAR))
    delante = shutil.which("codex")
    if e["shim"] and delante and os.path.realpath(delante) != os.path.realpath(os.path.join(KIT, "bin", "codex-shim")):
        s.append(aviso(f"«codex» en el PATH es {bonita(delante)}, no el shim del kit",
                       "pon ~/.local/bin delante en el PATH, en el archivo de tu shell (~/.zshrc o ~/.bashrc)"))
    ruta_hk_codex = os.path.join(codex.home_codex(), "hooks.json")
    if os.path.isfile(ruta_hk_codex):
        for prob in validar.check_hooks(ruta_hk_codex, surface.get_surface("codex")):
            if prob.nivel == "error":
                s.append(fallo(f"hooks inválidos en {bonita(ruta_hk_codex)}: {prob.mensaje}",
                               f"corrige ese archivo; el hook del kit lo rehace «{SINCRONIZAR}»"))
    confiado = codex.hook_confiado()
    if confiado:
        s.append(bien("el hook está confiado (si cambia, Codex pide confiarlo otra vez)"))
    elif confiado is False:
        s.append(aviso("el hook aún no está confiado", "abre «codex» y confía en él con /hooks (una vez)"))
    if os.path.isfile(os.path.join(codex.home_codex(), "auth.json")):
        s.append(bien("con sesión iniciada"))
    else:
        s.append(aviso("sin sesión", "codex login --device-auth, en la Terminal (es un paso tuyo)"))
    return s


def _guardian(maquina: Maquina) -> List[Linea]:
    """El guardián de las skills (guardian.py): si está SkillSpector, qué skills no pasan y las reglas de Claude.
    Solo lee: no escanea ni guarda nada."""
    from . import guardian
    s: List[Linea] = []
    e = instalar.estado()
    ajustes = os.path.join(claude.dir_claude(), "settings.json")
    a_mano = ("agentes skill reglas, y ponlas tú en tu settings.json, que está en la Drive (README.es.md, «Los "
              "ajustes de Claude en la Drive»)")
    if instalar.aqui("claude", maquina):
        s.append(bien("Claude: reglas «deny» del guardián (no instala skills, plugins ni MCP por su cuenta)")
                 if e["permisos_claude"] else fallo("Claude: le faltan las reglas «deny» del guardián",
                                                    a_mano if maquina.en_drive(ajustes) else SINCRONIZAR))
    if not guardian.activo():
        s.append(aviso("sin SkillSpector: no hay guardián, y las skills llegan a Codex y agy sin escanear",
                       _modulo_opcional("skillspector")))
        return s
    v = guardian.version_escaner()
    if v == guardian.VERSION_SKILLSPECTOR:
        s.append(bien(f"SkillSpector {v} ({bonita(guardian.binario())})"))
    else:
        s.append(aviso(f"SkillSpector {v or '?'}: el guardián espera la {guardian.VERSION_SKILLSPECTOR}",
                       _modulo_opcional("skillspector")))
    reg = guardian.Registro()
    malas: List[str] = []
    sin = 0
    for _, nombre, carpeta in guardian.instaladas_en_el_sistema():
        try:
            veredicto = reg.veredicto(guardian.huella(carpeta, reg))
        except guardian.Error:
            veredicto = "incompleto"
        if veredicto is None:
            sin += 1
        elif veredicto not in guardian.PASAN and veredicto != "aceptada":
            malas.append(nombre)
    if malas:
        s.append(aviso(f"{len(malas)} skills instaladas no pasan el guardián: {', '.join(sorted(malas)[:10])}"
                       + ("…" if len(malas) > 10 else ""),
                       "agentes skill revisar <nombre> dice por qué; para quedártela, tú en tu terminal: "
                       "agentes skill aceptar <nombre>"))
    if sin:
        s.append(aviso(f"{sin} skills sin escanear", "agentes skill revisar"))
    if not malas and not sin:
        s.append(bien("las skills instaladas pasan el guardián"))
    return s


def comprobar(maquina: Maquina) -> List[Tuple[str, List[Linea]]]:
    return [
        ("Instalación", _instalacion(maquina)),
        ("Drive", _drive(maquina)),
        ("Reglas globales", _reglas(maquina)),
        ("Agentes y kits", _agentes(maquina)),
        ("Credenciales de los agentes", _credenciales()),
        ("Hooks", _hooks(maquina)),
        ("Codex", _codex(maquina)),
        ("MCP", _mcp(maquina)),
        ("Guardián de skills", _guardian(maquina)),
    ]


def _cuenta(secciones: List[Tuple[str, List[Linea]]], simbolo: str) -> int:
    return sum(1 for _, lineas in secciones for linea in lineas if linea.simbolo == simbolo)


def texto(secciones: List[Tuple[str, List[Linea]]]) -> Tuple[str, int]:
    s: List[str] = []
    for titulo, lineas in secciones:
        s.append(f"{titulo}:")
        for linea in lineas:
            s.append(f"  {linea.simbolo} {linea.texto}")
            if linea.remedio and linea.simbolo != "✓":
                s.append(f"      → {linea.remedio}")
        s.append("")
    fallos, avisos = _cuenta(secciones, "✗"), _cuenta(secciones, "⚠")
    resumen = "Sin fallos." if fallos == 0 else f"{fallos} fallo(s)."
    s.append(resumen + (f" {avisos} aviso(s)." if avisos else ""))
    return "\n".join(s), fallos


def a_json(secciones: List[Tuple[str, List[Linea]]]) -> Dict[str, Any]:
    return {
        "version": version(),
        "fallos": _cuenta(secciones, "✗"),
        "avisos": _cuenta(secciones, "⚠"),
        "secciones": [
            {"titulo": titulo,
             "lineas": [{"estado": ESTADOS[linea.simbolo], "texto": linea.texto, "remedio": linea.remedio}
                        for linea in lineas]}
            for titulo, lineas in secciones
        ],
    }
