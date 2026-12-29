"""Lee la configuración escrita en REGLAS.md."""
import json
import re
from pathlib import Path

REGLAS = json.loads(re.search(r"```json\n(.*?)\n```", (Path(__file__).resolve().parent.parent / "REGLAS.md").read_text("utf-8"), re.S).group(1))
