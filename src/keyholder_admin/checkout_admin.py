"""Owner approval commands and private invoice notifications."""

from __future__ import annotations

import json
import logging
import queue
import re
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.error import HTTPError
from uuid import UUID
from zoneinfo import ZoneInfo

TEHRAN = ZoneInfo("Asia/Tehran")
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

HELP = (
    "/checkout invite CUSTOMER — create a 30-minute linking invitation\n"
    "/checkout — list recent invoices and open reviews\n"
    "/checkout show ORDER — see exact amount and bank match window\n"
    "Check your bank history, then tap Approve payment on the invoice.\n"
    "/checkout cancel ORDER — close an unpaid invoice\n"
    "/checkout unlink CUSTOMER — remove verified Telegram access"
)


def bank_time(value: str) -> str:
    value = value.translate(DIGITS)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?", value):
        raise ValueError("Enter the bank date and time as YYYY-MM-DDTHH:MM:SS.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("Enter a valid bank date and time.") from None
    return (parsed if parsed.tzinfo else parsed.replace(tzinfo=TEHRAN)).isoformat()


def summary(value: dict[str, Any]) -> str:
    title = f"{value['id']} · {value['customer']}"
    toman = value["total_toman"]
    amount = f"Exact transfer {toman:,} toman ({toman * 10:,} rial) · {value['quota_gib']} GB"
    status = {
        "awaiting": "Invoice issued",
        "review": "Customer reported a transfer",
        "applying": "Payment recorded, quota update pending",
        "applied": "Quota credited",
        "cancelled": "Cancelled",
        "expired": "Invoice expired",
    }[value["status"]]
    if value["status"] in {"awaiting", "review", "expired"}:
        issued = datetime.fromisoformat(value["issued_at"]).astimezone(TEHRAN)
        expiry = datetime.fromisoformat(value["expires_at"]).astimezone(TEHRAN)
        window = f"{issued:%Y-%m-%d %H:%M:%S} → {expiry:%Y-%m-%d %H:%M:%S} Tehran"
        instruction = (
            "Tap Approve payment after matching one incoming transfer in your bank history."
            if value["can_approve"]
            else "Approval window closed. Reconcile any transfer manually."
        )
        return (
            f"{title}\n{status}\n{amount}\nReceiving account {value['receiving_account']}\n"
            f"Match one bank transfer in {window}\n{instruction}"
        )
    if value.get("retry"):
        status += ". Tap Retry quota update."
    if value.get("manual_review"):
        status += ". Review the current Marzban plan before proceeding."
    return f"{title}\n{amount}\n{status}"


def order_id(value: str) -> str:
    try:
        return str(UUID(value))
    except (ValueError, TypeError):
        raise ValueError("Use the full checkout order ID.") from None


def action(words: list[str]) -> tuple[str, dict[str, Any]]:
    if not words or words == ["list"]:
        return "checkout-list", {}
    verb, *args = words
    if verb in {"invite", "unlink"} and len(args) == 1:
        return "checkout-" + verb, {"customer": args[0]}
    if verb == "show" and len(args) == 1:
        return "checkout-show", {"order_id": order_id(args[0])}
    if verb == "approve" and len(args) == 4:
        identifier, amount, timestamp, reference = args
        normalized = amount.translate(DIGITS).replace(",", "").replace("٬", "")
        reference = reference.translate(DIGITS)
        if not re.fullmatch(r"[1-9][0-9]{0,13}", normalized):
            raise ValueError("Enter the exact credited amount in toman.")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", reference):
            raise ValueError("Enter the bank's transaction reference.")
        return "checkout-approve", {
            "order_id": order_id(identifier),
            "amount_toman": int(normalized),
            "received_at": bank_time(timestamp),
            "reference": reference,
        }
    if verb == "cancel" and len(args) == 1:
        return "checkout-cancel", {"order_id": order_id(args[0])}
    raise ValueError(HELP)


def command(words: list[str], dispatch: Any) -> str:
    if words == ["help"]:
        return HELP
    if words[:1] == ["approve"]:
        return "Open the invoice with /checkout show ORDER and tap Approve payment."
    operation, args = action(words)
    return render(operation, dispatch(operation, args))


def render(operation: str, result: Any) -> str:
    if operation == "checkout-invite":
        return "Send this one-use link privately. It expires after 30 minutes.\n" + result["invite"]
    if operation == "checkout-unlink":
        return "Telegram access unlinked."
    if isinstance(result, list):
        return "\n\n".join(summary(order) for order in result) or "No recent invoices."
    return summary(result)


@dataclass(frozen=True)
class Approval:
    order_id: str
    message_id: int


def approval_from_callback(query: dict[str, Any], admin_id: int) -> Approval | None:
    message = query.get("message") or {}
    chat = message.get("chat") or {}
    sender = query.get("from") or {}
    identifier = message.get("message_id")
    data = query.get("data")
    if (
        sender.get("id") != admin_id
        or sender.get("is_bot")
        or chat.get("type") != "private"
        or chat.get("id") != admin_id
        or type(identifier) is not int
        or identifier <= 0
        or not isinstance(data, str)
        or not data.startswith("approve:")
    ):
        return None
    try:
        return Approval(order_id(data.removeprefix("approve:")), identifier)
    except ValueError:
        return None


def invoice_message(
    token: str,
    admin_id: int,
    order: dict[str, Any],
    telegram: Any,
    *,
    message_id: int | None = None,
) -> None:
    rows = []
    if order.get("can_approve"):
        label = "Retry quota update" if order["status"] == "applying" else "Approve payment"
        rows = [[{"text": label, "callback_data": "approve:" + order["id"], "style": "success"}]]
    values = {
        "chat_id": str(admin_id),
        "text": summary(order),
        "reply_markup": json.dumps({"inline_keyboard": rows}),
    }
    if message_id is None:
        telegram(token, "sendMessage", {**values, "protect_content": "true"})
    else:
        try:
            telegram(token, "editMessageText", {**values, "message_id": str(message_id)})
        except HTTPError as error:
            if error.code != 400 or b"message is not modified" not in error.read(8192):
                raise


def show_invoice(text: Any) -> str | None:
    if not isinstance(text, str):
        return None
    words = text.split()
    if len(words) == 3 and words[0].split("@", 1)[0] == "/checkout" and words[1] == "show":
        return order_id(words[2])
    return None


class OwnerCheckout:
    """Connect checkout actions to either management bot's existing worker."""

    def __init__(self, token: str, admin_id: int, dispatch: Any, telegram: Any):
        self.token = token
        self.admin_id = admin_id
        self.dispatch = dispatch
        self.telegram = telegram

    def show(self, order: dict[str, Any], message_id: int | None = None) -> None:
        invoice_message(self.token, self.admin_id, order, self.telegram, message_id=message_id)

    def handle(self, item: Any) -> bool:
        if isinstance(item, Approval):
            order = self.dispatch("checkout-approve-tap", {"order_id": item.order_id})
            self.show(order, item.message_id)
        elif identifier := show_invoice(item):
            self.show(self.dispatch("checkout-show", {"order_id": identifier}))
        else:
            return False
        return True

    def enqueue(self, query: dict[str, Any], work: queue.Queue[tuple[Any, float]]) -> None:
        approval = approval_from_callback(query, self.admin_id)
        if not approval:
            return
        try:
            work.put_nowait((approval, time.time()))
            feedback = "Checking approval…"
        except queue.Full:
            feedback = "Busy. Tap again in a moment."
        try:
            self.telegram(
                self.token,
                "answerCallbackQuery",
                {"callback_query_id": query["id"], "text": feedback},
            )
        except HTTPError:
            pass

    def start_notices(self) -> None:
        threading.Thread(target=self.send_notices, name="checkout-notices", daemon=True).start()

    def send_notices(self) -> None:
        while True:
            try:
                for notice in self.dispatch("checkout-notices", {}):
                    sent = False
                    try:
                        self.show(notice)
                        sent = True
                    except Exception as error:
                        logging.warning("Owner checkout notice failed: %s", type(error).__name__)
                    self.dispatch(
                        "checkout-notice-result", {"notice_id": notice["notice_id"], "sent": sent}
                    )
            except Exception as error:
                logging.warning("Owner checkout poll failed: %s", type(error).__name__)
            time.sleep(20)


def add_parsers(group: Any, leaf: Any) -> None:
    _, commands = group("checkout", "Review Telegram checkout and link customer accounts.")
    for name in ("list", "show", "invite", "unlink", "approve", "cancel"):
        p = leaf("checkout", commands, name, "checkout-" + name, f"Checkout {name}.")
        if name in {"invite", "unlink"}:
            p.add_argument("customer")
        elif name != "list":
            p.add_argument("order_id")
        if name == "approve":
            p.add_argument("amount_toman", help="Exact credited amount in toman")
            p.add_argument("received_at", help="Bank date and time, default timezone Asia/Tehran")
            p.add_argument("reference", help="Reference verified in bank history")
        if name in {"approve", "unlink", "cancel"}:
            p.add_argument("--confirm", action="store_true", required=True)
