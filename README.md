# Keyholder Admin

A CLI and administrator-only Telegram client for [Keyholder](https://github.com/Ar-Atharifard/Marzban-Keyholder).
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

## Development and license

See [development and updates](docs/development.md), [contributing](CONTRIBUTING.md),
and [security reporting](SECURITY.md). Licensed under [MIT](LICENSE).

Developed with substantial direct assistance from OpenAI Codex. Human maintainers
review changes and remain responsible for releases.
