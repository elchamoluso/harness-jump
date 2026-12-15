"""Quién es esta máquina y dónde tiene cada cosa: la Drive, las Unidades, el Cerebro y ~/dev.

Cada máquina opera distinto (qué cuenta usa cada carpeta, rutas de montaje, herramientas, qué agentes
se permiten), así que todo lo demás parte de aquí. La configuración vive en
~/.config/agentes/maquina.conf (no va al repo), una directiva por línea, campos separados por «|»:

    maquina|workstation                    id de la máquina (por defecto, el de gws-cuentas)
    drive|/mnt/shared/GoogleDrive          raíz del montaje de Google Drive
    compartidas|<ruta>                     carpeta con una subcarpeta por Unidad (defecto: <drive>/SharedDrives)
    mydrive|<ruta>                         la My Drive de la cuenta montada (defecto: <drive>/MyDrive)
    cerebro|<ruta>                         la Unidad «Cerebro» (defecto: <compartidas>/Cerebro)
    dev|~/dev                              el taller: los repos
    unidad|<Nombre>|<ruta>                 una Unidad que no está en <compartidas>/<Nombre> (en la Mac,
                                           cada Unidad tiene su montaje canónico)
    mantenedora|si                         esta máquina mantiene la Drive (crea AGENTS.md, índices…)
    agentes|claude                         los agentes que se permiten aquí (por defecto, claude,agy,codex; en
                                           la Mac, por G-3, solo claude): con los demás no se sincroniza nada
    solo_encargos|agy                      los agentes que aquí solo trabajan en encargos de Claude (de los de
                                           «agentes|», que tiene que llevar claude; hoy solo vale agy, con el
                                           plugin agy; p. ej., una Mac con
                                           G-3 y una excepción para él). De agy se sincronizan solo las reglas y
                                           los hooks (ni skills, ni MCP, ni figma-puente), y su cortafuegos niega
                                           todo fuera de un encargo y las herramientas MCP dentro
    sin_agy|ClientA,ClientBeta             los proyectos (nombres del mapa) con los que agy no trabaja aquí, por
                                           el RGPD: ni encargos en sus carpetas, ni herramientas que las tocan,
                                           ni su contexto en el hook (sin_agy.py)
    reglas_claude|<ruta>                   dónde van las reglas de Claude (defecto: ~/.claude/CLAUDE.md). Si ese
                                           archivo está en la Drive (la Mac enlaza ~/.claude al cerebro de la My
                                           Drive), va a uno local y el de la Drive lo importa con «@<ruta>»
    mcp_claude|manual                      el temporizador no registra solo los MCP de Claude que falten: solo
                                           avisa («agentes mcp claude --aplicar», con el OK del usuario). Defecto: auto
    sandbox_codex|apagar                   «sincronizar» apaga el sandbox de Codex en su config.toml global
                                           (sandbox_mode = "danger-full-access"), para cuando no arranca donde se
                                           trabaja, como en el montaje de la Drive. Defecto: respetar, que no lo toca

Nada de los agentes se escribe dentro de la Drive: otras máquinas leen esos mismos archivos.
"""

from __future__ import annotations

import os
import socket
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .util import es_dir, expandir, listar, nfc, procesos_dentro

CONF_DEFECTO = "~/.config/agentes/maquina.conf"
GCUENTAS_CONF = "~/.config/gws-cuentas/cuentas.conf"
# Dónde montan la Drive entornos ChromeOS conocidos: Crostini shared y ChromeOS native mount.
MONTAJES_CONOCIDOS = ("/mnt/shared/GoogleDrive", "/mnt/chromeos/GoogleDrive")
CLAVES = {"maquina", "drive", "compartidas", "mydrive", "cerebro", "dev", "mantenedora", "agentes", "reglas_claude",
          "mcp_claude", "sandbox_codex", "solo_encargos", "sin_agy"}
# sandbox_codex: lo que se escribe → lo que significa
SANDBOX_CODEX = {"respetar": "respetar", "keep": "respetar", "apagar": "apagar", "off": "apagar"}
NOMBRE_CEREBRO = "Cerebro"
AGENTES = ("claude", "agy", "codex")
CON_ENCARGOS = ("agy",)              # los que pueden trabajar en encargos de Claude (el plugin agy)
# Donde vive la Drive aunque maquina.conf no lo diga: montajes Linux/ChromeOS y Drive for Desktop en macOS.
RAICES_DRIVE = MONTAJES_CONOCIDOS + ("~/Library/CloudStorage",)
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def ruta_conf() -> str:
    return os.environ.get("AGENTES_MAQUINA_CONF") or os.path.expanduser(CONF_DEFECTO)


def leer_directivas(ruta: str) -> List[List[str]]:
    """Líneas «a|b|c» → [['a', 'b', 'c'], …], sin comentarios ni líneas vacías."""
    try:
        with open(ruta, encoding="utf-8") as f:
            lineas = f.read().splitlines()
    except OSError:
        return []
    salida = []
    for linea in lineas:
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        salida.append([c.strip() for c in linea.split("|")])
    return salida


def id_de_gcuentas() -> Optional[str]:
    ruta = os.environ.get("GCUENTAS_CONF") or os.path.expanduser(GCUENTAS_CONF)
    for campos in leer_directivas(ruta):
        if campos[0] == "maquina" and len(campos) > 1 and campos[1]:
            return campos[1]
    return None


def detectar_drive() -> Optional[str]:
    for c in MONTAJES_CONOCIDOS:
        if es_dir(os.path.join(c, "SharedDrives")):
            return c
    return None


@dataclass
class Maquina:
    id: str
    drive: Optional[str]
    compartidas: Optional[str]
    mydrive: Optional[str]
    cerebro: Optional[str]
    dev: str
    mantenedora: bool
    unidades_fijas: Dict[str, str] = field(default_factory=dict)
    conf: Optional[str] = None          # archivo leído, o None si todo salió por defecto
    errores: List[str] = field(default_factory=list)
    agentes: Tuple[str, ...] = AGENTES  # los que se permiten aquí (G-3)
    reglas_claude: Optional[str] = None
    mcp_claude: str = "auto"            # «manual»: el temporizador no registra MCP, solo avisa
    sandbox_codex: str = "respetar"     # «apagar»: sincronizar quita el sandbox de Codex (config.toml global)
    solo_encargos: Tuple[str, ...] = ()  # los que aquí solo trabajan en encargos de Claude (solo_encargos|agy)
    sin_agy: Tuple[str, ...] = ()        # los proyectos con los que agy no trabaja aquí (RGPD; p. ej., los de clientes)

    def permite(self, agente: str) -> bool:
        return agente in self.agentes

    def solo_en_encargos(self, agente: str) -> bool:
        return agente in self.solo_encargos and self.permite(agente)

    @property
    def mcp_auto(self) -> bool:
        return self.mcp_claude != "manual"

    @property
    def apaga_sandbox_codex(self) -> bool:
        return self.sandbox_codex == "apagar"

    def en_drive(self, ruta: str) -> bool:
        """¿La ruta, o el archivo al que lleva si es un symlink, está dentro de la Drive?"""
        real = nfc(os.path.realpath(os.path.expanduser(ruta)))
        raices = [self.drive, self.compartidas, self.mydrive, self.cerebro, *self.unidades_fijas.values(),
                  *(os.path.expanduser(r) for r in RAICES_DRIVE)]
        for r in raices:
            if r:
                base = nfc(os.path.realpath(r)).rstrip(os.sep)
                if real == base or real.startswith(base + os.sep):
                    return True
        return False

    def unidades(self) -> Dict[str, str]:
        """Nombre → ruta de cada Unidad de la Drive (sin el Cerebro). Las fijadas en la conf mandan."""
        salida: Dict[str, str] = {}
        if self.compartidas:
            for e in listar(self.compartidas):
                if e.name.startswith(".") or nfc(e.name) == NOMBRE_CEREBRO:
                    continue
                try:
                    if e.is_dir():
                        salida[e.name] = e.path
                except OSError:
                    continue
        # Las fijadas mandan también sobre el mismo nombre en otra forma Unicode: la Drive de la Mac lista
        # Ej.: carpeta en NFD en macOS y conf en NFC, para que no salga dos veces.
        for nombre, ruta in self.unidades_fijas.items():
            if nfc(nombre) != NOMBRE_CEREBRO:
                for otro in [n for n in salida if nfc(n) == nfc(nombre)]:
                    del salida[otro]
                salida[nombre] = ruta
        return dict(sorted(salida.items(), key=lambda kv: kv[0].casefold()))

    def drive_montada(self) -> bool:
        return bool(self.compartidas) and es_dir(self.compartidas)

    def fallo_drive(self) -> Optional[str]:
        """Por qué no responde la carpeta de las Unidades, o None si responde (o si no está, que es otra cosa
        y la dice «agentes doctor»). Cuando cae el montaje 9p de la Drive en ChromeOS, es «Transport endpoint
        is not connected»."""
        if not self.compartidas:
            return None
        try:
            os.listdir(self.compartidas)
        except FileNotFoundError:
            return None
        except OSError as e:
            return e.strerror or str(e)
        return None

    def aviso_drive(self) -> Optional[str]:
        """Si la Drive no responde, el error y qué procesos la retienen (para «agentes mantener» y «doctor»)."""
        error = self.fallo_drive()
        if not error:
            return None
        texto = f"la Drive no responde ({error})"
        procesos = procesos_dentro(self.drive or self.compartidas)
        if procesos:
            texto += ("; tienen su carpeta dentro, y pueden impedir que vuelva a montarse: "
                      + ", ".join(f"{n} (PID {p}{_desde(t)})" for p, n, t in procesos[:8])
                      + (f" y {len(procesos) - 8} más" if len(procesos) > 8 else "")
                      + ". Ciérralos si sobran y vuelve a compartir la Drive con Linux")
        return texto


def _desde(t: Optional[float]) -> str:
    if not t:
        return ""
    f = time.localtime(t)
    return f", desde el {f.tm_mday}-{MESES[f.tm_mon - 1]}"


def _agentes_de(datos: Dict[str, str], conf: str, errores: List[str]) -> Tuple[Tuple[str, ...], Tuple[str, ...]]:
    """Los agentes que se permiten («agentes|») y los que solo trabajan en encargos de Claude («solo_encargos|»), con
    sus errores en «errores». Lo usan cargar() y «agentes init», que no escribe una configuración que no case."""
    agentes = AGENTES
    if "agentes" in datos:
        pedidos = tuple(a.strip().lower() for a in datos["agentes"].split(",") if a.strip())
        malos = [a for a in pedidos if a not in AGENTES]
        if malos:
            errores.append(f"{conf}: «agentes» no conoce {', '.join(malos)} (son {', '.join(AGENTES)})")
        agentes = tuple(a for a in AGENTES if a in pedidos) or AGENTES
    solo_encargos: Tuple[str, ...] = ()
    if "solo_encargos" in datos:
        pedidos = tuple(a.strip().lower() for a in datos["solo_encargos"].split(",") if a.strip())
        malos = [a for a in pedidos if a not in CON_ENCARGOS]
        if malos:
            errores.append(f"{conf}: «solo_encargos» no vale para {', '.join(malos)} (solo para "
                           f"{', '.join(CON_ENCARGOS)})")
        fuera = [a for a in pedidos if a in CON_ENCARGOS and a not in agentes]
        if fuera:
            errores.append(f"{conf}: «solo_encargos» pide {', '.join(fuera)}, que no está en «agentes»")
        solo_encargos = tuple(a for a in CON_ENCARGOS if a in pedidos and a in agentes)
        if solo_encargos and "claude" not in agentes:
            # Los encargos los da Claude (el plugin agy): sin Claude, agy se quedaría sin ninguno y sin nada más.
            errores.append(f"{conf}: «solo_encargos» necesita «claude» en «agentes»: los encargos los da Claude, "
                           "con el plugin agy")
    return agentes, solo_encargos


def errores_de_agentes(agentes: Optional[str], solo_encargos: Optional[str], donde: str = "maquina.conf") -> List[str]:
    """Lo que estaría mal en esas líneas «agentes|» y «solo_encargos|» (None: la línea no va)."""
    errores: List[str] = []
    datos = {k: v for k, v in (("agentes", agentes), ("solo_encargos", solo_encargos)) if v}
    _agentes_de(datos, donde, errores)
    return errores


def cargar() -> Maquina:
    conf = ruta_conf()
    datos: Dict[str, str] = {}
    fijas: Dict[str, str] = {}
    errores: List[str] = []
    leida = os.path.exists(conf)
    for n, campos in enumerate(leer_directivas(conf), 1):
        clave = campos[0]
        if clave == "unidad":
            if len(campos) < 3 or not campos[1] or not campos[2]:
                errores.append(f"{conf}: «unidad» necesita nombre y ruta (unidad|<Nombre>|<ruta>)")
                continue
            fijas[campos[1]] = expandir(campos[2]) or campos[2]
        elif clave in CLAVES:
            if len(campos) < 2 or not campos[1]:
                errores.append(f"{conf}: «{clave}» sin valor")
                continue
            datos[clave] = campos[1]
        else:
            errores.append(f"{conf}: directiva desconocida «{clave}»")

    agentes, solo_encargos = _agentes_de(datos, conf, errores)
    sin_agy = tuple(nfc(n.strip()) for n in datos.get("sin_agy", "").split(",") if n.strip())
    mcp_claude = datos.get("mcp_claude", "auto").lower()
    if mcp_claude not in ("auto", "manual"):
        errores.append(f"{conf}: «mcp_claude» es auto o manual, no «{mcp_claude}»")
        mcp_claude = "auto"
    pedido = datos.get("sandbox_codex", "respetar").lower()
    sandbox_codex = SANDBOX_CODEX.get(pedido)
    if sandbox_codex is None:
        errores.append(f"{conf}: «sandbox_codex» es respetar o apagar, no «{pedido}»")
        sandbox_codex = "respetar"
    drive = expandir(datos.get("drive")) or detectar_drive()
    compartidas = expandir(datos.get("compartidas")) or (os.path.join(drive, "SharedDrives") if drive else None)
    mydrive = expandir(datos.get("mydrive")) or (os.path.join(drive, "MyDrive") if drive else None)
    cerebro = expandir(datos.get("cerebro")) or (
        os.path.join(compartidas, NOMBRE_CEREBRO) if compartidas else None
    )
    return Maquina(
        id=datos.get("maquina") or id_de_gcuentas() or socket.gethostname(),
        drive=drive,
        compartidas=compartidas,
        mydrive=mydrive,
        cerebro=cerebro,
        dev=expandir(datos.get("dev", "~/dev")) or os.path.expanduser("~/dev"),
        mantenedora=datos.get("mantenedora", "no").lower() in ("si", "sí", "yes", "1", "true"),
        unidades_fijas=fijas,
        conf=conf if leida else None,
        errores=errores,
        agentes=agentes,
        reglas_claude=expandir(datos.get("reglas_claude")),
        mcp_claude=mcp_claude,
        sandbox_codex=sandbox_codex,
        solo_encargos=solo_encargos,
        sin_agy=sin_agy,
    )
