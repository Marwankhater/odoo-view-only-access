# View Only Access for Odoo

One role that opens every app and reads every record, and cannot create, change, delete or export anything. Made for auditors, owners and reviewers.

## Why it is not just access rights

Granting read rights group by group breaks each time an app is installed. This module lends a view-only user every group at check time, then closes writing in one place:

| Layer | What it does |
|-------|--------------|
| Model | `create`, `write`, `unlink` and `check_access` refuse on every model, also under `sudo()` |
| Controller | only methods that read can be called, so a button cannot send or sync first |
| Views and menus | New, Edit, Delete, change buttons and change wizards are not shown |
| Sign in | browser only; XML-RPC and JSON-RPC are refused |

Stored groups are not touched: removing the role leaves the user as before. Administration, debug mode and export are never lent.

Built and tested for Odoo 19.

## Install

Copy `view_only_access` into your addons path, install it, then give a user the group **View Only (every app)**. Demo data adds an invented user and two partners.

## Tests

```bash
odoo -d test -i view_only_access --with-demo --test-enable --test-tags /view_only_access --stop-after-init
```

CI runs them on the official Odoo image on every push.

## License

LGPL-3.0
