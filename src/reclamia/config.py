"""Paramètres centralisés (seuils métier, chemins, modèle). Modifiables par variables d'environnement."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

try:  # charge GROQ_API_KEY depuis un fichier .env s'il existe (jamais versionné)
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # pragma: no cover
    pass

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Settings:
    data_dir: Path = Path(os.getenv("RECLAMIA_DATA_DIR", ROOT / "data"))
    db_path: Path = Path(os.getenv("RECLAMIA_DB", ROOT / "data" / "reclamia.db"))
    model: str = os.getenv("RECLAMIA_MODEL", "auto")
    offline: bool = os.getenv("RECLAMIA_OFFLINE", "0") == "1"

    # Règles métier (doivent rester cohérentes avec data/policies/*.md)
    refund_approval_threshold: float = 2000.0      # POL-ESCALADE#validation
    fraud_refunds_90d: int = 3                     # POL-ESCALADE#validation
    voucher_rate: float = 0.10                     # POL-LIVRAISON#retard
    voucher_min: float = 20.0
    voucher_max: float = 150.0
    minor_delay_days: int = 3
    lost_after_days: int = 10                      # POL-LIVRAISON#colis-perdu
    return_window_days: int = 14                   # POL-RETOURS#delai
    damage_report_days: int = 2                    # POL-LIVRAISON#colis-endommage
    defect_choice_days: int = 7                    # POL-GARANTIE#defaut
    warranty_days: int = 730
    inference_window_days: int = 60                # commande déduite si une seule commande récente
    min_confidence: float = 0.6                    # en dessous : validation humaine
    max_rewrites: int = 2                          # réécritures maximales demandées par le critique
    sla_hours: dict = field(default_factory=lambda: {"urgente": 4, "haute": 24, "normale": 72})

    def today(self) -> date:
        forced = os.getenv("RECLAMIA_TODAY")
        return date.fromisoformat(forced) if forced else date.today()


settings = Settings()
