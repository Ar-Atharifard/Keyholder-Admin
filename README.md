# Keyholder Admin

A CLI and administrator-only Telegram client for [Keyholder](https://github.com/Ar-Atharifard/Keyholder).
Use it to manage accounts, subscriptions, inbound selections, and billing records.

## How it works

The CLI sends a JSON operation request over SSH to an authorized server dispatcher.
The dispatcher connects account operations to Keyholder's authenticated admin API.
The Telegram client calls an authorized local dispatcher. Both use the same
[protocol-v1 operation contract](docs/development.md#dispatcher-protocol).

## Install

Use Python 3.10+ and an existing SSH setup. Download a wheel from
[Releases](https://github.com/Ar-Atharifard/Keyholder-Admin/releases) when available
and verify it against the release's `SHA256SUMS`. You can also build a wheel from
source with `uv build`.

```sh
uv tool install ./keyholder_admin-0.2.0-py3-none-any.whl
```

Use the filename of the wheel you downloaded or built. The server must already
have a compatible dispatcher and grant your SSH account access to it. Save a
private `admin.json` with your SSH alias and dispatcher path:

```json
{"host":"host-a","remote_path":"/usr/local/lib/keyholder-admin/host.py"}
```

```sh
export KEYHOLDER_ADMIN_CONFIG="$PWD/admin.json"
keyholder help
keyholder customer list
keyholder customer link customer_001 --save-link ./subscription.json
```

The link command writes a new private file. Keep it protected like a password.
An optional `ssh_config` field selects an absolute path to an SSH configuration file.

## Telegram

Run `keyholder-management-bot` with a protected service environment:

| Variable | Purpose |
| --- | --- |
| `KEYHOLDER_MANAGEMENT_BOT_TOKEN` | Telegram bot token |
| `KEYHOLDER_MANAGEMENT_ADMIN_ID` | Allowed administrator ID |
| `KEYHOLDER_MANAGEMENT_DISPATCHER` | Path to the local dispatcher |
| `KEYHOLDER_MANAGEMENT_STATE` | Path to the private bot state file |

Use `/help` in the bot. Link commands return subscription credentials in the
admin chat. Inspect account state before retrying an operation with an uncertain result.

## Sales

Run `keyholder sale new` or send `/sale new` in the administrator bot for a guided
sale. Verify the transfer in your bank history, then confirm the summary. Use
`sale list` to find a sale and `sale resume SALE_ID` to retry pending delivery.
`sale record` records a verified sale for an existing customer. Run
`keyholder sale --help` or `/billinghelp` for the available commands.

## Telegram customer checkout

The customer bot handles orders. The existing management bot receives
receipts and review buttons. Check each transfer in your bank history before
tapping **Approve payment**. Use **Reject** to close an invalid receipt.

| Task | Management bot | CLI |
| --- | --- | --- |
| List orders | `/checkout` | `keyholder checkout list` |
| Reopen an order | `/checkout show ORDER` | `keyholder checkout show ORDER` |
| Link an existing account | `/checkout invite CUSTOMER` | `keyholder checkout invite CUSTOMER` |
| List discount codes | `/checkout promos` | `keyholder checkout promos` |
| Create or edit a percentage code | `/checkout promo SAVE10 10` | `keyholder checkout promo SAVE10 10` |
| Disable a code | `/checkout promo-disable SAVE10` | `keyholder checkout promo-disable SAVE10` |

Send an account invite privately. It is single-use and expires after 30 minutes.
If approval is already recorded, a delivery retry uses the same order and payment.

[Rollout and configuration](https://github.com/Ar-Atharifard/Keyholder-Infra/blob/master/docs/billing.md#customer-telegram-service)

## Development and license

See [development and updates](docs/development.md), [contributing](CONTRIBUTING.md),
and [security reporting](SECURITY.md). Licensed under [MIT](LICENSE).

Developed with substantial direct assistance from OpenAI Codex. Human maintainers
review changes and remain responsible for releases.
