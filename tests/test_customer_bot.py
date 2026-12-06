import json
from queue import Queue
from typing import Any

from keyholder_admin import checkout_admin, customer_bot

ORDER = "f62195ac-0f01-4d90-944e-7312dd7e5087"
USER = 100012345678


def test_checkout_navigates_by_editing_the_same_private_message(monkeypatch: Any) -> None:
    calls: list[tuple[str, Any]] = []
    telegram_calls: list[tuple[str, dict[str, str]]] = []
    bot = customer_bot.Bot("synthetic-token", "synthetic-key", "http://127.0.0.1:18000")
    latest: list[dict[str, Any]] = []
    payment = {
        "id": ORDER,
        "status": "awaiting",
        "card": "1234567812345678",
        "owner": "Synthetic Owner",
        "quota_gib": 5,
        "total_toman": 99_342,
        "expires_at": "2026-11-25T14:30:00Z",
    }

    def call(path: str, body: Any = None) -> dict[str, Any]:
        calls.append((path, body))
        if path.startswith("/session/"):
            return {
                "language": "fa",
                "order": latest[-1] if latest else None,
                "quotas": [5],
                "price_toman": 20_000,
                "message_id": 65,
            }
        if path.endswith("/paid"):
            return {**payment, "status": "review"}
        if path == "/notices":
            return [
                {
                    **payment,
                    "status": "applied",
                    "telegram_id": str(USER),
                    "language": "fa",
                    "notice_id": ORDER,
                    "message_id": 65,
                }
            ]  # type: ignore[return-value]
        return payment

    def send(_: str, method: str, values: dict[str, str]) -> dict[str, Any]:
        telegram_calls.append((method, values))
        return {"ok": True}

    monkeypatch.setattr(bot, "api", call)
    monkeypatch.setattr(customer_bot, "telegram", send)
    update = {
        "callback_query": {
            "id": "synthetic",
            "from": {"id": USER},
            "message": {"chat": {"id": USER, "type": "group"}, "message_id": 65},
            "data": "pay:5:100000",
        }
    }
    bot.update(update)
    assert not calls
    update["callback_query"]["message"]["chat"]["type"] = "private"
    for action in ("home", "buy", "quota:5", "buy", "quota:5", "pay:5:100000", "paid:" + ORDER):
        update["callback_query"]["data"] = action
        bot.update(update)
    latest.append({**payment, "status": "applied"})
    bot.notices()
    assert ("/orders", {"telegram_id": str(USER), "quota_gib": 5, "price_toman": 100_000}) in calls
    assert all(method in {"editMessageText", "answerCallbackQuery"} for method, _ in telegram_calls)
    edits = [values for method, values in telegram_calls if method == "editMessageText"]
    assert len(edits) == 8 and all(values["message_id"] == "65" for values in edits)
    instructions = edits[5]
    assert "99,342" in instructions["text"] and "993,420" in instructions["text"]
    buttons = json.loads(instructions["reply_markup"])["inline_keyboard"][0]
    assert buttons[1]["copy_text"]["text"] == "99342"
    assert "همان لینک قبلی" in edits[-1]["text"]


def test_owner_parses_bank_amount_date_and_reference() -> None:
    operation, data = checkout_admin.action(
        ["approve", ORDER, "۱۲۹٬۳۴۲", "2026-11-25T14:01:35", "bank2026"]
    )
    assert operation == "checkout-approve"
    assert data == {
        "order_id": ORDER,
        "amount_toman": 129342,
        "received_at": "2026-11-25T14:01:35+03:30",
        "reference": "bank2026",
    }


def test_owner_approval_button_is_private_and_bound_to_order() -> None:
    telegram_calls: list[tuple[str, dict[str, str]]] = []
    order = {
        "id": ORDER,
        "customer": "Synthetic",
        "total_toman": 99_342,
        "quota_gib": 5,
        "issued_at": "2026-11-25T14:00:00Z",
        "expires_at": "2026-11-25T15:00:00Z",
        "receiving_account": "bank",
        "status": "review",
        "can_approve": True,
    }

    def telegram(_: str, method: str, values: dict[str, str]) -> None:
        telegram_calls.append((method, values))

    checkout_admin.invoice_message("synthetic", USER, order, telegram)
    _, message = telegram_calls[0]
    markup = json.loads(message["reply_markup"])
    assert "99,342" in message["text"]
    query = {
        "id": "synthetic-callback",
        "from": {"id": USER},
        "data": markup["inline_keyboard"][0][0]["callback_data"],
        "message": {"chat": {"id": USER, "type": "private"}, "message_id": 15},
    }
    assert checkout_admin.approval_from_callback(query, USER + 1) is None
    assert checkout_admin.approval_from_callback(query, USER) == checkout_admin.Approval(ORDER, 15)
    dispatches = []

    def dispatch(operation: str, args: dict[str, Any]) -> dict[str, Any]:
        dispatches.append((operation, args))
        return {**order, "status": "applied", "can_approve": False}

    worker: Queue[tuple[Any, float]] = Queue(maxsize=1)
    owner = checkout_admin.OwnerCheckout("synthetic", USER, dispatch, telegram)
    owner.enqueue({**query, "from": {"id": USER + 1}}, worker)
    assert worker.empty()
    owner.enqueue(query, worker)
    request, _ = worker.get_nowait()
    assert owner.handle(request)
    assert dispatches == [("checkout-approve-tap", {"order_id": ORDER})]
    method, edited = telegram_calls[-1]
    assert method == "editMessageText" and edited["message_id"] == "15"
    assert json.loads(edited["reply_markup"]) == {"inline_keyboard": []}
