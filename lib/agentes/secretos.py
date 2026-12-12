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
from typing import Any, List, Set, Tuple

# Una clave privada PEM (RSA, EC, OPENSSH, PKCS#8, cifrada…) o PGP («PRIVATE KEY BLOCK»).
_PEM_TIPO = r"(?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?"
_PEM_BEGIN = r"-----BEGIN " + _PEM_TIPO + r"-----"
# Un salto de línea, de verdad o escrito: «\n» dentro de un JSON (el private_key de una cuenta de servicio).
_SALTO = r"(?:\r?\n|\\r\\n|\\n)"
# Sin END (un texto cortado), una línea de la clave: una cabecera PEM o PGP («Proc-Type: 4,ENCRYPTED», «Version: …»),
# o base64: larga, o corta y al final de su línea (la última), para no llevarse la primera palabra de lo que siga.
_PEM_LINEA = (r"(?:" + _SALTO + r")+[ \t]*(?:[A-Za-z][A-Za-z0-9-]*:[ \t][^\r\n\\]*|[A-Za-z0-9+/=]{20,}"
              r"|[A-Za-z0-9+/=]+[ \t]*(?=[\r\n\\\"'`,;)\]}]|\Z))")

# (tipo, patrón). Del más concreto al más general: sk-ant- antes que sk-. Si dos se solapan, se funden en un tramo
# (buscar), así que el orden solo decide el nombre cuando dos tramos miden lo mismo.
PATRONES: Tuple[Tuple[str, "re.Pattern[str]"], ...] = tuple((tipo, re.compile(p)) for tipo, p in (
    # El bloque entero, de BEGIN a END: el cuerpo no lleva cinco guiones seguidos, así que llega al primer END sin
    # volver atrás más de una vez por cabecera.
    ("clave privada PEM", _PEM_BEGIN + r"[^-]*(?:-(?!----)[^-]*)*-----END " + _PEM_TIPO + r"-----"),
    ("clave privada PEM", _PEM_BEGIN + r"(?:" + _PEM_LINEA + r")*"),
    ("clave de Anthropic", r"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    # Las de ahora llevan su prefijo (proyecto, cuenta de servicio, administración o de usuario); las antiguas, 32 o
    # más letras y dígitos sin guiones. Un nombre como «sk-review-pull-requests-2026-12-12» no es ninguna de las dos.
    ("clave de OpenAI", r"\bsk-(?:proj|svcacct|admin|None)-[A-Za-z0-9_-]{32,}"),
    ("clave de OpenAI", r"\bsk-(?=[A-Za-z0-9]*\d)[A-Za-z0-9]{32,}(?![A-Za-z0-9_-])"),
    ("token de GitHub", r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{22,})"),
    ("clave de Google", r"\bAIza[0-9A-Za-z_-]{35}(?![0-9A-Za-z_-])"),
    ("secreto OAuth de Google", r"\bGOCSPX-[A-Za-z0-9_-]{20,}"),
    # Con puntos dentro (ya29.c.…, de gcloud o de una cuenta de servicio), pero sin el punto que cierra una frase.
    ("token OAuth de Google", r"\bya29\.[0-9A-Za-z_.-]{19,}[0-9A-Za-z_-]"),
    ("clave de AWS", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("token de Slack", r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    ("clave de Stripe", r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}"),
    ("token de npm", r"\bnpm_[A-Za-z0-9]{36}\b"),
    ("token de Hugging Face", r"\bhf_[A-Za-z0-9]{30,}"),
    # Al principio de su tramo: con «\b», cada «-eyJ» de un texto largo volvía a recorrer el resto (cuadrático).
    ("JWT", r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    # En la misma línea: «Bearer» al final de una línea y una palabra larga en la siguiente no son un token.
    ("token Bearer", r"(?i)\bbearer[ \t]+[A-Za-z0-9._~+/=-]{20,}"),
))


@dataclass(frozen=True)
class Hallazgo:
    tipo: str
    inicio: int
    fin: int
    linea: int          # 1, 2, …


def buscar(texto: str) -> List[Hallazgo]:
    """Los secretos que parece haber en «texto», en orden y sin solaparse: dos tramos que se solapan se funden en uno
    (un «Bearer …» que lleva dentro un «ya29.…» se tacha entero), con el nombre del más largo."""
    if not texto:
        return []
    tramos = [(m.start(), m.end(), orden, tipo) for orden, (tipo, patron) in enumerate(PATRONES)
              for m in patron.finditer(texto) if m.end() > m.start()]
    # Por dónde empiezan; a igual comienzo, el más largo y, si miden lo mismo, el patrón de antes.
    tramos.sort(key=lambda t: (t[0], -t[1], t[2]))
    fundidos: List[List[Any]] = []          # [inicio, fin, tipo, largo del tramo que le da el tipo]
    for inicio, fin, _, tipo in tramos:
        if fundidos and inicio < fundidos[-1][1]:
            ultimo = fundidos[-1]
            ultimo[1] = max(ultimo[1], fin)
            if fin - inicio > ultimo[3]:
                ultimo[2], ultimo[3] = tipo, fin - inicio
            continue
        fundidos.append([inicio, fin, tipo, fin - inicio])
    hallados: List[Hallazgo] = []
    linea, contado = 1, 0                   # las líneas, contadas una sola vez: un texto largo no es cuadrático
    for inicio, fin, tipo, _ in fundidos:
        linea += texto.count("\n", contado, inicio)
        contado = inicio
        hallados.append(Hallazgo(tipo, inicio, fin, linea))
    return hallados


def hay(texto: str) -> bool:
    return bool(buscar(texto))


# Lo que deja tachar() en lugar de cada secreto: «[secreto tachado: <tipo>]».
_MARCA = "[secreto tachado: "


def tachar(texto: str) -> str:
    """El mismo texto con cada secreto cambiado por «[secreto tachado: <tipo>]»."""
    hallados = buscar(texto)
    if not hallados:
        return texto
    partes: List[str] = []
    pos = 0
    for h in hallados:
        partes.append(texto[pos:h.inicio])
        partes.append(f"{_MARCA}{h.tipo}]")
        pos = h.fin
    partes.append(texto[pos:])
    return "".join(partes)


def recortar(texto: str, n: int) -> str:
    """Los n primeros caracteres de «texto», tachado antes de cortar: un secreto partido por el corte quedaría por
    debajo de la longitud que reconoce su patrón y saldría a medias. No parte un «[secreto tachado: …]» (corta antes),
    y lo recortado se vuelve a tachar, por si el corte deja a la vista algo que el texto entero no era."""
    t = tachar(texto)
    if len(t) <= n:
        return t
    corte = n
    i = t.rfind(_MARCA, 0, n)
    if i >= 0 and t.find("]", i) >= n:
        corte = i
    return tachar(t[:corte])


# Hasta dónde baja tachar_todo(): lo de más abajo se cambia por «[demasiado hondo]», y la pila no revienta.
PROFUNDIDAD_MAXIMA = 64


def tachar_todo(valor: Any) -> Any:
    """tachar() en cada cadena de un valor JSON (dict, lista o cadena), también en las claves, sin tocar lo demás.
    Un contenedor que se contiene a sí mismo se corta en «[ciclo]», y lo que pasa de PROFUNDIDAD_MAXIMA niveles, en
    «[demasiado hondo]»: nunca lanza RecursionError."""
    camino: Set[int] = set()            # los contenedores por los que se ha bajado hasta aquí

    def bajar(v: Any, nivel: int) -> Any:
        if isinstance(v, str):
            return tachar(v)
        if not isinstance(v, (dict, list, tuple)):
            return v
        if id(v) in camino:
            return "[ciclo]"
        if nivel >= PROFUNDIDAD_MAXIMA:
            return "[demasiado hondo]"
        camino.add(id(v))
        try:
            if isinstance(v, dict):
                return {k: bajar(x, nivel + 1) for k, x in zip(_claves_tachadas(list(v)), v.values())}
            return [bajar(x, nivel + 1) for x in v]
        finally:
            camino.discard(id(v))

    return bajar(valor, 0)


def _claves_tachadas(claves: List[Any]) -> List[Any]:
    """Las claves de un dict, tachadas y sin chocar: una clave tachada que coincide con otra (intacta o tachada antes)
    se queda con « #2», « #3»…, así que no se pisa ningún valor."""
    nuevas = [tachar(k) if isinstance(k, str) else k for k in claves]
    usadas = {n for k, n in zip(claves, nuevas) if n == k}
    salida: List[Any] = []
    for k, n in zip(claves, nuevas):
        if n != k:
            base, i = n, 1
            while n in usadas:
                i += 1
                n = f"{base} #{i}"
            usadas.add(n)
        salida.append(n)
    return salida


def resumen(hallados: List[Hallazgo]) -> str:
    """«clave de OpenAI (línea 3), token de GitHub (línea 9)»: sin el secreto, para un mensaje."""
    return ", ".join(f"{h.tipo} (línea {h.linea})" for h in hallados)
