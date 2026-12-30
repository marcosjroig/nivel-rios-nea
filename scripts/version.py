"""Pone la huella de web/ en el sitio que se va a publicar, para que una página abierta sepa que hay un diseño nuevo.

python scripts/version.py _site     (el sitio ya copiado; lo usa .github/workflows/update.yml)

Escribe _site/version.json y la misma huella en _site/index.html: en <meta name="version"> y en la dirección de cada archivo (app.js?v=…), así el navegador no mezcla
la página nueva con un programa viejo guardado. La huella sale solo de web/: un dato nuevo no la cambia. Lo que hace la página con ella: web/app.js, renovar().
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"


def huella(web=WEB):
    h = hashlib.sha256()
    for f in sorted(p for p in web.rglob("*") if p.is_file()):
        b = f.read_bytes()
        h.update(f"{f.relative_to(web).as_posix()}\0{len(b)}\0".encode() + b)
    return h.hexdigest()[:16]


def sellar(sitio, web=WEB):
    v, pagina = huella(web), sitio / "index.html"
    t, n = re.subn(r'(<meta name="version" content=")[^"]*"', rf'\g<1>{v}"', pagina.read_text("utf-8"))
    if n != 1:
        raise SystemExit("index.html tiene que tener una sola etiqueta <meta name=\"version\">")
    pagina.write_text(re.sub(r'((?:src|href)="[\w-]+\.(?:js|css))"', rf'\1?v={v}"', t), "utf-8")
    (sitio / "version.json").write_text(json.dumps({"version": v}) + "\n", "utf-8")
    return v


if __name__ == "__main__":
    print("Versión del diseño:", sellar(Path(sys.argv[1])))
