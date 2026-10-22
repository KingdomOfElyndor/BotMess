"""Tiện ích xử lý cookie và appstate an toàn cho fbchat-v2."""

from __future__ import annotations

import json
from typing import Any

REQUIRED_E2EE_COOKIES = ("c_user", "xs", "datr", "fr")


def parse_appstate_or_cookie(raw: Any) -> str:
    """Chuyển đổi chuỗi cookie hoặc appstate JSON array thành chuỗi Cookie Header chuẩn.

    Hỗ trợ:
    1. Chuỗi Header chuẩn: "c_user=...; xs=...; datr=...; fr=..."
    2. JSON array dạng string: '[{"key": "c_user", "value": "..."}, ...]'
    3. Python list các dict: [{"key": "c_user", "value": "..."}, ...]

    Tuyệt đối không log hoặc in giá trị cookie khi có lỗi.
    """
    if not raw:
        raise ValueError("Cookie rỗng.")

    data = raw
    if isinstance(data, str):
        trimmed = data.strip()
        if trimmed.startswith("[") and trimmed.endswith("]"):
            try:
                parsed = json.loads(trimmed)
                if isinstance(parsed, list):
                    data = parsed
            except Exception as exc:
                raise ValueError(
                    "Định dạng appstate JSON không hợp lệ (lỗi parse JSON)."
                ) from exc

    if isinstance(data, list):
        cookies_list: list[str] = []
        for index, item in enumerate(data):
            if not isinstance(item, dict):
                raise ValueError(f"Mục thứ {index} trong appstate không phải là JSON object.")
            key = item.get("key") or item.get("name")
            value = item.get("value")
            if not key or value is None:
                continue
            key_str = str(key).strip()
            val_str = str(value).strip()
            if any(char in key_str for char in " \t\r\n;="):
                raise ValueError("Tên cookie chứa ký tự không hợp lệ.")
            cookies_list.append(f"{key_str}={val_str}")

        if not cookies_list:
            raise ValueError("Không tìm thấy cookie hợp lệ nào trong appstate.")

        return "; ".join(cookies_list)

    if isinstance(data, str):
        cookie_str = data.strip()
        if not cookie_str:
            raise ValueError("Chuỗi cookie không được để trống.")
        return cookie_str

    raise TypeError(
        f"Kiểu dữ liệu cookie không được hỗ trợ: {type(data).__name__}. "
        "Yêu cầu chuỗi cookie header hoặc JSON array appstate."
    )


def extract_cookie_names(cookie_str: str) -> list[str]:
    """Trích xuất danh sách tên cookie mà không để lộ giá trị."""
    names: list[str] = []
    for part in cookie_str.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        key, _, _ = part.partition("=")
        cleaned = key.strip()
        if cleaned:
            names.append(cleaned)
    return names


def validate_required_cookies(cookie_str: str) -> tuple[bool, list[str]]:
    """Kiểm tra có đủ các cookie tối thiểu cho E2EE bridge hay không."""
    names = set(extract_cookie_names(cookie_str))
    missing = [c for c in REQUIRED_E2EE_COOKIES if c not in names]
    return (len(missing) == 0, missing)
