# View Only Access for Odoo

One role that opens every app and reads every record, and is refused when it tries to create, change, delete or export. Made for auditors, owners and reviewers.

## Why it is not just access rights

Granting read rights group by group breaks each time an app is installed. This module lends a view-only user every group at check time, then closes writing in one place:

| Layer | What it does |
|-------|--------------|
| Model | `create`, `write`, `unlink` and `check_access` refuse on every model, also under `sudo()` outside a page load |
| Controller | only methods that read can be called, so a button cannot send or sync first; a wizard can be filled in, not run |
| Views and menus | New, Edit, Delete, change buttons and change wizards are not shown |
| Sign in | web sign-in only; XML-RPC, JSON-RPC and `/json/2` (API keys included) are refused |

Stored groups are not touched: removing the role leaves the user as before. Administration, debug mode and export are never lent.

Built and tested for Odoo 19.

## Limits

- Another module's controller that changes data with `sudo()` while serving a GET is not stopped, and neither is raw SQL.
- A script can still sign in through `/web/session/authenticate` and read what the browser can read.
- Wizards, the user's own settings and Odoo's visit bookkeeping stay writable, so that the screens work.

## Install

Copy `view_only_access` into your addons path, install it, then give a user the group **View Only (every app)**. Demo data adds an invented user and two partners.

## Tests

```bash
odoo -d test -i view_only_access --with-demo --test-enable --test-tags /view_only_access --stop-after-init
```

CI runs them on the official Odoo image on every push.

## License

LGPL-3.0
