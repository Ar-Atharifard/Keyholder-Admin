"""Single-message Telegram checkout using the private customer API."""

from __future__ import annotations

import json
import logging
import os
import re
import time
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from zoneinfo import ZoneInfo

from keyholder_admin.management_bot import TOKEN_PATTERN, private_state, save_state, telegram

ORDER_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
INVITE = re.compile(r"[A-Za-z0-9_-]{24,64}")
TEHRAN = ZoneInfo("Asia/Tehran")
OPEN = {"awaiting", "review", "applying"}

STRINGS = {
    "en": {
        "invite": "Ask the owner for a private account-link invitation to get started.",
        "home": "Keyholder\nBuy quota or check your latest payment.",
        "buy": "Buy quota",
        "quota": "Choose quota for 30 days\n{price:,} toman per GB.",
        "gb": "{quota} GB",
        "quote": (
            "{quota} GB · 30 days\n{total:,} toman\nYour exact transfer amount will be shown next."
        ),
        "bank": "Continue to card transfer",
        "card": (
            "Card transfer · {quota} GB\n\n"
            "Pay exactly {total:,} toman ({rial:,} rial)\n{owner}\n{card}\n\n"
            "Pay before {expiry} Tehran time. If you already paid, tap I transferred.\n"
            "Order {id}"
        ),
        "copy_card": "Copy card",
        "copy_amount": "Copy toman amount",
        "paid": "I transferred",
        "confirm_cancel": "Cancel this invoice only if you have not sent any money.",
        "cancel": "Cancel unpaid invoice",
        "status": "Order status",
        "review": "Awaiting bank verification\n{total:,} toman · {quota} GB\nOrder {id}",
        "applying": "Payment verified. Your quota update is pending.\nOrder {id}",
        "applied": "Your {quota} GB renewal was credited. Use your existing link.\nOrder {id}",
        "cancelled": "Invoice cancelled. Contact the owner if you already sent money.\nOrder {id}",
        "expired": (
            "Invoice expired. Do not pay {total:,} toman now.\n"
            "If you already sent the transfer, tap I transferred.\nOrder {id}"
        ),
        "none": "You have no order yet.",
        "language": "Language",
        "back": "‹ Back",
        "conflict": "This action is unavailable. Check your order or contact the owner.",
        "retry": "Service is temporarily unavailable. Please try again.",
    },
    "fa": {
        "invite": "برای شروع، لینک خصوصی اتصال حساب را از مدیر بگیرید.",
        "home": "کی‌هولدر\nحجم بخرید یا وضعیت آخرین پرداخت را ببینید.",
        "buy": "خرید حجم",
        "quota": "حجم را برای ۳۰ روز انتخاب کنید\nهر گیگابایت {price:,} تومان.",
        "gb": "{quota} گیگابایت",
        "quote": (
            "{quota} گیگابایت · ۳۰ روز\n{total:,} تومان\n"
            "مبلغ دقیق واریز در مرحله بعد نمایش داده می‌شود."
        ),
        "bank": "ادامه با کارت‌به‌کارت",
        "card": (
            "کارت‌به‌کارت · {quota} گیگابایت\n\n"
            "دقیقاً {total:,} تومان ({rial:,} ریال) واریز کنید\n{owner}\n{card}\n\n"
            "تا {expiry} به وقت تهران فرصت دارید. اگر واریز کردید، «واریز کردم» را بزنید.\n"
            "سفارش {id}"
        ),
        "copy_card": "کپی شماره کارت",
        "copy_amount": "کپی مبلغ تومان",
        "paid": "واریز کردم",
        "confirm_cancel": "تنها اگر مبلغی واریز نکرده‌اید، این فاکتور را لغو کنید.",
        "cancel": "لغو فاکتور پرداخت‌نشده",
        "status": "وضعیت سفارش",
        "review": "در انتظار بررسی واریز\n{total:,} تومان · {quota} گیگابایت\nسفارش {id}",
        "applying": "پرداخت تأیید شد. افزایش حجم در حال انجام است.\nسفارش {id}",
        "applied": "تمدید {quota} گیگابایتی انجام شد. از همان لینک قبلی استفاده کنید.\nسفارش {id}",
        "cancelled": "فاکتور لغو شد. اگر واریز کرده‌اید با مدیر تماس بگیرید.\nسفارش {id}",
        "expired": (
            "فاکتور منقضی شده است. اکنون {total:,} تومان واریز نکنید.\n"
            "اگر قبلاً واریز کرده‌اید، «واریز کردم» را بزنید.\nسفارش {id}"
        ),
        "none": "هنوز سفارشی ندارید.",
        "language": "زبان",
        "back": "بازگشت ›",
        "conflict": "این گزینه در دسترس نیست. وضعیت سفارش را ببینید یا با مدیر تماس بگیرید.",
        "retry": "سرویس موقتاً در دسترس نیست. دوباره تلاش کنید.",
    },
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def language(value: Any) -> str:
    return "fa" if value == "fa" else "en"


def tr(locale: str, key: str, **values: Any) -> str:
    return STRINGS[locale][key].format(**values)


def button(text: str, action: str, style: str | None = None) -> dict[str, Any]:
    value = {"text": text, "callback_data": action}
    if style:
        value["style"] = style
    return value


def copy_button(text: str, value: str) -> dict[str, Any]:
    return {"text": text, "copy_text": {"text": value}}


class Bot:
    def __init__(self, token: str, key: str, api_base: str):
        url = urlsplit(api_base)
        if (
            url.scheme != "http"
            or url.hostname not in {"127.0.0.1", "::1"}
            or url.username
            or url.password
            or url.path not in {"", "/"}
            or url.query
            or url.fragment
        ):
            raise ValueError("Checkout client requires the private loopback API")
        self.token = token
        self.key = key
        self.base = api_base.rstrip("/") + "/checkout"
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        self.screens: dict[str, int] = {}

    def api(self, path: str, body: dict[str, Any] | None = None) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        with self.opener.open(
            Request(self.base + path, data=data, headers=headers), timeout=20
        ) as r:
            return json.loads(r.read(1024 * 1024))

    def render(
        self,
        actor: str,
        text: str,
        rows: list[list[dict[str, Any]]],
        *,
        message_id: int | None = None,
        linked: bool = True,
    ) -> None:
        message_id = message_id or self.screens.get(actor)
        title, separator, remainder = text.partition("\n")
        values = {
            "chat_id": actor,
            "text": f"<b>{escape(title)}</b>" + separator + escape(remainder),
            "parse_mode": "HTML",
            "link_preview_options": '{"is_disabled":true}',
            "reply_markup": json.dumps({"inline_keyboard": rows}),
        }
        if message_id:
            try:
                telegram(self.token, "editMessageText", {**values, "message_id": str(message_id)})
            except HTTPError as error:
                if error.code != 400:
                    raise
                description = json.loads(error.read(8192)).get("description", "").lower()
                if "message is not modified" in description:
                    return
                if not any(
                    marker in description
                    for marker in (
                        "message to edit not found",
                        "message can't be edited",
                        "message_id_invalid",
                    )
                ):
                    raise
            else:
                return
        result = telegram(self.token, "sendMessage", {**values, "protect_content": "true"})
        new_id = result["result"]["message_id"]
        self.screens[actor] = new_id
        if len(self.screens) > 512:
            self.screens.pop(next(iter(self.screens)))
        if linked:
            self.api("/screen", {"telegram_id": actor, "message_id": new_id})

    def show_order(
        self, actor: str, locale: str, order: dict[str, Any] | None, mid: int | None
    ) -> None:
        back = [button(tr(locale, "back"), "home")]
        if not order:
            self.render(actor, tr(locale, "none"), [back], message_id=mid)
            return
        status = order["status"]
        if status == "awaiting" and "card" not in order:
            order = self.api(f"/orders/{order['id']}/{actor}")
            status = order["status"]
        args = {"id": order["id"], "quota": order["quota_gib"], "total": order["total_toman"]}
        rows = [back]
        if status == "awaiting":
            expiry = datetime.fromisoformat(order["expires_at"]).astimezone(TEHRAN)
            args.update(
                card=order["card"],
                owner=order["owner"],
                rial=order["total_toman"] * 10,
                expiry=expiry.strftime("%H:%M:%S · %Y-%m-%d"),
            )
            rows = [
                [
                    copy_button(tr(locale, "copy_card"), order["card"]),
                    copy_button(tr(locale, "copy_amount"), str(order["total_toman"])),
                ],
                [button(tr(locale, "paid"), "paid:" + order["id"], "success")],
                [button(tr(locale, "cancel"), "confirm:" + order["id"])],
                back,
            ]
            status = "card"
        elif status == "expired":
            rows.insert(0, [button(tr(locale, "paid"), "paid:" + order["id"])])
        self.render(actor, tr(locale, status, **args), rows, message_id=mid)

    def update(self, update: dict[str, Any]) -> None:
        query = update.get("callback_query")
        message = (query or {}).get("message") if query else update.get("message")
        sender = (query or message or {}).get("from") or {}
        chat = (message or {}).get("chat") or {}
        if (
            chat.get("type") != "private"
            or chat.get("id") != sender.get("id")
            or type(sender.get("id")) is not int
            or not 0 < sender["id"] < 2**52
            or sender.get("is_bot")
        ):
            return
        actor = str(sender["id"])
        fallback = "fa" if str(sender.get("language_code", "")).startswith("fa") else "en"
        text = str(message.get("text", ""))
        cmd, _, code = text.partition(" ")
        cmd = cmd.split("@", 1)[0]
        action = (
            str(query.get("data", ""))
            if query
            else {"/buy": "buy", "/status": "status"}.get(cmd, "home")
        )
        mid = message.get("message_id") if query else self.screens.get(actor)
        if query:
            try:
                telegram(self.token, "answerCallbackQuery", {"callback_query_id": query["id"]})
            except HTTPError:
                pass
        locale = fallback
        linked = False
        try:
            try:
                session = self.api("/session/" + actor)
            except HTTPError as error:
                if error.code != 404:
                    raise
                session = None
            if session:
                linked = True
                locale = language(session["language"])
                current_mid = session.get("message_id")
                if query and current_mid and mid != current_mid:
                    return
                mid = current_mid or mid
            payload = {"telegram_id": actor}
            if cmd == "/start" and not query and INVITE.fullmatch(code):
                action = "language"
            if action == "language" or (not linked and not action.startswith("lang:")):
                prefix = code if not query and cmd == "/start" and INVITE.fullmatch(code) else ""
                self.render(
                    actor,
                    "Choose your language / زبان خود را انتخاب کنید",
                    [[button("English", "lang:en:" + prefix), button("فارسی", "lang:fa:" + prefix)]]
                    + ([[button(tr(locale, "back"), "home")]] if linked else []),
                    message_id=mid,
                    linked=linked,
                )
                return
            if action.startswith("lang:"):
                _, value, invite = action.split(":", 2)
                locale = language(value)
                if invite and INVITE.fullmatch(invite):
                    try:
                        self.api("/link", {**payload, "code": invite, "language": locale})
                    except HTTPError as error:
                        if not linked or error.code not in {404, 409}:
                            raise
                    if mid:
                        self.api("/screen", {**payload, "message_id": mid})
                    linked = True
                elif linked:
                    self.api("/language", {**payload, "language": locale})
                action = "home"
            if not linked:
                self.render(
                    actor,
                    tr(locale, "invite"),
                    [[button(tr(locale, "language"), "language")]],
                    message_id=mid,
                    linked=False,
                )
                return
            if action == "home":
                self.render(
                    actor,
                    tr(locale, "home"),
                    [
                        [button(tr(locale, "buy"), "buy", "primary")],
                        [
                            button(tr(locale, "status"), "status"),
                            button(tr(locale, "language"), "language"),
                        ],
                    ],
                    message_id=mid,
                )
                return
            order = session["order"]
            if action == "status" or (action == "buy" and order and order["status"] in OPEN):
                self.show_order(actor, locale, order, mid)
                return
            if action == "buy":
                options = [
                    button(tr(locale, "gb", quota=q), f"quota:{q}") for q in session["quotas"]
                ]
                rows = [options[i : i + 2] for i in range(0, len(options), 2)]
                self.render(
                    actor,
                    tr(locale, "quota", price=session["price_toman"]),
                    rows + [[button(tr(locale, "back"), "home")]],
                    message_id=mid,
                )
                return
            if action.startswith("quota:"):
                quota = int(action.split(":")[1])
                if quota not in session["quotas"]:
                    raise ValueError("Unknown quota")
                total = quota * session["price_toman"]
                self.render(
                    actor,
                    tr(locale, "quote", total=total, quota=quota),
                    [
                        [button(tr(locale, "bank"), f"pay:{quota}:{total}", "primary")],
                        [button(tr(locale, "back"), "buy")],
                    ],
                    message_id=mid,
                )
                return
            if action.startswith("pay:"):
                _, quota, total = action.split(":", 2)
                result = self.api(
                    "/orders", {**payload, "quota_gib": int(quota), "price_toman": int(total)}
                )
                self.show_order(actor, locale, result, mid)
                return
            verb, identifier = action.split(":", 1)
            if not ORDER_ID.fullmatch(identifier) or verb not in {"confirm", "paid", "cancel"}:
                raise ValueError("Invalid action")
            if verb == "confirm":
                self.render(
                    actor,
                    tr(locale, "confirm_cancel"),
                    [
                        [button(tr(locale, "cancel"), f"cancel:{identifier}", "danger")],
                        [button(tr(locale, "back"), "status")],
                    ],
                    message_id=mid,
                )
            else:
                result = self.api(f"/orders/{identifier}/{verb}", payload)
                self.show_order(actor, locale, result, mid)
        except (HTTPError, ValueError) as error:
            code = getattr(error, "code", 0)
            key = "retry" if code >= 500 else "conflict" if linked else "invite"
            self.render(
                actor,
                tr(locale, key),
                [[button(tr(locale, "back"), "home")]],
                message_id=mid,
                linked=linked,
            )

    def notices(self) -> None:
        for notice in self.api("/notices"):
            sent = False
            try:
                actor = notice["telegram_id"]
                session = self.api("/session/" + actor)
                current = session["order"]
                if current and current["id"] == notice["id"]:
                    self.show_order(
                        actor, language(session["language"]), notice, session["message_id"]
                    )
                sent = True
            except Exception as error:
                logging.warning("Checkout screen update failed: %s", type(error).__name__)
            self.api("/notices", {"notice_id": notice["notice_id"], "sent": sent})


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    token = os.getenv("KEYHOLDER_CUSTOMER_BOT_TOKEN", "")
    key = os.getenv("KEYHOLDER_CHECKOUT_KEY", "")
    if not TOKEN_PATTERN.fullmatch(token) or len(key) < 32:
        raise SystemExit("Invalid checkout bot credentials")
    api_base = os.getenv("KEYHOLDER_CHECKOUT_API_URL", "http://127.0.0.1:18000")
    channel = os.getenv("KEYHOLDER_CUSTOMER_SHOP_CHANNEL", "")
    bot: Bot
    if channel:
        from keyholder_admin.shop_bot import ShopBot

        bot = ShopBot(
            token, key, api_base, channel, os.getenv("KEYHOLDER_CUSTOMER_SHOP_SUPPORT", "")
        )
    else:
        bot = Bot(token, key, api_base)
    state_path = Path(
        os.getenv("KEYHOLDER_CUSTOMER_BOT_STATE", "/var/lib/keyholder-customer-bot/state.json")
    )
    state = private_state(state_path)
    while True:
        try:
            bot.notices()
        except (OSError, ValueError, KeyError) as error:
            logging.warning("Customer notice poll failed: %s", type(error).__name__)
        try:
            payload = telegram(
                token,
                "getUpdates",
                {
                    "offset": str(state.get("offset", 0)),
                    "timeout": "12",
                    "limit": "10",
                    "allowed_updates": '["message","callback_query"]',
                },
            )
            for update in payload["result"]:
                try:
                    bot.update(update)
                except HTTPError as error:
                    if error.code != 429:
                        raise
                state["offset"] = int(update["update_id"]) + 1
                save_state(state_path, state)
        except Exception as error:
            logging.warning("Customer bot retry: %s", type(error).__name__)
            time.sleep(5)


if __name__ == "__main__":
    main()
