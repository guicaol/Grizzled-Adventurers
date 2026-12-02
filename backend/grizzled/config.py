import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DB_URL = os.environ.get("GRIZZLED_DB", f"sqlite:///{RAIZ / 'data' / 'grizzled.db'}")
CONTEUDO = Path(os.environ.get("GRIZZLED_CONTEUDO", RAIZ / "content" / "grizzled.json"))
FRONTEND_DIST = Path(os.environ.get("GRIZZLED_FRONTEND", RAIZ.parent / "frontend" / "dist"))
EXPIRA_HORAS = float(os.environ.get("GRIZZLED_EXPIRA_HORAS", "6"))
LIMPEZA_MINUTOS = float(os.environ.get("GRIZZLED_LIMPEZA_MINUTOS", "15"))
