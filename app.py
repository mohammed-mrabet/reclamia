"""Point d'entrée de la démo en ligne (Render) — fonctionne aussi en local : python app.py

Sans secret GROQ_API_KEY, la démo tourne en mode hors ligne (règles + modèles de réponse).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
os.environ.setdefault("RECLAMIA_DEMO", "1")
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import gradio as gr  # noqa: E402

from reclamia import db  # noqa: E402
from reclamia.ui import build_ui  # noqa: E402

db.init_db(reset=True)          # base fictive neuve à chaque démarrage
demo = build_ui()

if __name__ == "__main__":
    demo.queue(default_concurrency_limit=2, max_size=20).launch(
        theme=gr.themes.Soft(),
        server_name=os.getenv("RECLAMIA_HOST", "0.0.0.0"),
        server_port=int(os.getenv("PORT", "7860")),   # Render fournit le port dans PORT
    )
