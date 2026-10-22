from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

SRC_DIR = Path(__file__).resolve().parent.parent
BINARY_PATH = SRC_DIR / "bin" / "fbchat-bridge-e2ee-linux-amd64"
ROOT_BIN_PATH = SRC_DIR.parent / "bin" / "fbchat-bridge-e2ee-linux-amd64"
EXPECTED_SHA256 = "6de0ce8db4986da2fd471385d63b61a5334084edb78bc6de2f53ecea6500189d"


def test_bridge_binary_exists_and_is_executable() -> None:
    assert BINARY_PATH.exists(), f"Không tìm thấy binary tại {BINARY_PATH}"
    assert BINARY_PATH.is_file(), "Đường dẫn binary không phải file"
    assert os.access(BINARY_PATH, os.X_OK), "Binary chưa được cấp quyền execute (chmod +x)"
    assert BINARY_PATH.stat().st_size > 1_000_000, "Kích thước binary quá nhỏ"

    try:
        from src.main import resolve_bridge_binary_path
    except ImportError:
        from main import resolve_bridge_binary_path
    resolved = resolve_bridge_binary_path()
    assert resolved is not None
    assert Path(resolved).exists()


def test_bridge_binary_sha256_checksum() -> None:
    hasher = hashlib.sha256()
    with BINARY_PATH.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    actual_hash = hasher.hexdigest()
    assert (
        actual_hash == EXPECTED_SHA256
    ), f"Checksum không khớp: mong đợi {EXPECTED_SHA256}, thực tế {actual_hash}"


def test_bridge_binary_is_linux_amd64_elf() -> None:
    output = subprocess.check_output(["file", str(BINARY_PATH)], text=True)
    assert "ELF 64-bit" in output
    assert "x86-64" in output or "x86_64" in output


def test_bridge_hello_rpc_contract() -> None:
    """Kiểm tra hợp đồng JSON-RPC method hello với bridge thực tế."""
    proc = subprocess.Popen(
        [str(BINARY_PATH)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    request = json.dumps({"id": 1, "method": "hello", "params": {}}) + "\n"
    stdout, stderr = proc.communicate(input=request, timeout=5)
    assert proc.returncode == 0 or proc.returncode is None

    lines = [line.strip() for line in stdout.splitlines() if line.strip()]
    assert len(lines) >= 1, f"Bridge không trả lời stdout. Stderr: {stderr}"
    response = json.loads(lines[0])

    assert response.get("id") == 1
    assert response.get("ok") is True
    data = response.get("data", {})
    assert data.get("bridgeVersion") == "2.3.4"
    assert data.get("protocolVersion") == 1
    capabilities = data.get("capabilities", [])
    assert "structuredConnectionStatus" in capabilities
    assert "newClient" in capabilities
    assert "connect" in capabilities
    assert "connectE2EE" in capabilities


def test_bridge_disconnect_and_clean_shutdown() -> None:
    """Kiểm tra gửi lệnh disconnect và đóng tiến trình sạch sẽ."""
    proc = subprocess.Popen(
        [str(BINARY_PATH)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    req1 = json.dumps({"id": 10, "method": "hello", "params": {}}) + "\n"
    req2 = json.dumps({"id": 11, "method": "disconnect", "params": {}}) + "\n"
    stdout, _ = proc.communicate(input=req1 + req2, timeout=5)
    proc.wait(timeout=2)
    assert proc.poll() is not None
