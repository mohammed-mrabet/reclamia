import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.pop("GROQ_API_KEY", None)          # tests déterministes : mode hors ligne
os.environ["RECLAMIA_OFFLINE"] = "1"


@pytest.fixture(scope="session", autouse=True)
def base(tmp_path_factory):
    from reclamia import db
    from reclamia.config import settings
    settings.db_path = tmp_path_factory.mktemp("db") / "test.db"
    db.init_db(reset=True)
    yield
