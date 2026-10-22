from __future__ import annotations

import json
import pytest

try:
    from src.cookie_utils import (
        extract_cookie_names,
        parse_appstate_or_cookie,
        validate_required_cookies,
    )
except ImportError:
    from cookie_utils import (
        extract_cookie_names,
        parse_appstate_or_cookie,
        validate_required_cookies,
    )


def test_parse_standard_cookie_string() -> None:
    raw = "c_user=100012345; xs=token_val; datr=datr_val; fr=fr_val;"
    result = parse_appstate_or_cookie(raw)
    assert "c_user=100012345" in result
    assert "xs=token_val" in result
    assert "datr=datr_val" in result
    assert "fr=fr_val" in result


def test_parse_appstate_list_of_dicts() -> None:
    appstate = [
        {"key": "c_user", "value": "100099999", "domain": ".facebook.com"},
        {"name": "xs", "value": "secret_xs", "domain": ".facebook.com"},
        {"key": "datr", "value": "secret_datr", "domain": ".facebook.com"},
        {"name": "fr", "value": "secret_fr", "domain": ".facebook.com"},
    ]
    result = parse_appstate_or_cookie(appstate)
    names = extract_cookie_names(result)
    assert set(names) == {"c_user", "xs", "datr", "fr"}
    assert "c_user=100099999" in result


def test_parse_appstate_json_string() -> None:
    raw_json = json.dumps(
        [
            {"key": "c_user", "value": "100011111"},
            {"key": "xs", "value": "xyz"},
            {"key": "datr", "value": "abc"},
            {"key": "fr", "value": "def"},
        ]
    )
    result = parse_appstate_or_cookie(raw_json)
    names = extract_cookie_names(result)
    assert "c_user" in names
    assert "xs" in names
    assert "datr" in names
    assert "fr" in names


def test_validate_required_cookies() -> None:
    complete = "c_user=1; xs=2; datr=3; fr=4;"
    ok, missing = validate_required_cookies(complete)
    assert ok is True
    assert missing == []

    incomplete = "c_user=1; xs=2;"
    ok2, missing2 = validate_required_cookies(incomplete)
    assert ok2 is False
    assert set(missing2) == {"datr", "fr"}


def test_invalid_appstate_raises_without_leaking_secrets() -> None:
    with pytest.raises(ValueError) as excinfo:
        parse_appstate_or_cookie([{"invalid": "item"}])
    assert "Không tìm thấy cookie hợp lệ nào trong appstate" in str(excinfo.value)

    with pytest.raises(ValueError):
        parse_appstate_or_cookie("")
