#!/usr/bin/env python3
"""Script chuyển đổi an toàn appstate JSON array thành cấu hình config.json."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC_DIR))

try:
    from cookie_utils import parse_appstate_or_cookie, validate_required_cookies
except ImportError:
    from src.cookie_utils import parse_appstate_or_cookie, validate_required_cookies


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Chuyển đổi appstate JSON sang cấu hình fbchat-v2 an toàn."
    )
    parser.add_argument(
        "input_file",
        help="Đường dẫn file JSON chứa appstate hoặc chuỗi cookie.",
    )
    parser.add_argument(
        "--config",
        default=str(SRC_DIR / "config.json"),
        help="Đường dẫn file config.json cần cập nhật (mặc định: src/config.json).",
    )
    args = parser.parse_args()

    input_path = Path(args.input_file)
    config_path = Path(args.config)

    if not input_path.exists():
        print(f"❌ Không tìm thấy file: {input_path}")
        sys.exit(1)

    try:
        with input_path.open("r", encoding="utf-8") as f:
            content = f.read().strip()
    except Exception as exc:
        print(f"❌ Không thể đọc file: {exc}")
        sys.exit(1)

    try:
        cookie_str = parse_appstate_or_cookie(content)
    except Exception as exc:
        print(f"❌ Lỗi định dạng appstate: {exc}")
        sys.exit(1)

    ok, missing = validate_required_cookies(cookie_str)
    if not ok:
        print(f"⚠️ Cảnh báo: Cookie thiếu các trường cần thiết cho E2EE: {missing}")
    else:
        print("✅ Cookie có đầy đủ các trường bắt buộc cho E2EE (c_user, xs, datr, fr).")

    config_data = {}
    if config_path.exists():
        try:
            with config_path.open("r", encoding="utf-8") as f:
                config_data = json.load(f)
        except Exception:
            config_data = {}

    config_data.setdefault("botName", "fbchat-v2 bot")
    config_data.setdefault("prefix", "/")
    config_data.setdefault("admins", [])
    config_data.setdefault("log_message_content", False)
    config_data.setdefault("debug_errors", False)
    config_data.setdefault("version", "0.0.1")
    config_data["cookies"] = cookie_str

    config_path.parent.mkdir(parents=True, exist_ok=True)
    with config_path.open("w", encoding="utf-8") as f:
        json.dump(config_data, f, indent=2, ensure_ascii=False)
        f.write("\n")

    # Đảm bảo quyền bảo mật 0600
    try:
        config_path.chmod(0o600)
    except Exception:
        pass

    print(f"✅ Đã lưu cấu hình an toàn vào {config_path} (quyền 0600).")


if __name__ == "__main__":
    main()
