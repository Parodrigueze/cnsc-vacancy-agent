import json
from pathlib import Path

DATA_PATH = Path("data/seen_opecs.json")


def cargar_opecs_vistas() -> set[int]:
    if not DATA_PATH.exists():
        return set()
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return set(data.get("seen_ids", []))


def guardar_opecs_vistas(seen_ids: set[int]) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {"seen_ids": sorted(seen_ids)}
    DATA_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")