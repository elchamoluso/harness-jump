"""Una trampa de secretos antes de escribir en la Drive o en la memoria.

Busca claves y tokens con formas conocidas (prefijos de proveedores, cabeceras PEM, «Bearer …», JWT) para que el
kit no sea quien deje uno guardado en una carpeta compartida: el ledger los tacha, el reflector no escribe una nota
ni un EXPERIENCE.md que los lleve, y «agentes validar» avisa si ya hay alguno en el árbol del harness.

Solo reconoce formas con poco riesgo de falso positivo. Un secreto sin forma reconocible (una contraseña cualquiera)
no se ve: esto es una red, no una garantía.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, List, Tuple

# (tipo, patrón). Del más concreto al más general: sk-ant- antes que sk-.
PATRONES: Tuple[Tuple[str, "re.Pattern[str]"], ...] = tuple((tipo, re.compile(p)) for tipo, p in (
    ("clave privada PEM", r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"),
    ("clave de Anthropic", r"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    # Con al menos un dígito y 32 caracteres: un nombre como «sk-review-pull-requests» no es una clave.
    ("clave de OpenAI", r"\bsk-(?:proj-|svcacct-|admin-)?(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{32,}"),
    ("token de GitHub", r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{22,})"),
    ("clave de Google", r"\bAIza[0-9A-Za-z_-]{35}"),
    ("secreto OAuth de Google", r"\bGOCSPX-[A-Za-z0-9_-]{20,}"),
    ("token OAuth de Google", r"\bya29\.[0-9A-Za-z_-]{20,}"),
    ("clave de AWS", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("token de Slack", r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    ("clave de Stripe", r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}"),
    ("token de npm", r"\bnpm_[A-Za-z0-9]{36}\b"),
    ("token de Hugging Face", r"\bhf_[A-Za-z0-9]{30,}"),
    ("JWT", r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ("token Bearer", r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{20,}"),
))


@dataclass(frozen=True)
class Hallazgo:
    tipo: str
    inicio: int
    fin: int
    linea: int          # 1, 2, …


def buscar(texto: str) -> List[Hallazgo]:
    """Los secretos que parece haber en «texto», sin solaparse, en orden."""
    if not texto:
        return []
    hallados: List[Hallazgo] = []
    ocupado: List[Tuple[int, int]] = []
    for tipo, patron in PATRONES:
        for m in patron.finditer(texto):
            if any(m.start() < f and i < m.end() for i, f in ocupado):
                continue
            ocupado.append((m.start(), m.end()))
            hallados.append(Hallazgo(tipo, m.start(), m.end(), texto.count("\n", 0, m.start()) + 1))
    return sorted(hallados, key=lambda h: h.inicio)


def hay(texto: str) -> bool:
    return bool(buscar(texto))


def tachar(texto: str) -> str:
    """El mismo texto con cada secreto cambiado por «[secreto tachado: <tipo>]»."""
    hallados = buscar(texto)
    if not hallados:
        return texto
    partes: List[str] = []
    pos = 0
    for h in hallados:
        partes.append(texto[pos:h.inicio])
        partes.append(f"[secreto tachado: {h.tipo}]")
        pos = h.fin
    partes.append(texto[pos:])
    return "".join(partes)


def tachar_todo(valor: Any) -> Any:
    """tachar() en cada cadena de un valor JSON (dict, lista o cadena), sin tocar lo demás."""
    if isinstance(valor, str):
        return tachar(valor)
    if isinstance(valor, dict):
        return {k: tachar_todo(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [tachar_todo(v) for v in valor]
    return valor


def resumen(hallados: List[Hallazgo]) -> str:
    """«clave de OpenAI (línea 3), token de GitHub (línea 9)»: sin el secreto, para un mensaje."""
    return ", ".join(f"{h.tipo} (línea {h.linea})" for h in hallados)
