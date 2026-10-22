#!/usr/bin/env python3
"""Script kiểm tra toàn bộ môi trường, package, binary và cấu hình bot."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
ROOT_DIR = SRC_DIR.parent
BINARY_PATH = SRC_DIR / "bin" / "fbchat-bridge-e2ee-linux-amd64"
FALLBACK_BIN = ROOT_DIR / "bin" / "fbchat-bridge-e2ee-linux-amd64"
CONFIG_PATH = SRC_DIR / "config.json"
EXPECTED_SHA256 = "6de0ce8db4986da2fd471385d63b61a5334084edb78bc6de2f53ecea6500189d"


def check_environment() -> bool:
    print("=== 1. KIỂM TRA MÔI TRƯỜNG HỆ THỐNG ===")
    print(f"OS: {platform.system()} {platform.release()}")
    print(f"Machine: {platform.machine()}")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")

    try:
        import fbchat_v2
        pkg_version = getattr(fbchat_v2, "__version__", "unknown")
        print(f"fbchat-v2 package: {pkg_version} ({fbchat_v2.__file__})")
        if pkg_version != "2.3.4":
            print(f"❌ Phiên bản package không đúng: {pkg_version} != 2.3.4")
            return False
        print("✅ Package fbchat-v2 đúng phiên bản 2.3.4")
    except ImportError as e:
        print(f"❌ Chưa cài đặt fbchat-v2 trong môi trường hiện tại: {e}")
        return False
    return True


def check_binary() -> bool:
    print("\n=== 2. KIỂM TRA E2EE BRIDGE BINARY ===")
    target_bin = BINARY_PATH if BINARY_PATH.exists() else FALLBACK_BIN
    if not target_bin.exists():
        print(f"❌ Không tìm thấy binary tại {BINARY_PATH} hoặc {FALLBACK_BIN}")
        return False

    size_mb = target_bin.stat().st_size / (1024 * 1024)
    print(f"Đường dẫn: {target_bin}")
    print(f"Kích thước: {size_mb:.2f} MB")

    if not os.access(target_bin, os.X_OK):
        try:
            target_bin.chmod(0o755)
        except Exception:
            pass
    if not os.access(target_bin, os.X_OK):
        print("❌ Binary chưa có quyền thực thi (+x)")
        return False
    print("✅ Binary có quyền thực thi")

    hasher = hashlib.sha256()
    with target_bin.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    actual_sha = hasher.hexdigest()
    print(f"SHA-256: {actual_sha}")
    if actual_sha != EXPECTED_SHA256:
        print(f"❌ SHA-256 không khớp! Kỳ vọng: {EXPECTED_SHA256}")
        return False
    print("✅ SHA-256 khớp chuẩn upstream v2.3.4")

    # Kiểm tra JSON-RPC hello
    try:
        proc = subprocess.Popen(
            [str(target_bin)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        req = json.dumps({"id": 1, "method": "hello", "params": {}}) + "\n"
        stdout, stderr = proc.communicate(input=req, timeout=5)
        lines = [line.strip() for line in stdout.splitlines() if line.strip()]
        if not lines:
            print("❌ Bridge không phản hồi JSON-RPC")
            return False
        resp = json.loads(lines[0])
        if not resp.get("ok"):
            print(f"❌ Bridge trả về lỗi: {resp.get('error')}")
            return False
        bridge_ver = resp.get("data", {}).get("bridgeVersion")
        print(f"✅ Bridge JSON-RPC hoạt động tốt! Bridge Version: {bridge_ver}")
    except Exception as e:
        print(f"❌ Không thể thực thi binary: {e}")
        return False

    return True


def check_config() -> bool:
    print("\n=== 3. KIỂM TRA CẤU HÌNH CONFIG.JSON ===")
    if not CONFIG_PATH.exists():
        print(f"⚠️ Chưa tạo file {CONFIG_PATH}")
        return False

    # Kiểm tra quyền 0600
    st_mode = oct(CONFIG_PATH.stat().st_mode)[-3:]
    print(f"Quyền file: {st_mode}")

    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as f:
            cfg = json.load(f)
        cookies = cfg.get("cookies", "")
        if not cookies or cookies == "PASTE_YOUR_FACEBOOK_COOKIE_HERE":
            print("ℹ️ Cookie chưa được điền (đang để placeholder). Cần người dùng điền cookie.")
        else:
            print("✅ Cookie đã được cấu hình trong config.json.")
    except Exception as e:
        print(f"❌ Lỗi đọc config: {e}")
        return False
    return True


def main() -> None:
    ok1 = check_environment()
    ok2 = check_binary()
    ok3 = check_config()

    print("\n=== KẾT QUẢ TỔNG QUAN ===")
    if ok1 and ok2 and ok3:
        print("🎉 Mọi thành phần đã sẵn sàng để chạy trên Pterodactyl!")
    else:
        print("⚠️ Một số mục cần lưu ý hoặc hoàn thiện.")


if __name__ == "__main__":
    main()
