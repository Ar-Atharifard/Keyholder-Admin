# keyholder-admin

CLI and administrator-only Telegram client for
[Keyholder](https://github.com/Ar-Atharifard/keyholder). Manage accounts,
subscriptions, inbounds and billing through private access to the backend.

## Install and configure

Requires Python 3.10+ and SSH. Install a reviewed wheel in an isolated environment:

```sh
uv tool install ./keyholder_admin-0.2.0-py3-none-any.whl
```

Use the version you downloaded and verify its checksum first.

Create a private JSON file and select it explicitly:

```json
{"host":"vpn-admin","remote_path":"/usr/local/lib/keyholder-admin/host.py"}
```

```sh
chmod 600 /absolute/path/admin.json
export KEYHOLDER_ADMIN_CONFIG=/absolute/path/admin.json
keyholder help
keyholder user create --help
keyholder customer list
```

`host` is an existing SSH alias; optional `ssh_config` selects an absolute SSH
configuration file. Verify the server's host key. The server must already have a
compatible, authorized dispatcher at `remote_path`: this client does not install
one or grant privileges. No panel credentials belong in client configuration.

## Telegram

`keyholder-management-bot` uses an authorized **local** dispatcher. Supply these
through a protected service environment, not public configuration or shell history:

| Variable | Purpose |
| --- | --- |
| `KEYHOLDER_MANAGEMENT_BOT_TOKEN` | Bot token |
| `KEYHOLDER_MANAGEMENT_ADMIN_ID` | Allowed private administrator ID |
| `KEYHOLDER_MANAGEMENT_DISPATCHER` | Local dispatcher; defaults to `/usr/local/lib/keyholder-admin/host.py` |
| `KEYHOLDER_MANAGEMENT_STATE` | Private state file; defaults to `/var/lib/keyholder-management-bot/state.json` |

Use `/help` in the bot. Explicit link commands expose bearer credentials to that
administrator chat. Protect the Telegram account, token and state directory.

## Sales

Run `keyholder sale new` or send `/sale new` in the administrator bot for a guided
sale. Verify the transfer in your bank history, then confirm the summary. Use
`sale list` to find a sale and `sale resume SALE_ID` to retry pending delivery.
`sale record` records a verified sale for an existing customer. Run
`keyholder sale --help` or `/billinghelp` for the available commands.

## Compatibility

Keyholder owns account and billing rules; this package provides the client.
Core 0.3.0 supplies the protocol-v1 `/admin/operations` endpoint. Configure a
compatible server dispatcher; deployment is managed separately by operators.
Inspect current state before retrying an uncertain mutation.

See [development, updates and protocol](docs/development.md), [Contributing](CONTRIBUTING.md)
and [Security](SECURITY.md). Licensed under [MIT](LICENSE).
Developed with direct assistance from OpenAI Codex; maintainers review the result.

## Telegram customer checkout

The `keyholder-customer-bot` entry point is a separate private-chat Telegram
client for a checkout-enabled Core. Owners can issue account-link invites and
review transfers from `keyholder checkout` or `/checkout` in the management bot.
The customer process uses a dedicated checkout credential and a separate bot
token. Its API connection is loopback.
