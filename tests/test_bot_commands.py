from __future__ import annotations

import asyncio
import compileall
import importlib
import json
import time
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

import fbchat_v2
try:
    import src.main as bot_main
except ImportError:
    import main as bot_main


@pytest.fixture
def mock_datafb() -> dict[str, Any]:
    return {
        "FacebookID": "100088888",
        "fb_dtsg": "mock_dtsg_val",
        "jazoest": "22000",
        "sessionID": "mock_session_id",
        "clientRevision": "1000000",
        "cookieFacebook": "c_user=100088888; xs=mock_xs; datr=mock_datr; fr=mock_fr;",
    }


class FakeListener:
    def __init__(self) -> None:
        self.e2ee_sent: list[dict[str, Any]] = []
        self.regular_sent: list[dict[str, Any]] = []
        self._connected = MagicMock()
        self._connected.is_set.return_value = True
        self._e2ee_connected = MagicMock()
        self._e2ee_connected.is_set.return_value = True
        self.connection_state = "connected"

    async def send_e2ee_message(
        self,
        chat_jid: str,
        content: str,
        *,
        reply_to_id: str = "",
        reply_to_sender_jid: str = "",
    ) -> dict[str, Any]:
        self.e2ee_sent.append(
            {
                "chat_jid": chat_jid,
                "content": content,
                "reply_to_id": reply_to_id,
                "reply_to_sender_jid": reply_to_sender_jid,
            }
        )
        return {"messageId": "mid.e2ee.reply.1", "id": "mid.e2ee.reply.1"}

    async def send_message(
        self,
        thread_id: int,
        content: str,
        *,
        reply_to_id: str = "",
    ) -> dict[str, Any]:
        self.regular_sent.append(
            {
                "thread_id": thread_id,
                "content": content,
                "reply_to_id": reply_to_id,
            }
        )
        return {"messageId": "mid.regular.reply.1", "id": "mid.regular.reply.1"}


def create_test_bot(
    monkeypatch: pytest.MonkeyPatch, mock_datafb: dict[str, Any]
) -> tuple[bot_main.SimpleBot, FakeListener]:
    listener = FakeListener()
    monkeypatch.setattr(
        bot_main, "listeningE2EEEvent", lambda *args, **kwargs: listener
    )
    bot = bot_main.SimpleBot(mock_datafb, prefix="/", admins=["100099999"])
    bot.listener = listener
    return bot, listener


def test_package_import_and_version() -> None:
    assert fbchat_v2.__version__ == "2.3.4"


def test_syntax_compileall() -> None:
    src_dir = Path(__file__).resolve().parent.parent
    assert compileall.compile_dir(str(src_dir), quiet=1) is True


@pytest.mark.asyncio
async def test_cmd_ping_e2ee_valid_timestamp(
    monkeypatch: pytest.MonkeyPatch, mock_datafb: dict[str, Any]
) -> None:
    bot, listener = create_test_bot(monkeypatch, mock_datafb)

    # Giả lập event nhận 40ms trước
    event_ts_ms = int(time.time() * 1000) - 40
    event = {
        "type": "e2eeMessage",
        "data": {
            "id": "mid.test.1",
            "text": "/ping",
            "timestampMs": event_ts_ms,
            "senderId": 2000,
            "chatJid": "2000@msgr",
            "senderJid": "2000:1@msgr",
        },
    }
    bot._queue_event(event)
    queued = await bot._get_event(timeout=0.1)
    assert queued is not None
    msg = bot._message_from_event(queued)
    assert msg is not None
    await bot._dispatch(msg)

    assert len(listener.e2ee_sent) == 1
    sent = listener.e2ee_sent[0]
    assert sent["chat_jid"] == "2000@msgr"
    assert sent["reply_to_id"] == "mid.test.1"
    content = sent["content"]
    assert content.startswith("Pong!")
    assert "Event latency:" in content
    assert "Processing:" in content
    assert "Reply send:" in content
    # Đo được Event latency thực tế > 0
    assert "Event latency: N/A" not in content


@pytest.mark.asyncio
async def test_cmd_ping_regular_zero_timestamp(
    monkeypatch: pytest.MonkeyPatch, mock_datafb: dict[str, Any]
) -> None:
    bot, listener = create_test_bot(monkeypatch, mock_datafb)

    # Timestamp = 0 -> Event latency hiển thị N/A trung thực
    event = {
        "type": "message",
        "data": {
            "id": "mid.test.2",
            "text": "/ping",
            "timestampMs": 0,
            "senderId": 3000,
            "threadId": 12345678,
        },
    }
    bot._queue_event(event)
    queued = await bot._get_event(timeout=0.1)
    assert queued is not None
    msg = bot._message_from_event(queued)
    assert msg is not None
    await bot._dispatch(msg)

    assert len(listener.regular_sent) == 1
    sent = listener.regular_sent[0]
    assert sent["thread_id"] == 12345678
    assert "Event latency: N/A" in sent["content"]
    assert "Processing:" in sent["content"]


@pytest.mark.asyncio
async def test_cmd_helo_exact_spelling_and_verified_state(
    monkeypatch: pytest.MonkeyPatch, mock_datafb: dict[str, Any]
) -> None:
    bot, listener = create_test_bot(monkeypatch, mock_datafb)

    # 1. Khi cả MQTT và E2EE đều kết nối
    listener._connected.is_set.return_value = True
    listener._e2ee_connected.is_set.return_value = True
    listener.connection_state = "connected"

    msg = {
        "messageID": "mid.helo.1",
        "userID": "2000",
        "chatJid": "2000@msgr",
        "body": "/helo",
    }
    await bot._dispatch(msg)
    assert len(listener.e2ee_sent) == 1
    content1 = listener.e2ee_sent[0]["content"]
    assert "Helo! Bot is online." in content1
    assert "Session: OK" in content1
    assert "MQTT: OK" in content1
    assert "E2EE: OK" in content1

    # 2. Khi E2EE chưa kết nối, helo không được báo xanh giả mạo
    listener.e2ee_sent.clear()
    listener._e2ee_connected.is_set.return_value = False
    listener.connection_state = "reconnecting"

    msg2 = {
        "messageID": "mid.helo.2",
        "userID": "2000",
        "chatJid": "2000@msgr",
        "body": "/helo",
    }
    await bot._dispatch(msg2)
    assert len(listener.e2ee_sent) == 1
    content2 = listener.e2ee_sent[0]["content"]
    assert "Helo! Bot is online." in content2
    assert "E2EE: DISCONNECTED" in content2
    assert "State: reconnecting" in content2


@pytest.mark.asyncio
async def test_cmd_help(
    monkeypatch: pytest.MonkeyPatch, mock_datafb: dict[str, Any]
) -> None:
    bot, listener = create_test_bot(monkeypatch, mock_datafb)
    msg = {
        "messageID": "mid.help.1",
        "userID": "2000",
        "chatJid": "2000@msgr",
        "body": "/help",
    }
    await bot._dispatch(msg)
    assert len(listener.e2ee_sent) == 1
    content = listener.e2ee_sent[0]["content"]
    assert "/ping" in content
    assert "/helo" in content
    assert "/help" in content


@pytest.mark.asyncio
async def test_duplicate_message_id_deduplication(
    monkeypatch: pytest.MonkeyPatch, mock_datafb: dict[str, Any]
) -> None:
    bot, listener = create_test_bot(monkeypatch, mock_datafb)
    msg = {
        "messageID": "mid.dup.1",
        "userID": "2000",
        "chatJid": "2000@msgr",
        "body": "/ping",
    }
    # Gửi lần 1
    await bot._dispatch(msg)
    assert len(listener.e2ee_sent) == 1

    # Gửi lại cùng messageID -> phải bị bỏ qua
    await bot._dispatch(msg)
    assert len(listener.e2ee_sent) == 1


@pytest.mark.asyncio
async def test_bot_own_message_is_ignored(
    monkeypatch: pytest.MonkeyPatch, mock_datafb: dict[str, Any]
) -> None:
    bot, listener = create_test_bot(monkeypatch, mock_datafb)
    # Tin nhắn từ chính FacebookID của bot
    msg = {
        "messageID": "mid.self.1",
        "userID": str(mock_datafb["FacebookID"]),
        "chatJid": "2000@msgr",
        "body": "/ping",
    }
    await bot._dispatch(msg)
    assert len(listener.e2ee_sent) == 0


def test_missing_cookie_raises_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dummy_config = tmp_path / "config.json"
    dummy_config.write_text(
        json.dumps(
            {
                "prefix": "/",
                "cookies": bot_main.COOKIE_PLACEHOLDER,
                "admins": [],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(bot_main, "CONFIG_PATH", dummy_config)

    with pytest.raises(RuntimeError) as excinfo:
        bot_main.load_config()
    assert "Chưa cấu hình Facebook cookie" in str(excinfo.value)
