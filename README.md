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

The `keyholder-customer-bot` entry point is a separate private-chat Telegram
client for a checkout-enabled Core. Owners can issue account-link invites and
review transfers from `keyholder checkout` or `/checkout` in the management bot.
The customer process uses a dedicated checkout credential and a separate bot
token. Its API connection is loopback.

## Development and license

See [development and updates](docs/development.md), [contributing](CONTRIBUTING.md),
and [security reporting](SECURITY.md). Licensed under [MIT](LICENSE).

Developed with substantial direct assistance from OpenAI Codex. Human maintainers
review changes and remain responsible for releases.

To use self-service checkout, configure the fixed plan catalog in Core and
set `KEYHOLDER_CUSTOMER_SHOP_CHANNEL` and `KEYHOLDER_CUSTOMER_SHOP_SUPPORT`
on the customer bot. Both are Telegram usernames, including the leading `@`.
Give the customer bot administrator access to the configured channel so it can
verify membership. Photo review also needs `KEYHOLDER_CUSTOMER_BOT_TOKEN` in
the protected management bot environment. The existing management bot receives
the receipt and the approval button.
