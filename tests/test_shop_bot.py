import json
from typing import Any
from urllib.error import HTTPError

import pytest

from keyholder_admin import checkout_admin, customer_bot
from keyholder_admin.shop_bot import ShopBot


def test_shop_gates_then_edits_one_message(monkeypatch: pytest.MonkeyPatch) -> None:
    bot = ShopBot(
        "synthetic", "synthetic", "http://127.0.0.1:18000", "@example_channel", "@example_support"
    )
    calls: list[tuple[str, dict[str, Any]]] = []
    session = {
        "language": None,
        "message_id": None,
        "order": None,
        "intro_percent": 30,
        "plans": {"10": 80000},
    }
    member = False

    def telegram(token: str, action: str, values: dict[str, Any]) -> dict[str, Any]:
        calls.append((action, values))
        if action == "getChatMember":
            return {"result": {"status": "member" if member else "left"}}
        return {"result": {"message_id": 25}}

    def api(path: str, data: dict[str, Any] | None = None) -> Any:
        if path.startswith("/session/"):
            return dict(session)
        assert data is not None
        if path == "/start":
            assert data["referral_code"] == "synthetic_code"
            session["language"] = data["language"]
        else:
            assert path == "/screen"
            session["message_id"] = data["message_id"]
        return {"saved": True}

    monkeypatch.setattr(customer_bot, "telegram", telegram)
    monkeypatch.setattr(bot, "api", api)
    chat = {"id": 100001, "type": "private"}
    sender = {"id": chat["id"]}
    bot.update({"message": {"chat": chat, "from": sender, "text": "/start ref_synthetic_code"}})
    language_button = json.loads(calls[-1][1]["reply_markup"])["inline_keyboard"][0][0]
    bot = ShopBot(
        "synthetic", "synthetic", "http://127.0.0.1:18000", "@example_channel", "@example_support"
    )
    monkeypatch.setattr(bot, "api", api)

    def tap(data: str) -> None:
        bot.update(
            {
                "callback_query": {
                    "id": "test",
                    "data": data,
                    "from": sender,
                    "message": {"chat": chat, "message_id": 25},
                }
            }
        )

    tap(language_button["callback_data"])
    assert calls[-1][0] == "editMessageText"
    assert "Join our Telegram channel" in calls[-1][1]["text"]
    member = True
    tap("home")
    assert "Welcome to Keyholder" in calls[-1][1]["text"]
    tap("new")
    assert "30%" in calls[-1][1]["text"]
    assert "80,000" in calls[-1][1]["reply_markup"]
    tap("plan::10")
    assert "five digits" in calls[-1][1]["text"]
    assert sum(action == "sendMessage" for action, _ in calls) == 1


def test_blocked_customer_does_not_stop_later_notices(monkeypatch: pytest.MonkeyPatch) -> None:
    bot = ShopBot("test", "test", "http://127.0.0.1:18000", "@example_channel", "@example_support")
    acknowledgements = []
    attempts = []

    def api(path: str, data: dict[str, Any] | None = None) -> Any:
        if path == "/notices":
            return [{"id": str(i), "telegram_id": str(i)} for i in range(1, 4)]
        acknowledgements.append((path, data["sent"]))

    def deliver(actor: str, notice: dict[str, Any]) -> None:
        attempts.append(actor)
        if actor != "3":
            raise HTTPError("https://example.invalid", 403 if actor == "1" else 503, "", {}, None)

    monkeypatch.setattr(bot, "api", api)
    monkeypatch.setattr(bot, "deliver_notice", deliver)
    bot.notices()
    assert attempts == ["1", "2", "3"]
    assert acknowledgements == [("/notices/1", True), ("/notices/2", False), ("/notices/3", True)]


def test_owner_notice_waits_for_receipt_image(monkeypatch: pytest.MonkeyPatch) -> None:
    telegram_calls = []
    attempts = []

    def photo(*args: Any) -> None:
        attempts.append(args)
        if len(attempts) == 1:
            raise OSError("Temporary image download error")

    def telegram(token: str, action: str, values: dict[str, Any]) -> None:
        telegram_calls.append((action, values))

    monkeypatch.setattr(checkout_admin, "send_receipt", photo)
    order = {
        "kind": "new",
        "status": "review",
        "id": "test",
        "can_approve": True,
        "username": "buyer",
        "quota_gib": 10,
        "total_toman": 80000,
        "receipt": {"file_id": "test_file"},
    }
    assert not checkout_admin.invoice_message("test", 123, order, telegram, notify=True)
    assert not telegram_calls
    assert checkout_admin.invoice_message("test", 123, order, telegram, notify=True)
    assert "Approve payment" in telegram_calls[0][1]["reply_markup"]


@pytest.mark.parametrize("size", [2_999_999, 3_000_000])
def test_receipt_relay_checks_actual_size(monkeypatch: pytest.MonkeyPatch, size: int) -> None:
    from io import BytesIO

    requests = []

    class Opener:
        def open(self, request: Any, *, timeout: int) -> BytesIO:
            requests.append(request)
            if isinstance(request, str):
                return BytesIO(b"\xff\xd8\xff" + b"x" * (size - 3))
            return BytesIO(b'{"ok":true}')

    def telegram(token: str, action: str, values: dict[str, Any]) -> dict[str, Any]:
        assert (token, action, values) == ("123:customer", "getFile", {"file_id": "test_file"})
        return {"result": {"file_path": "photos/receipt.jpg"}}

    monkeypatch.setenv("KEYHOLDER_CUSTOMER_BOT_TOKEN", "123:customer")
    monkeypatch.setattr(checkout_admin, "build_opener", lambda _: Opener())
    args = ("456:owner", 123, "12345678-1234-4234-9234-123456789abc", "test_file", telegram)
    if size == 3_000_000:
        with pytest.raises(ValueError, match="exceeds size limit"):
            checkout_admin.send_receipt(*args)
        assert len(requests) == 1
    else:
        checkout_admin.send_receipt(*args)
        assert requests[1].full_url.endswith("/bot456:owner/sendDocument")
        assert b'filename="receipt.jpg"' in requests[1].data
