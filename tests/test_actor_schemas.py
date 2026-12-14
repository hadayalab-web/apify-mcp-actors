from __future__ import annotations

import json
from pathlib import Path
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
ACTOR_DIRS = [
    "sec_edgar_redflag_mcp",
    "hyperliquid_hip3_microstructure_mcp",
    "prediction_market_reality_mcp",
]


@pytest.mark.parametrize("actor_dir", ACTOR_DIRS)
def test_actor_directory_contract_and_json_schemas(actor_dir: str) -> None:
    base = REPO_ROOT / actor_dir
    assert (base / "Dockerfile").is_file()
    assert (base / "requirements.txt").is_file()
    assert (base / "README.md").is_file()
    assert (base / "src" / "main.py").is_file()

    actor_meta = json.loads((base / ".actor" / "actor.json").read_text(encoding="utf-8"))
    assert actor_meta["actorSpecification"] == 1
    assert actor_meta["dockerfile"] == "../Dockerfile"

    in_schema = json.loads((base / ".actor" / "input_schema.json").read_text(encoding="utf-8"))
    out_schema = json.loads((base / ".actor" / "output_schema.json").read_text(encoding="utf-8"))
    ppe_schema = json.loads((base / ".actor" / "pay_per_event.json").read_text(encoding="utf-8"))

    assert in_schema.get("type") == "object"
    assert isinstance(in_schema.get("properties"), dict) and len(in_schema["properties"]) >= 1
    assert isinstance(out_schema, dict)
    assert isinstance(ppe_schema, dict)
