"""Bilingual self-service screens rendered in one Telegram message."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any
from urllib.error import HTTPError

from keyholder_admin import customer_bot as ui

TEXT = {
    "en": {
        "join": "Join our Telegram channel to continue.",
        "channel": "Join channel",
        "joined": "I've joined",
        "home": (
            "Welcome to Keyholder\n"
            "Buy a new subscription, renew an existing one, or try the service."
        ),
        "new": "New service",
        "renew": "Renew",
        "trial": "Test account",
        "services": "My services",
        "wallet": "Wallet",
        "support": "Support",
        "plans": "Choose a plan\n30 days · Unlimited devices",
        "offer": "First service discount: {percent}%",
        "username": (
            "Choose a username for your {quota} GB service\n"
            "Send 3–27 English letters or digits, starting with a letter. We'll add five digits."
        ),
        "choose": "Choose a service to renew",
        "empty": "You have no services yet.",
        "draft": "Review your order\n{username} · {quota} GB · 30 days\nPlan: {price:,} toman",
        "intro": "First-service discount: {percent}% ({amount:,} toman)",
        "promo_amount": "Code discount: {amount:,} toman",
        "total": "Total: {total:,} toman",
        "pay": "Continue to payment",
        "promo": "I have a discount code",
        "promo_input": "Send your discount code.",
        "awaiting": (
            "Card transfer\n{username} · {quota} GB · 30 days\n\n"
            "Pay {total:,} toman ({rial:,} rial)\n{owner}\n{card}\n\n"
            "Send the bank receipt as text or an image under 3 MB."
        ),
        "review": "Receipt received\nYour transfer is awaiting bank verification.",
        "applying": "Your service is being prepared.",
        "applied": (
            "Your service is ready\n{username} · {quota} GB\n\n"
            "Keep this subscription link private.\n{url}"
        ),
        "ready": "Your order is complete. Open My services to manage your subscriptions.",
        "quote_expired": "Your quote expired. Start a new order to see the current price.",
        "cancelled": "Order closed\nContact support if you already transferred money.",
        "expired": (
            "Payment window closed\n"
            "If you already transferred money, send your receipt or contact support."
        ),
        "cancel": "Cancel order",
        "confirm": "Cancel only if you haven't transferred money.",
        "continue": "Resume order",
        "trial_offer": "Try Keyholder\n1 GB · 24 hours · One trial per Telegram account",
        "activate": "Activate trial",
        "retry_trial": "Retry activation",
        "balance": (
            "Referral wallet\nBalance: {amount:,} toman\n"
            "Earn 10% of each payment made by customers who join through your link.\n\n{invite}"
        ),
        "copy_link": "Copy link",
        "deadline": "Pay before {time} Tehran time.",
        "invalid": "Check your entry and try again.",
    },
    "fa": {
        "join": "برای ادامه، عضو کانال تلگرام ما شوید.",
        "channel": "عضویت در کانال",
        "joined": "عضو شدم",
        "home": (
            "به کی‌هولدر خوش آمدید\n"
            "سرویس جدید بخرید، سرویس قبلی را تمدید کنید یا یک سرویس آزمایشی بگیرید."
        ),
        "new": "سرویس جدید",
        "renew": "تمدید",
        "trial": "سرویس آزمایشی",
        "services": "سرویس‌های من",
        "wallet": "کیف پول",
        "support": "پشتیبانی",
        "plans": "طرح خود را انتخاب کنید\n۳۰ روز · تعداد دستگاه نامحدود",
        "offer": "تخفیف اولین سرویس: {percent}٪",
        "username": (
            "نام کاربری سرویس {quota} گیگابایتی را انتخاب کنید\n"
            "۳ تا ۲۷ حرف انگلیسی یا رقم بفرستید و با حرف شروع کنید. پنج رقم به آن اضافه می‌کنیم."
        ),
        "choose": "سرویس موردنظر برای تمدید را انتخاب کنید",
        "empty": "هنوز سرویسی ندارید.",
        "draft": "بررسی سفارش\n{username} · {quota} گیگابایت · ۳۰ روز\nقیمت طرح: {price:,} تومان",
        "intro": "تخفیف اولین سرویس: {percent}٪ ({amount:,} تومان)",
        "promo_amount": "تخفیف کد: {amount:,} تومان",
        "total": "مبلغ نهایی: {total:,} تومان",
        "pay": "ادامه و پرداخت",
        "promo": "کد تخفیف دارم",
        "promo_input": "کد تخفیف را بفرستید.",
        "awaiting": (
            "کارت‌به‌کارت\n{username} · {quota} گیگابایت · ۳۰ روز\n\n"
            "{total:,} تومان ({rial:,} ریال) واریز کنید\n{owner}\n{card}\n\n"
            "رسید بانکی را به‌صورت متن یا تصویر کمتر از ۳ مگابایت بفرستید."
        ),
        "review": "رسید دریافت شد\nدر انتظار بررسی واریز.",
        "applying": "سرویس شما در حال آماده‌سازی است.",
        "applied": (
            "سرویس آماده است\n{username} · {quota} گیگابایت\n\nلینک اشتراک را خصوصی نگه دارید.\n"
            "{url}"
        ),
        "ready": "سفارش تکمیل شد. برای مدیریت اشتراک‌ها «سرویس‌های من» را باز کنید.",
        "quote_expired": "مهلت پیش‌فاکتور تمام شد. برای دیدن قیمت فعلی، سفارش جدیدی ثبت کنید.",
        "cancelled": "سفارش بسته شد\nاگر واریز کرده‌اید با پشتیبانی تماس بگیرید.",
        "expired": (
            "مهلت پرداخت تمام شد\n"
            "اگر قبلاً واریز کرده‌اید، رسید را بفرستید یا با پشتیبانی تماس بگیرید."
        ),
        "cancel": "لغو سفارش",
        "confirm": "فقط اگر واریز نکرده‌اید، سفارش را لغو کنید.",
        "continue": "ادامه سفارش",
        "trial_offer": "آزمایش کی‌هولدر\n۱ گیگابایت · ۲۴ ساعت · یک بار برای هر حساب تلگرام",
        "activate": "فعال‌سازی آزمایشی",
        "retry_trial": "تلاش مجدد برای فعال‌سازی",
        "balance": (
            "کیف پول معرفی\nموجودی: {amount:,} تومان\n"
            "از هر پرداخت کسانی که با لینک شما عضو شوند ۱۰٪ اعتبار می‌گیرید.\n\n{invite}"
        ),
        "copy_link": "کپی لینک",
        "deadline": "تا {time} به وقت تهران واریز کنید.",
        "invalid": "ورودی را بررسی کنید و دوباره بفرستید.",
    },
}


class ShopBot(ui.Bot):
    def __init__(self, token: str, key: str, api_base: str, channel: str, support: str):
        super().__init__(token, key, api_base)
        if not re.fullmatch(r"@[A-Za-z0-9_]{5,32}", channel) or not re.fullmatch(
            r"@[A-Za-z0-9_]{5,32}", support
        ):
            raise ValueError("Configure a public channel and a support Telegram username")
        self.channel, self.support = channel, support
        self.inputs: dict[str, tuple[str, str]] = {}

    def api(self, path: str, body: dict[str, Any] | None = None) -> Any:
        return super().api("/shop" + path, body)

    def update(self, update: dict[str, Any]) -> None:
        query = update.get("callback_query")
        message = query.get("message") if query else update.get("message")
        if not message:
            return
        sender = (query or message).get("from", {})
        chat = message.get("chat", {})
        identifier = sender.get("id")
        if (
            chat.get("type") != "private"
            or chat.get("id") != identifier
            or type(identifier) is not int
            or not 0 < identifier < 2**52
            or sender.get("is_bot")
        ):
            return
        actor = str(identifier)
        text = message.get("text", "").strip()
        command, _, payload = text.partition(" ")
        is_start = command.split("@", 1)[0] == "/start"
        try:
            session = self.api("/session/" + actor)
        except HTTPError as error:
            if error.code != 429:
                raise
            if query:
                try:
                    ui.telegram(
                        self.token,
                        "answerCallbackQuery",
                        {
                            "callback_query_id": query["id"],
                            "text": "Try again in a minute.",
                        },
                    )
                except HTTPError:
                    pass
            return
        if query:
            try:
                ui.telegram(self.token, "answerCallbackQuery", {"callback_query_id": query["id"]})
            except HTTPError:
                pass
        mid = session["message_id"] or self.screens.get(actor)
        if query and mid and mid != message["message_id"]:
            return
        mid = mid or (message["message_id"] if query else None)
        action = query["data"] if query else "home" if is_start else "input"
        locale = session["language"] or (
            "fa" if str(sender.get("language_code", "")).startswith("fa") else "en"
        )
        order = session["order"]
        actor_body = {"telegram_id": actor}
        referral = (
            payload[4:] if is_start and re.fullmatch(r"ref_[A-Za-z0-9_-]{1,32}", payload) else ""
        )
        if is_start and not payload.startswith("ref_") and ui.INVITE.fullmatch(payload):
            try:
                super().api("/link", {**actor_body, "code": payload, "language": locale})
            except HTTPError as error:
                if error.code not in {404, 409}:
                    raise

        def tr(key: str, **values: Any) -> str:
            return (TEXT[locale].get(key) or ui.STRINGS[locale][key]).format(**values)

        def btn(key: str, callback: str, style: str | None = None) -> dict[str, Any]:
            return ui.button(tr(key), callback, style)

        def draw(body: str, rows: list[list[dict[str, Any]]], back: str | None = None) -> None:
            self.render(
                actor,
                body,
                rows + ([[btn("back", back)]] if back else []),
                message_id=mid,
                linked=bool(session["language"]),
            )

        if action.startswith("lang:"):
            selected, _, referral = action[5:].partition(":")
            locale = ui.language(selected)
            self.api(
                "/start",
                {
                    **actor_body,
                    "language": locale,
                    "referral_code": referral or None,
                },
            )
            session["language"] = locale
            if mid:
                self.api("/screen", {**actor_body, "message_id": mid})
            action = "home"
        if not session["language"] or action == "language":
            draw(
                "Choose your language / زبان خود را انتخاب کنید",
                [
                    [
                        ui.button("English", f"lang:en:{referral}"),
                        ui.button("فارسی", f"lang:fa:{referral}"),
                    ],
                ],
                "home" if session["language"] else None,
            )
            return
        try:
            member = ui.telegram(
                self.token,
                "getChatMember",
                {
                    "chat_id": self.channel,
                    "user_id": actor,
                },
            )["result"]
        except OSError:
            draw(tr("retry"), [[btn("joined", "home", "primary")]], "language")
            return
        if member["status"] not in {"creator", "administrator", "member"} and not (
            member["status"] == "restricted" and member.get("is_member")
        ):
            draw(
                tr("join"),
                [
                    [{"text": tr("channel"), "url": "https://t.me/" + self.channel[1:]}],
                    [btn("joined", "home", "primary")],
                ],
                "language",
            )
            return

        def order_action(verb: str, order_id: str, data: dict[str, Any] | None = None) -> Any:
            if not ui.ORDER_ID.fullmatch(order_id):
                raise ValueError("Invalid order")
            return self.api(f"/orders/{order_id}/{verb}", {**actor_body, **(data or {})})

        def show(value: dict[str, Any]) -> None:
            state, oid = value["status"], value["id"]
            quota, amount = value["quota_gib"], value["total_toman"]
            self.inputs.pop(actor, None)
            if value["kind"] == "trial" and state in {"draft", "applying"}:
                draw(
                    tr("trial_offer" if state == "draft" else "applying"),
                    [
                        [
                            btn(
                                "activate" if state == "draft" else "retry_trial",
                                "trial:" + oid,
                                "primary",
                            )
                        ],
                    ],
                    "home",
                )
            elif state == "draft":
                price = value["list_toman"]
                summary = tr("draft", username=value["username"], quota=quota, price=price)
                if intro := value["intro_toman"]:
                    summary += "\n" + tr("intro", percent=round(intro * 100 / price), amount=intro)
                if discount := value["promo_toman"]:
                    summary += "\n" + tr("promo_amount", amount=discount)
                summary += "\n" + tr("total", total=amount)
                draw(
                    summary,
                    [
                        [btn("pay", "issue:" + oid, "primary")],
                        [btn("promo", "promo:" + oid)],
                        [btn("cancel", "cancel:" + oid, "danger")],
                    ],
                    "home",
                )
            elif state in {"awaiting", "expired"}:
                self.inputs[actor] = ("receipt", oid)
                rows = [[btn("support", "support")]]
                if state == "awaiting":
                    rows = [
                        [
                            ui.copy_button(tr("copy_card"), value["card"]),
                            ui.copy_button(tr("copy_amount"), str(amount)),
                        ],
                        [btn("cancel", "confirm:" + oid, "danger")],
                    ]
                message = tr(
                    state,
                    username=value["username"],
                    quota=quota,
                    total=amount,
                    rial=amount * 10,
                    card=value.get("card"),
                    owner=value.get("owner"),
                )
                if state == "awaiting":
                    end = datetime.fromisoformat(value["expires_at"]).astimezone(ui.TEHRAN)
                    message += "\n" + tr("deadline", time=end.strftime("%Y-%m-%d %H:%M"))
                draw(message, rows, "home")
            elif state == "applied" and value.get("subscription_url"):
                url = value["subscription_url"]
                draw(
                    tr(state, username=value["username"], quota=quota, url=url),
                    [[ui.copy_button(tr("copy_link"), url)]],
                    "home",
                )
            else:
                draw(tr("ready" if state == "applied" else state), [], "home")

        reply = message.get("reply_to_message") or {}
        if (
            action == "input"
            and actor not in self.inputs
            and order
            and order["status"] in {"awaiting", "expired"}
            and (
                message.get("photo")
                or message.get("document")
                or (mid and reply.get("message_id") == mid)
            )
        ):
            self.inputs[actor] = ("receipt", order["id"])

        try:
            if action != "input":
                self.inputs.pop(actor, None)
            open_order = order and order["status"] in {"draft", "awaiting", "review", "applying"}
            if action == "home":
                rows = [
                    [btn("new", "new", "primary"), btn("renew", "renew")],
                    [btn("trial", "trial"), btn("services", "services")],
                    [
                        btn("wallet", "wallet"),
                        {"text": tr("support"), "url": "https://t.me/" + self.support[1:]},
                    ],
                    [btn("language", "language")],
                ]
                if order:
                    rows.insert(0, [btn("continue" if open_order else "status", "order")])
                draw(tr("home"), rows)
            elif order and (
                action == "order" or (open_order and action in {"new", "renew", "trial"})
            ):
                show(order)
            elif action == "order":
                draw(tr("none"), [], "home")
            elif action == "new" or action.startswith("renew:"):
                service = action.partition(":")[2]
                prefix = "plan:" + service + ":"
                plans = sorted((int(quota), price) for quota, price in session["plans"].items())
                heading = tr("plans")
                if not service and session["intro_percent"]:
                    heading += "\n" + tr("offer", percent=session["intro_percent"])
                draw(
                    heading,
                    [
                        [ui.button(f"{tr('gb', quota=q)} · {p:,}", prefix + str(q))]
                        for q, p in plans
                    ],
                    "renew" if service else "home",
                )
            elif action.startswith("plan:"):
                _, service, quota = action.split(":")
                if service:
                    show(
                        self.api(
                            "/orders",
                            {
                                **actor_body,
                                "kind": "renew",
                                "quota_gib": int(quota),
                                "service": service,
                            },
                        )
                    )
                else:
                    self.inputs[actor] = ("username", quota)
                    draw(tr("username", quota=quota), [], "new")
            elif action in {"renew", "services"}:
                rows = self.api("/services/" + actor)
                if action == "renew":
                    draw(
                        tr("choose" if rows else "empty"),
                        [
                            [ui.button(service["username"], "renew:" + service["id"])]
                            for service in rows
                        ],
                        "home",
                    )
                else:
                    draw(
                        tr("services" if rows else "empty"),
                        [
                            [ui.copy_button(service["username"], service["url"])]
                            if service["url"]
                            else [ui.button(service["username"], "support")]
                            for service in rows
                        ],
                        "home",
                    )
            elif action == "trial":
                show(self.api("/orders", {**actor_body, "kind": "trial"}))
            elif action == "wallet":
                value = self.api("/wallet/" + actor)
                draw(
                    tr("balance", amount=value["toman"], invite=value["invite"]),
                    [[ui.copy_button(tr("copy_link"), value["invite"])]],
                    "home",
                )
            elif action == "support":
                draw(
                    tr("support"),
                    [[{"text": tr("support"), "url": "https://t.me/" + self.support[1:]}]],
                    "home",
                )
            elif action.startswith(("issue:", "cancel:", "trial:")):
                verb, oid = action.split(":")
                show(order_action(verb, oid))
            elif action.startswith("confirm:"):
                draw(tr("confirm"), [[btn("cancel", "cancel:" + action[8:], "danger")]], "order")
            elif action.startswith("promo:"):
                self.inputs[actor] = ("promo", action[6:])
                draw(tr("promo_input"), [], "order")
            elif action == "input" and actor in self.inputs:
                field, value = self.inputs[actor]
                if field == "username":
                    show(
                        self.api(
                            "/orders",
                            {
                                **actor_body,
                                "kind": "new",
                                "quota_gib": int(value),
                                "username": text,
                            },
                        )
                    )
                elif field == "promo":
                    show(order_action("promo", value, {"code": text}))
                else:
                    image = (message.get("photo") or [message.get("document")])[-1]
                    data = (
                        {key: image.get(key) for key in ("file_id", "file_unique_id", "file_size")}
                        if image
                        else {"text": text}
                    )
                    if (
                        image is message.get("document")
                        and image
                        and image.get("mime_type") not in {"image/jpeg", "image/png"}
                    ):
                        raise ValueError("Unsupported image")
                    show(order_action("receipt", value, data))
        except (HTTPError, ValueError) as error:
            status = getattr(error, "code", 0)
            key = (
                "retry"
                if status >= 500 or status == 429
                else "invalid"
                if actor in self.inputs
                else "conflict"
            )
            draw(tr(key), [], "order" if order else "home")
        if len(self.inputs) > 512:
            self.inputs.pop(next(iter(self.inputs)))

    def notices(self) -> None:
        for notice in self.api("/notices"):
            actor = notice["telegram_id"]
            sent = True
            try:
                self.deliver_notice(actor, notice)
            except HTTPError as error:
                if error.code == 429:
                    return
                if error.code != 403:
                    logging.warning("Customer notice delivery failed: HTTP %s", error.code)
                    sent = False
                # Telegram has denied delivery to this chat. The order remains visible in the shop.
            except (OSError, ValueError, KeyError) as error:
                logging.warning("Customer notice delivery failed: %s", type(error).__name__)
                sent = False
            self.api("/notices/" + notice["id"], {"telegram_id": actor, "sent": sent})

    def deliver_notice(self, actor: str, notice: dict[str, Any]) -> None:
        session = self.api("/session/" + actor)
        locale = session["language"]
        url = notice.get("subscription_url")
        key = "cancelled" if notice["status"] == "cancelled" else "applied" if url else "ready"
        text = TEXT[locale][key].format(
            username=notice["username"], quota=notice["quota_gib"], url=url
        )
        buttons = [[ui.button(ui.tr(locale, "back"), "home")]]
        if url:
            buttons.insert(0, [ui.copy_button(TEXT[locale]["copy_link"], url)])
        if session["order"] and session["order"]["id"] == notice["id"]:
            self.render(actor, text, buttons, message_id=session["message_id"])
        else:
            ui.telegram(
                self.token,
                "sendMessage",
                {
                    "chat_id": actor,
                    "text": text,
                    "protect_content": "true",
                    "link_preview_options": '{"is_disabled":true}',
                },
            )
