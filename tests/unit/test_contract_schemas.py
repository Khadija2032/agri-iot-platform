import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "contracts"


def test_all_contract_files_are_valid_json_schemas():
    files = list((CONTRACTS / "schemas").glob("*.json"))
    files += list((CONTRACTS / "events").glob("*.json"))
    assert files, "Aucun contrat JSON trouvé"
    for path in files:
        schema = json.loads(path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)


def test_current_simulator_measurement_is_accepted():
    schema = json.loads((CONTRACTS / "schemas" / "measurement.schema.json").read_text(encoding="utf-8"))
    payload = {
        "device_id": "SIM_ZONE_01",
        "temperature": 25.4,
        "air_humidity": 61,
        "soil_moisture": 52
    }
    errors = list(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(payload))
    assert errors == []


def test_out_of_range_temperature_is_rejected():
    schema = json.loads((CONTRACTS / "schemas" / "measurement.schema.json").read_text(encoding="utf-8"))
    payload = {
        "device_id": "SIM_ZONE_01",
        "temperature": 120,
        "air_humidity": 61,
        "soil_moisture": 52
    }
    errors = list(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(payload))
    assert errors
