import json
import re
from collections import Counter
from pathlib import Path

from backend.app import specialties


def test_proposal_has_one_stable_pair_per_specialty_and_does_not_publish():
    path = Path(__file__).resolve().parents[2] / "docs" / "catalogue_specialites_proposition.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    assert len(rows) == len({(row["service_key"], row["code"]) for row in rows}) == 118
    assert Counter(row["statut_produit"] for row in rows) == {
        "catalogue_de_base": 42, "service_confirme": 8, "service_propose": 55, "extension_proposee": 13,
    }
    for row in rows:
        assert re.fullmatch(r"service_[a-z0-9_]{1,56}", row["service_key"])
        assert re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", row["code"])
        assert 1 <= len(row["name_fr"]) <= 100
        assert specialties.intervention(row["modes"], row["diagnostic"]) == (row["modes"], row["diagnostic"])
        assert "is_active" not in row
