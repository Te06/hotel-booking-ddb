from datetime import date, datetime, timezone
from decimal import Decimal
import pytest
from src.execution.result_serialization import encode_parameters, decode_parameters, DeserializationError
from src.execution.error_codes import STANDARD_ERROR_CODES, LOCAL_TO_WIRE, wire_error_code


def test_official_parameters():
    native = {"rate": Decimal("125.7500"), "day": date(2026,12,7), "time": datetime(2026,12,7,tzinfo=timezone.utc), "nested": [None, {"x": 2**100}]}
    wire = encode_parameters(native)
    assert wire["rate"] == {"*type*": "decimal", "value": "125.7500"}
    assert decode_parameters(wire) == native
    assert native["rate"].as_tuple() == decode_parameters(wire)["rate"].as_tuple()


@pytest.mark.parametrize("code", sorted(STANDARD_ERROR_CODES | set(LOCAL_TO_WIRE)))
def test_standard_error_mapping(code):
    assert len(STANDARD_ERROR_CODES) == 14
    assert wire_error_code(code) in STANDARD_ERROR_CODES


def test_malformed_parameter_error_code():
    with pytest.raises(DeserializationError) as caught:
        decode_parameters({"rate": {"*type*": "decimal", "value": "NaN"}})
    assert caught.value.error_code == "DESERIALIZATION_ERROR"
