"""La ficha de la máquina: Cerebro/maquinas/<id>.md.

Cada máquina opera distinto, así que el Cerebro guarda una ficha por máquina. La parte de datos
(sistema, rutas, qué cuenta usa cada carpeta, CLIs y kits) la genera «agentes maquina --escribir»
entre dos marcas. Lo de fuera de las marcas (las notas) se escribe a mano y nunca se pisa.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from typing import Dict, List, Optional, Tuple

from .maquina import AGENTES, GCUENTAS_CONF, Maquina, leer_directivas
from .util import bonita, leer_texto

INICIO = "<!-- agentes:ficha:inicio · la genera «agentes maquina --escribir»; lo de fuera de las marcas es a mano -->"
FIN = "<!-- agentes:ficha:fin -->"

NOTAS_NUEVAS = """
## Notas (a mano)

- Qué tiene de especial esta máquina y lo que un agente no debe olvidar aquí.
"""

# (orden, cómo sacar la versión). Las que tardan (gcloud) llevan su propio tiempo máximo.
HERRAMIENTAS: List[Tuple[str, List[str], int]] = [
    ("claude", ["claude", "--version"], 10),
    ("agy", ["agy", "--version"], 10),
    ("codex", ["codex", "--version"], 10),
    ("gws", ["gws", "--version"], 10),
    ("gcloud", ["gcloud", "--version"], 25),
    ("clasp", ["clasp", "--version"], 10),
    ("node", ["node", "--version"], 5),
    ("python3", ["python3", "--version"], 5),
]
KITS = ("harness-jump", "gws-cuentas", "graphify-global")


def ruta_ficha(maquina: Maquina) -> Optional[str]:
    if not maquina.cerebro:
        return None
    return os.path.join(maquina.cerebro, "maquinas", f"{maquina.id}.md")


def _version(orden: List[str], tope: int) -> Optional[str]:
    if not shutil.which(orden[0]):
        return None
    try:
        r = subprocess.run(orden, capture_output=True, text=True, timeout=tope, cwd=os.path.expanduser("~"),
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return "?"
    linea = ((r.stdout or r.stderr or "").strip().splitlines() or ["?"])[0]
    return linea.replace("(Claude Code)", "").strip()


def _sistema() -> str:
    os_release = leer_texto("/etc/os-release") or ""
    nombre = next((l.split("=", 1)[1].strip('"') for l in os_release.splitlines() if l.startswith("PRETTY_NAME=")),
                  platform.system())
    if platform.system() == "Darwin":
        nombre = f"macOS {platform.mac_ver()[0]}"
    crostini = os.path.exists("/opt/google/cros-containers") or os.path.exists("/mnt/chromeos")
    base = "ChromeOS con Linux (Crostini) · " if crostini else ""
    return f"{base}{nombre} · {platform.machine()} · usuario {os.environ.get('USER') or os.getlogin()}"


def cuentas_por_carpeta() -> Tuple[List[Tuple[str, str]], Optional[str], Optional[str], Dict[str, str]]:
    """De la conf de gws-cuentas: [(carpeta, cuenta)], cuenta por defecto, conectores y id → email."""
    ruta = os.environ.get("GCUENTAS_CONF") or os.path.expanduser(GCUENTAS_CONF)
    emails: Dict[str, str] = {}
    reglas: List[Tuple[str, str]] = []
    defecto = conectores = None
    for c in leer_directivas(ruta):
        if c[0] == "cuenta" and len(c) > 2:
            emails[c[1]] = c[2]
        elif c[0] == "ruta" and len(c) > 2:
            reglas.append((c[1], c[2]))
        elif c[0] == "defecto" and len(c) > 1:
            defecto = c[1]
        elif c[0] == "conectores" and len(c) > 1:
            conectores = c[1]
    return reglas, defecto, conectores, emails


def generar(maquina: Maquina, versiones: bool = True) -> str:
    """El bloque de datos de la ficha (con sus marcas)."""
    s: List[str] = [INICIO, ""]
    s.append(f"- **Sistema:** {_sistema()}")
    if maquina.drive:
        s.append(f"- **Drive:** `{maquina.drive}` · Unidades en `{maquina.compartidas}` · My Drive en `{maquina.mydrive}`")
    elif maquina.compartidas:
        # La Mac: un montaje por cuenta, y cada Unidad en el de la cuenta con la que trabaja (H7).
        fijas = " · cada Unidad, en su montaje canónico:" if maquina.unidades_fijas else ""
        s.append(f"- **Drive:** un montaje por cuenta · Unidades en `{maquina.compartidas}` · "
                 f"My Drive en `{maquina.mydrive}`{fijas}")
    for nombre, ruta in sorted(maquina.unidades_fijas.items()):
        s.append(f"  - {nombre}: `{ruta}`")
    s.append(f"- **Cerebro:** `{maquina.cerebro}` · **taller:** `{bonita(maquina.dev)}`")
    s.append(f"- **Mantiene la Drive** (crea los AGENTS.md que faltan, los índices): {'sí' if maquina.mantenedora else 'no'}")
    solo = [a for a in maquina.agentes if maquina.solo_en_encargos(a)]
    s.append(f"- **Agentes que se permiten aquí:** {', '.join(maquina.agentes)}"
             + (f" ({', '.join(solo)}, solo en encargos de Claude)" if solo else ""))
    if maquina.permite("agy") and maquina.sin_agy:
        s.append(f"- **agy no trabaja aquí con** (RGPD, `sin_agy`): {', '.join(maquina.sin_agy)}")

    reglas, defecto, conectores, emails = cuentas_por_carpeta()
    if emails:
        s += ["", "### Qué cuenta Google usa cada carpeta aquí", "",
              "Lo decide el shim de gws-cuentas en `~/.local/bin` en cada llamada (`gws`, `gcloud`, `gsutil`, `bq`,",
              "`clasp`), por el prefijo más largo; `gcuenta` dice cuál toca y por qué.", "",
              "| Carpeta | Cuenta |", "|---|---|"]
        for carpeta, cid in reglas:
            s.append(f"| `{carpeta}` | `{cid}` = {emails.get(cid, '?')} |")
        if defecto:
            s.append(f"| todo lo demás | `{defecto}` = {emails.get(defecto, '?')} (por defecto) |")
        if conectores:
            s += ["", f"Los conectores de claude.ai (Gmail, Drive, Calendar) son de {emails.get(conectores, conectores)} "
                      "y no siguen esta tabla."]
    else:
        s += ["", "### Cuentas Google", "", "Sin gws-cuentas en esta máquina: la cuenta la fija cada lanzador o el `env`."]

    if versiones:
        s += ["", "### Agentes y herramientas", "", "| Herramienta | Versión |", "|---|---|"]
        for nombre, orden, tope in HERRAMIENTAS:
            if nombre in AGENTES and not maquina.permite(nombre):
                s.append(f"| {nombre} | no se permite aquí |")   # G-3: ni se ejecuta para ver su versión
                continue
            v = _version(orden, tope)
            s.append(f"| {nombre} | {v if v else 'no instalado'} |")
    kits = [k for k in KITS if os.path.isdir(os.path.join(maquina.dev, k))]
    s += ["", f"**Kits** en `{bonita(maquina.dev)}`: {', '.join(kits) if kits else 'ninguno'}.", "", FIN]
    return "\n".join(s)


def fusionar(actual: Optional[str], maquina_id: str, bloque: str) -> str:
    """Pone el bloque generado en la ficha y deja intactas las notas a mano."""
    if not actual:
        return f"# Máquina «{maquina_id}»\n\n{bloque}\n{NOTAS_NUEVAS}"
    if INICIO in actual and FIN in actual:
        antes, resto = actual.split(INICIO, 1)
        _, despues = resto.split(FIN, 1)
        return antes + bloque + despues
    if INICIO in actual or FIN in actual:
        raise ValueError("la ficha tiene una marca de agentes sin su pareja; arréglala a mano")
    # Una ficha escrita a mano sin marcas: el bloque va después del título.
    lineas = actual.split("\n", 1)
    if lineas[0].startswith("# "):
        return lineas[0] + "\n\n" + bloque + "\n" + (lineas[1] if len(lineas) > 1 else "")
    return bloque + "\n\n" + actual
