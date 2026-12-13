#!/usr/bin/env python3
"""Empaqueta la extensión de Chrome (extension/) para la Chrome Web Store: un zip con lo que carga Chrome, en
dist/rutas-jump-extension-<versión>.zip (dist/ no se versiona).

Fuera quedan lo que es para personas y herramientas (AGENTS.md, CLAUDE.md, README.md, package.json) y los archivos
ocultos. Y el manifest va sin «key»: la tienda la rechaza y pone la suya. La «key» solo sirve para que la extensión
descomprimida tenga el mismo ID en todos los equipos. La tienda no acepta dos veces la misma versión: súbela antes en
extension/manifest.json.

  python3 -I empaquetar-extension.py [--salida <carpeta>]
"""
import argparse
import json
import zipfile
from pathlib import Path

MODULO = Path(__file__).resolve().parent
FUERA = {"AGENTS.md", "CLAUDE.md", "README.md", "package.json"}  # en la raíz de extension/


def empaquetar(extension: Path = MODULO / "extension", dist: Path = MODULO / "dist") -> Path:
    manifest = json.loads((extension / "manifest.json").read_text(encoding="utf-8"))
    manifest.pop("key", None)
    archivos = sorted(
        p for p in extension.rglob("*")
        if p.is_file()
        and not any(parte.startswith(".") for parte in p.relative_to(extension).parts)
        and p.relative_to(extension).as_posix() not in FUERA
    )
    dist.mkdir(parents=True, exist_ok=True)
    destino = dist / f"rutas-jump-extension-{manifest['version']}.zip"
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for p in archivos:
            nombre = p.relative_to(extension).as_posix()
            if nombre == "manifest.json":
                z.writestr(nombre, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
            else:
                z.write(p, nombre)
    return destino


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    args.add_argument("--salida", type=Path, default=MODULO / "dist", help="carpeta del zip (por defecto, dist/)")
    ruta = empaquetar(dist=args.parse_args().salida)
    with zipfile.ZipFile(ruta) as z:
        print(ruta, *(f"  {n}" for n in z.namelist()), sep="\n")
