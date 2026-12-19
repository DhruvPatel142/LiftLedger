# LiftLedger

**A Python terminal app for running a gym front desk.** Register a member, check equipment access, sell products and track the money returned after cancellations and refunds.

[Quick start](#quick-start) · [Try a shift](#try-a-shift) · [PostgreSQL](#postgresql) · [Tests](#tests) · [Credits](#credits)

![LiftLedger showing gym activity, staff shortcuts and retail inventory](preview.svg)

## Quick start

Use Python 3.11+ in a terminal. The demo runs in memory, even if a PostgreSQL connection is configured.

```bash
git clone https://github.com/DhruvPatel142/LiftLedger.git
cd LiftLedger
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py --demo
```

On Windows PowerShell, create the environment with `py -m venv .venv` and activate it with `.\.venv\Scripts\Activate.ps1`.

Sign in as **demo** (administrator) or **desk** (front desk). The demo password for both is **liftledger**. Changes disappear when you quit. Use a menu number to open a workspace, `/` to go back from a normal prompt, `L` to sign out or `Q` to quit from home.

### Try a shift

1. Open **Check-in** and enter member **3**. Try equipment **4**. The plan excludes Premium Recovery. Try **3** instead to record a visit.
2. Open **Memberships → Upgrade** for member **3**. Select plan **23** and confirm the sample payment. Check the member's history to see both terms.
3. Open **Checkout → Trainer**, choose trainer **1**, and sell two units of item **3** with a ₹50 line discount. The invoice should total **₹548**.
4. Open **Receipts**, enter the new invoice number, and return the line. Check inventory and the **Retail sales by product** report to verify the reversal.

## Persistent use

Run `python app.py` without the demo flag. The first user creates an administrator account. SQLite saves data in `~/.liftledger.db`. New databases include 12 plans and four equipment categories. Register your own staff, members and products. Demo credentials are never added to persistent databases.

| Workspace | Front desk | Administrator additions |
| --- | --- | --- |
| Members | Search, register, edit contacts, review history | Manage plan pricing and access for new plans |
| Memberships | Enroll, renew, upgrade, cancel, view refunds | Mark cancellation refunds paid |
| Gym floor | Check in, verify eligible equipment, assign trainers, view rosters | Add trainers, register equipment, manage servicing and retirement |
| Shop | Create walk-ins, view inventory, sell to three buyer types, retrieve receipts | Receive stock, add products, refund full lines |
| Operations | Change own password | Create and disable logins, export reports, review audit records |

### PostgreSQL

Install the PostgreSQL adapter and select a database using a libpq connection string. For a local installation with an existing PostgreSQL role that can create databases:

```bash
python -m pip install -r requirements-postgres.txt
createdb liftledger
export LIFTLEDGER_DSN='dbname=liftledger'
python app.py
```

Use a PostgreSQL service definition or a protected password file for credentials. To switch back to SQLite, run `unset LIFTLEDGER_DSN`.

**Existing FitZone database** — back it up and test on a copy first. Point the connection at a database containing the original 16 tables under `gym`. The app checks for `gym.member` before loading the schema and catalog. It adds two application tables (`ledger_users`, `ledger_events`) and two indexes. It never drops the schema or loads sample people. An incomplete schema needs repair before use. The database role needs permission to create these objects and read and write the business tables.

Both engines offer eight operational reports covering expirations, commissions, attendance, product sales, membership billing, maintenance, stock and audit history. PostgreSQL adds the [25 FitZone analytical queries](analytics.sql). These retain the original definitions, including status-based counts. The live dashboard also checks term dates. CSV exports go to the current directory and can contain personal data.

## Design and business rules

| Layer | Responsibility |
| --- | --- |
| [app.py](app.py) | Rich dashboard, menus, forms, receipts and CSV export |
| [gym.py](gym.py) | Role checks, membership rules, money calculations and transactional operations |
| [storage.py](storage.py) | Database setup, parameterized SQL, password hashing and transaction handling |
| [schema.sql](schema.sql) · [catalog.sql](catalog.sql) | Business tables, plan prices and category permissions |
| [reports.py](reports.py) · [demo.py](demo.py) | Operational queries and a disposable sample gym |

- **Memberships** use calendar months, including month-end adjustment. One current term per member. Renew after expiry. Upgrades preserve or expand both duration and access, improve at least one, and start a full-price discounted term immediately without proration. Status codes are A active, F finished, U upgraded and C cancelled.
- **Attendance** requires a current term. Equipment checks also require an active machine and a permitted category. A five-minute window prevents duplicate check-ins on the same term.
- **Billing** snapshots discounted plan prices and invoice unit prices. Cancellation queues the billed amount less a penalty. Retail returns restore the entire line quantity and refund its discounted value once. The app records payments handled outside the terminal. It does not process money.
- **Consistency** uses a single transaction for a sale, buyer, invoice lines, stock changes and audit entry. SQLite reserves the write lock up front. PostgreSQL uses a transaction-scoped advisory lock because the source schema uses manually allocated integer IDs. All writers must follow the same lock protocol. This design suits a small shared front desk.
- **Access** uses salted scrypt password hashes. Application roles assume trusted operators and a protected host. Anyone with direct database or code access can bypass the UI. Protect backups and exports, and use PostgreSQL for exact decimal storage. SQLite uses numeric affinity for its demo and local tables.

## Tests

```bash
python -m unittest -v
```

The SQLite suite covers permissions, account changes, persistence, eligibility, pricing, duplicate returns and rollback after an injected failure on the second invoice line. A separate integration test runs only when `LIFTLEDGER_TEST_DSN` points to an empty disposable PostgreSQL database named `liftledger_test`. It leaves the sample data in place. Use a fresh test database for each run.

## Credits

LiftLedger is an independent Python application built on the [FitZone Gym Management System](https://github.com/DhruvPatel142/FitZone-Gym-Mangement-System) database project. The business schema, plan and category catalog and 25 analytical queries are adapted from FitZone under the [MIT license](LICENSE), copyright 2026 RKW605. The terminal interface, workflows, user accounts, audit trail, SQLite support, demo fixtures and tests were developed for LiftLedger.
