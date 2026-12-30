"""Arma en una carpeta el sitio completo con datos guardados, para mirarlo en un navegador sin red: python tests/armar_sitio.py carpeta [estado.json]

Lo usa tests/navegador_altura.js. Rehace la cuenta con data/insumos.json a la hora en que se publicó; no escribe nada en data/."""
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import estado as est  # noqa: E402


def main(carpeta):
    leer = lambda n: json.loads((RAIZ / "data" / n).read_text("utf-8"))  # noqa: E731
    viejo = leer("estado_parana.json")
    nuevo = est.construir(leer("insumos.json"), leer("calibracion.json"), datetime.fromisoformat(viejo["generated_at"]), "en_vivo", viejo["fetch_log"], publicado=leer("pronosticos_publicados.json"))
    c = Path(carpeta)
    shutil.copytree(RAIZ / "web", c, dirs_exist_ok=True)
    (c / "data").mkdir(exist_ok=True)
    (c / "data" / "estado_parana.json").write_text(json.dumps(nuevo, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
