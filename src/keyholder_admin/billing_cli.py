"""Administrator grammar for the private ledger and receipt lifecycle."""

import argparse
import base64
import json
import os
import sys
from pathlib import Path
from typing import Any
from uuid import uuid4

SALE_FIELDS = {
    "customer": "Customer username",
    "quota": "Quota in GB",
    "days": "Duration in days",
    "amount": "Agreed price",
    "receiving_account": "Receiving bank account alias",
}

GROUP_HELP = {
    "sale": "Record a verified sale and deliver a new subscription.",
    "purchase": "Record purchases and outstanding amounts.",
    "payment": "Record and verify incoming bank payments.",
    "referral": "Attribute recommendations and list gift eligibility.",
    "gift": "Record delivered referral gifts and corrections.",
    "receipt": "Upload, retrieve and protect private receipt images.",
    "storage": "Inspect storage budgets and preview safe image cleanup.",
    "billing": "Inspect balances and financial action history.",
}


def add_parsers(group: Any, leaf: Any) -> None:
    _, sales = group("sale")
    for action in ("new", "record", "show", "resume", "list", "receipt"):
        p = leaf(
            "sale",
            sales,
            action,
            "sale-" + action,
            {
                "new": "Record payment and activate a new account.",
                "record": "Record a verified sale for an existing customer.",
                "receipt": "Attach a receipt using its sale ID.",
                "list": "List recent sales and their activation status.",
                "show": "Check a sale and its activation status.",
                "resume": "Resume delivery of a recorded new-account sale.",
            }[action],
        )
        if action == "list":
            continue
        if action in {"show", "resume", "receipt"}:
            p.add_argument("id", help="Sale ID")
            if action == "resume":
                p.add_argument("--save-link", type=Path)
            if action == "receipt":
                p.add_argument("file", type=Path)
                p.add_argument("--key", help="Reuse this key after an uncertain upload")
            continue
        p.add_argument("customer", nargs="?", help="New username or existing customer selector")
        p.add_argument("--quota", help="Quota in GB as shown in Marzban")
        p.add_argument("--days", type=int)
        p.add_argument("--amount", help="Agreed price in the selected unit")
        p.add_argument(
            "--unit",
            choices=["toman", "currency"],
            default="toman",
            help="Defaults to toman. Use currency for rial.",
        )
        p.add_argument("--received", help="Actual received amount if different from the price")
        p.add_argument("--receiving-account", help="Nonsecret bank account alias")
        p.add_argument("--reference", help="Bank transaction reference")
        p.add_argument("--received-at", help="ISO timestamp with timezone")
        p.add_argument("--description", help="Optional purchase description")
        p.add_argument("--referrer", help="Existing customer who referred this buyer")
        p.add_argument("--key", help="Reuse this sale ID after an uncertain response")
        p.add_argument(
            "--confirm",
            action="store_true",
            dest="confirmed",
            help="Attest that you verified the funds in bank history",
        )
        if action == "new":
            for flag in ("name", "phone", "telegram", "inbounds"):
                p.add_argument("--" + flag)
            p.add_argument("--save-link", type=Path)
    specs = {
        "purchase": ["create", "list", "show", "cancel"],
        "payment": [
            "create",
            "list",
            "show",
            "confirm",
            "void",
            "refund",
            "allocate",
            "allocations",
            "refunds",
            "unallocate",
        ],
        "referral": ["create", "list"],
        "gift": ["create", "list", "reverse"],
        "receipt": ["upload", "list", "download", "keep", "release"],
        "storage": ["status", "reconcile", "reservations", "cleanup", "release-reservation"],
        "billing": ["balances", "actions"],
    }
    for resource, actions in specs.items():
        _, commands = group(resource)
        for action in actions:
            operation = f"billing-{resource}-{action}"
            p = leaf(
                resource,
                commands,
                action,
                operation,
                f"{action.capitalize()} {resource} records; use --help for required fields.",
            )
            p.add_argument("--key", help="Retry identity; generated and printed if omitted")
            customer = (resource in {"purchase", "payment", "referral"} and action == "create") or (
                resource == "billing" and action == "balances"
            )
            if customer:
                p.add_argument("customer", help="Existing customer selector")
            if action == "list" and resource in {"purchase", "payment", "referral", "gift"}:
                p.add_argument(
                    "--customer", help="Customer selector; for referrals/gifts, the recommender"
                )
            if action in {
                "show",
                "cancel",
                "confirm",
                "void",
                "refund",
                "allocate",
                "allocations",
                "refunds",
                "unallocate",
                "reverse",
                "upload",
                "download",
                "keep",
                "release",
                "release-reservation",
            } or (resource == "receipt" and action == "list"):
                p.add_argument("id", help="Record UUID (allocation UUID for unallocate)")
            if resource in {"purchase", "payment"} and action == "create":
                p.add_argument("--amount", required=True, help="Exact decimal amount")
                p.add_argument(
                    "--currency",
                    choices=["IRR", "USDT", "LTC"] if resource == "purchase" else ["IRR"],
                    default="IRR",
                )
                p.add_argument("--unit", choices=["currency", "toman"], default="currency")
            if resource == "purchase" and action == "create":
                p.add_argument("--description", required=True)
                p.add_argument("--quota-bytes", type=int)
                p.add_argument("--duration-days", type=int)
                p.add_argument("--purchased-at", help="ISO timestamp with timezone")
            if resource == "payment" and action == "create":
                p.add_argument("--receiving-account", required=True, help="Nonsecret account alias")
                p.add_argument("--reference")
                p.add_argument("--notes", default="")
                p.add_argument("--received-at", help="ISO timestamp with timezone")
            if resource == "payment" and action in {"refund", "allocate"}:
                p.add_argument("--amount", required=True)
            if resource == "payment" and action == "allocate":
                p.add_argument("--purchase-id", required=True)
            if resource == "referral" and action == "create":
                p.add_argument("--referrer", required=True, help="Existing recommender selector")
                p.add_argument("--introduced-at", help="ISO timestamp with timezone")
            if resource == "referral" and action == "list":
                p.add_argument("--state", choices=["all", "eligible", "considered"], default="all")
                p.add_argument("--since", help="Inclusive introduction timestamp with timezone")
                p.add_argument("--until", help="Exclusive introduction timestamp with timezone")
            if resource == "gift" and action == "create":
                p.add_argument("--referrer", required=True)
                p.add_argument("--description", required=True)
                p.add_argument("--referral-ids", nargs="+", required=True)
                p.add_argument("--delivered-at", help="ISO timestamp with timezone")
            if action in {
                "cancel",
                "confirm",
                "void",
                "refund",
                "unallocate",
                "reverse",
                "keep",
                "release",
                "release-reservation",
            }:
                p.add_argument("--reason", required=True)
            if action in {
                "cancel",
                "confirm",
                "void",
                "refund",
                "allocate",
                "unallocate",
                "reverse",
                "keep",
                "release",
                "release-reservation",
            } or (resource == "gift" and action == "create"):
                p.add_argument(
                    "--confirm",
                    action="store_true",
                    dest="confirmed",
                    help="Apply the displayed explicit action",
                )
            if resource == "receipt" and action == "upload":
                p.add_argument("file", type=Path)
            if resource == "receipt" and action == "download":
                p.add_argument("--output", type=Path, required=True, help="New private image file")
            if resource == "storage" and action == "cleanup":
                p.add_argument(
                    "--execute",
                    action="store_true",
                    help="Delete eligible images; otherwise preview",
                )
                p.add_argument(
                    "--pressure",
                    action="store_true",
                    help="Include oldest eligible images to reach 80 percent usage",
                )
                p.add_argument("--confirm", action="store_true", dest="confirmed")
            if action in {"list", "actions", "reservations", "allocations", "refunds"}:
                p.add_argument("--limit", type=int, default=50)
                p.add_argument("--offset", type=int, default=0)


def payload(args: argparse.Namespace) -> dict[str, Any]:
    if args.operation in {"sale-new", "sale-record"}:
        missing = [name for name in SALE_FIELDS if not getattr(args, name)]
        if missing:
            raise ValueError("Missing sale fields: " + ", ".join(missing))
    values = {
        k: v
        for k, v in vars(args).items()
        if k
        not in {
            "operation",
            "resource",
            "action",
            "host",
            "json",
            "local",
            "file",
            "output",
            "save_link",
        }
        and v is not None
    }
    if (
        hasattr(args, "confirmed")
        and not args.confirmed
        and (args.action != "cleanup" or args.execute)
    ):
        raise ValueError("Review the record and supply --confirm to apply this action")
    if args.operation not in {"sale-show", "sale-resume", "sale-list"}:
        values["key"] = values.get("key") or str(uuid4())
    if args.resource == "receipt" and args.action == "upload":
        with args.file.open("rb") as stream:
            raw = stream.read(5 * 1024 * 1024 + 1)
        if len(raw) > 5 * 1024 * 1024:
            raise ValueError("Receipt exceeds 5 MiB")
        values["content"] = base64.b64encode(raw).decode()
        values["media_type"] = "image/png" if raw.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
    return {"operation": args.operation, "args": values}


def sale_summary(values: dict[str, Any], *, activates: bool) -> str:
    unit = "toman" if values.get("unit") == "toman" else "rial"
    lines = [
        f"Customer {values['customer']}",
        f"{values['quota']} GB for {values['days']} days",
        f"Price {values['amount']} {unit}",
        f"Verified payment {values.get('received') or values['amount']} {unit} to "
        f"{values['receiving_account']}",
    ]
    for field, label in (
        ("name", "Name"),
        ("reference", "Bank reference"),
        ("referrer", "Referred by"),
        ("inbounds", "Inbounds"),
    ):
        if values.get(field):
            lines.append(f"{label} {values[field]}")
    lines.append("Activate the new subscription" if activates else "Record and allocate payment")
    return "\n".join(lines)


def run(args: argparse.Namespace, request: Any) -> int:
    try:
        if (
            args.operation in {"sale-new", "sale-record"}
            and not args.confirmed
            and sys.stdin.isatty()
        ):
            for field, label in SALE_FIELDS.items():
                if not getattr(args, field):
                    if field == "amount":
                        label += " (toman)" if args.unit == "toman" else " (rial)"
                    value = input(label + ": ").strip()
                    setattr(args, field, int(value) if field == "days" else value)
            if not args.reference:
                args.reference = input("Bank reference (optional): ").strip() or None
            print(sale_summary(vars(args), activates=args.action == "new"))
            if input("Funds verified in bank history. Record this sale? [y/N] ").lower() != "y":
                return 1
            args.confirmed = True
        if args.operation == "sale-receipt":
            lookup = {"operation": "sale-show", "args": {"id": args.id}}
            sale = (
                request(args.host, lookup, local=True) if args.local else request(args.host, lookup)
            )
            args.id = sale["result"]["payment_id"]
            args.resource, args.action, args.operation = (
                "receipt",
                "upload",
                "billing-receipt-upload",
            )
        envelope = payload(args)
        if "key" in envelope["args"]:
            label = "Sale ID: " if args.resource == "sale" else "Request key: "
            print(label + envelope["args"]["key"], file=sys.stderr)
        link_file = getattr(args, "save_link", None)
        if link_file and (link_file.exists() or link_file.is_symlink()):
            raise ValueError("Subscription output already exists")
        if args.resource == "receipt" and args.action == "download" and args.output.exists():
            raise ValueError("Output already exists")
        result = (
            request(args.host, envelope, local=True)["result"]
            if args.local
            else request(args.host, envelope)["result"]
        )
        if args.resource == "sale" and isinstance(result, dict):
            link = result.pop("subscription_url", None)
            if link and link_file:
                fd = os.open(link_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w") as stream:
                    json.dump({"subscription_url": link}, stream)
            elif link and sys.stdout.isatty() and not args.json:
                print("Subscription: " + link)
            elif link:
                print(
                    "Use sale resume with --save-link to retrieve the subscription privately.",
                    file=sys.stderr,
                )
        if args.resource == "receipt" and args.action == "download":
            raw = base64.b64decode(result["content"], validate=True)
            fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
            print("Receipt saved privately.")
        else:
            from keyholder_admin.operator_output import render

            print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else render(result))
        return 0
    except (EOFError, OSError, ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        return 1
