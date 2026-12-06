from typing import Any
from urllib.error import HTTPError

import pytest

from keyholder_admin import customer_bot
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
            session["language"] = data["language"]
        else:
            assert path == "/screen"
            session["message_id"] = data["message_id"]
        return {"saved": True}

    monkeypatch.setattr(customer_bot, "telegram", telegram)
    monkeypatch.setattr(bot, "api", api)
    chat = {"id": 100001, "type": "private"}
    sender = {"id": chat["id"]}
    bot.update({"message": {"chat": chat, "from": sender, "text": "/start"}})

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

    tap("lang:en")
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
        acknowledgements.append(path)

    def deliver(actor: str, notice: dict[str, Any]) -> None:
        attempts.append(actor)
        if actor != "3":
            raise HTTPError("https://example.invalid", 403 if actor == "1" else 503, "", {}, None)

    monkeypatch.setattr(bot, "api", api)
    monkeypatch.setattr(bot, "deliver_notice", deliver)
    bot.notices()
    assert attempts == ["1", "2", "3"]
    assert acknowledgements == ["/notices/1", "/notices/3"]
