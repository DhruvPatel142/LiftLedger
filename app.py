"""LiftLedger interactive terminal."""
import argparse
import csv
import getpass
import os
import sys
from datetime import date, datetime
from pathlib import Path

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

import reports as r
from demo import populate
from gym import Gym, PAYMENTS, REFUNDS, money, require
from storage import Store

ui = Console(highlight=False)
MINT = "#50e3bb"
BLUE = "#82afff"


class Back(Exception):
    pass


def ask(label, default=None):
    suffix = f" ({default})" if default is not None else ""
    value = ui.input(f"[{MINT}] ›[/] {label}[dim]{suffix}[/]  ").strip()
    if value == "/":
        raise Back
    if not value and default is None:
        raise ValueError("Required field. Use / to go back.")
    return value or default


def number(label):
    return int(ask(label))


def optional(label):
    return int(ask(label+" • optional", "0")) or None


def secret():
    value = getpass.getpass(" New password (10+ characters)  ")
    require(value == getpass.getpass(" Confirm password  "), "Passwords differ.")
    return value


def choose(title, choices):
    ui.print(f"\n[bold {BLUE}] {title}[/]")
    for i, value in enumerate(choices, 1):
        ui.print(f" [{MINT}]{i:>2}[/]  {value}")
    index = number("Select")
    require(1 <= index <= len(choices), "Choose a listed option.")
    return list(choices)[index-1]


def confirm(label):
    if ask(label+" • y/N", "n").lower() != "y":
        raise Back


def table(headers, rows, title=None):
    grid = Table(title=title, title_justify="left", box=box.SIMPLE, header_style=f"bold {MINT}",
                 row_styles=["", "on #182437"], expand=True)
    for header in headers:
        grid.add_column(header.replace("_", " ").title())
    for row in rows:
        grid.add_row(*(Text(str(x) if x is not None else "—") for x in row))
    ui.print(grid)
    if not rows:
        ui.print("[dim] No records yet.[/]")


def export(headers, rows):
    path = Path(f"liftledger-{datetime.now():%Y%m%d-%H%M%S-%f}.csv")
    with path.open("x", newline="", encoding="utf8") as out:
        writer = csv.writer(out)
        writer.writerow(headers)
        for row in rows:
            writer.writerow(["'"+x if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@"))
                             else x for x in row])
    ui.print(f"Saved {path}")


class Desk:
    def __init__(self, store, name, role, mode):
        self.s, self.g = store, Gym(store, name)
        self.admin, self.mode = role == "admin", mode
        self.actions = {
            "Members": self.members, "Memberships": self.terms, "Check-in": self.visit,
            "Trainers": self.trainers, "Equipment": self.gear, "Inventory": self.stock,
            "Checkout": self.sale, "Receipts": self.bills, "Walk-ins": self.guests,
            "Password": self.password,
        }
        if self.admin:
            self.actions.update({"Reports": self.reports, "Staff": self.staff})

    def show(self, sql, *args, title=None):
        cursor = self.s.run(sql, *args)
        headers = [x[0] for x in cursor.description]
        rows = cursor.fetchall()
        for offset in range(0, max(len(rows), 1), 15):
            table(headers, rows[offset:offset+15], title)
            if offset+15 < len(rows) and ask("More? y/N", "n") != "y":
                break
        return headers, rows

    def home(self):
        if ui.is_terminal:
            ui.clear()
        now = str(datetime.now())
        counts = self.s.one(f"""SELECT (SELECT COUNT(DISTINCT memberid) FROM subscription WHERE {r.LIVE}),
            (SELECT COUNT(*) FROM attendance WHERE checkintimestamp>=?),
            (SELECT COUNT(*) FROM items WHERE stockquantity<=5),
            (SELECT COUNT(*) FROM cancellation WHERE refundstatus='P')""", now, now, str(date.today()))
        ui.print(Panel(f"[bold {MINT}]  ◢  LIFTLEDGER[/]    [dim]GYM OPERATIONS[/]     "
                       f"[bold]{self.g.actor}[/] · {'Admin' if self.admin else 'Desk'}",
                       subtitle=f"{self.mode}  /  {date.today():%d %b %Y}", border_style=MINT))
        metrics = Table.grid(expand=True, padding=(0,1))
        for _ in counts:
            metrics.add_column(justify="center")
        metrics.add_row(*(f"[bold {color}]{value:02}[/]" for value,color in zip(counts,[MINT,BLUE,"#ffbe68","#ed99bd"])))
        metrics.add_row("Active", "Visits today", "Low stock", "Refund queue")
        ui.print(metrics)
        ui.print()
        grid = Table.grid(expand=True, padding=(0,1))
        size = 3 if ui.width >= 62 else 2
        for _ in range(size):
            grid.add_column()
        labels = [f"[{BLUE}]{i:02}[/]  [bold]{name}[/]" for i,name in enumerate(self.actions,1)]
        for i in range(0,len(labels),size):
            grid.add_row(*labels[i:i+size])
        ui.print(Panel(grid, title=" Workbench ", title_align="left", border_style="#415572"))
        ui.print("[dim]  / Back     L Sign out     Q Quit[/]")

    def loop(self):
        while True:
            try:
                if not self.s.rows("SELECT 1 FROM ledger_users WHERE username=? AND enabled=1",self.g.actor):
                    return "l"
                self.home()
                key = ask("Open").lower()
                if key in ("q","l"):
                    return key
                require(key.isdigit() and 1 <= int(key) <= len(self.actions), "Choose a menu number.")
                name = list(self.actions)[int(key)-1]
                ui.rule(name, style=BLUE)
                result = self.actions[name]()
                if result is not None:
                    ui.print(Text(f" ✓ Saved · {result}", style=MINT))
            except (Back, KeyboardInterrupt):
                continue
            except self.s.errors as error:
                ui.print(Text("Database rejected the operation. "+str(error).splitlines()[0], style="red"))
            except (ValueError, OverflowError, OSError) as error:
                ui.print(Text(str(error), style="yellow"))
            ui.input("[dim] Enter to continue[/] ")

    def register(self, coach=False):
        data = [ask(x) for x in ("First name","Last name","Phone","Email","Street","PIN","District","State")]
        if coach:
            return self.g.person(*data, coach=(number("Years coaching"),ask("Commission %"),ask("Rating / 5")))
        return self.g.person(*data, dob=ask("Birth date YYYY-MM-DD • optional",""))

    def members(self):
        action = choose("Directory", ["Find or list", "Register", "Update contact", "Member history"])
        if action == "Register":
            return self.register()
        term = ask("Name, phone or email • blank for all","").lower()
        self.show(r.MEMBERS+" WHERE lower(firstname||' '||lastname||' '||phonenumber||' '||email) LIKE ?",
                  "%"+term+"%")
        if action == "Update contact":
            return self.g.contact(number("Member ID"),ask("New phone"),ask("New email"))
        if action == "Member history":
            member = number("Member ID")
            self.show("""SELECT subscriptionid AS id,planid,trainerid,status,billingamount AS inr,startdate,enddate
                         FROM subscription WHERE memberid=? ORDER BY startdate DESC""", member)
            self.show("""SELECT checkintimestamp AS visit FROM attendance JOIN subscription USING(subscriptionid)
                         WHERE memberid=? ORDER BY 1 DESC""", member)

    def terms(self):
        options = ["Plans & access", "Enroll or renew", "Upgrade", "Cancel", "Refund queue"]
        action = choose("Memberships", options + (["Settle refund","Create plan","Edit pricing"] if self.admin else []))
        if action in ("Refund queue", "Settle refund"):
            self.show(r.CANCEL)
            if action == "Settle refund":
                ref = number("Cancellation ID")
                confirm("Confirm the refund has been paid externally")
                return self.g.settle(ref)
            return
        self.show(r.PLANS)
        if action == "Create plan":
            code, name, months = ask("Two-character code"), ask("Name"), number("Months")
            price, discount = ask("List price INR"), ask("Discount %","0")
            categories = [c for c, in self.s.rows("SELECT categoryname FROM category")
                          if ask(f"Include {c}? y/N","n").lower() == "y"]
            return self.g.plan(code,name,months,price,discount,categories)
        if action == "Edit pricing":
            return self.g.reprice(ask("Plan ID"),ask("New price INR"),ask("Discount %","0"))
        if action == options[0]:
            self.show("SELECT * FROM planequipmentaccess ORDER BY 1,2")
            return
        member = number("Member ID")
        if action == "Cancel":
            ui.print(f"Billed INR {self.g.current(member)[2]}")
            reason, penalty = ask("Reason"), ask("Penalty INR","0")
            confirm("End access now and queue the remaining balance for refund")
            return self.g.cancel(member, reason, penalty)
        plan = ask("Plan ID • include leading zero")
        self.show(r.TRAINERS)
        coach = optional("Trainer ID")
        method = choose("Payment received via", PAYMENTS)
        months, amount = self.g.price(plan)
        if action == "Upgrade":
            ui.print("[yellow]Existing term ends now. No unused-time credit.[/]")
        confirm(f"Confirm payment of INR {amount} for {months} month(s)")
        return self.g.subscribe(member, plan, coach, method, action=="Upgrade", amount)

    def visit(self):
        member = number("Member ID")
        table(["ID","Available equipment"],self.g.allowed(member))
        return self.g.check_in(member, optional("Equipment ID"))

    def trainers(self):
        self.show(r.TRAINERS)
        action = choose("Coaching", ["Roster","Assign or remove"]+(["Add trainer"] if self.admin else []))
        if action == "Add trainer":
            return self.register(True)
        if action == "Roster":
            now = str(datetime.now())
            self.show(f"""SELECT memberid,firstname,lastname,enddate FROM member JOIN subscription USING(memberid)
                          WHERE trainerid=? AND {r.LIVE}""", number("Trainer ID"),now,now)
        else:
            return self.g.assign(number("Member ID"),optional("Trainer ID • blank removes"))

    def gear(self):
        self.show(r.GEAR,title="A Active   M Maintenance   R Retired")
        if self.admin:
            action = choose("Equipment",["Add equipment","Change status"])
            if action == "Add equipment":
                cats = [x[0] for x in self.s.rows("SELECT categoryname FROM category")]
                return self.g.equipment(ask("Name"),choose("Category",cats),ask("Cost"),ask("Due YYYY-MM-DD"))
            key = number("Equipment ID")
            status = choose("Status",["Active after service","Maintenance","Retired"])[0]
            return self.g.service(key,status,ask("Next service YYYY-MM-DD") if status=="A" else None)

    def stock(self):
        self.show(r.STOCK)
        if self.admin:
            if choose("Stock",["Restock","Add product"]) == "Restock":
                return self.g.restock(number("Item ID"),number("Units received"))
            return self.g.item(ask("Product"),ask("Category"),ask("Unit cost"),ask("Sale price"),number("Stock"))

    def guests(self):
        self.show(r.WALKINS)
        if ask("Register new guest? y/N","n") == "y":
            return self.g.walk_in(ask("Name"),ask("Phone • optional",""))

    def sale(self):
        kind = choose("Buyer",["Member","Trainer","Customer (walk-in)"])[0]
        self.show({"M":r.MEMBERS,"T":r.TRAINERS,"C":r.WALKINS}[kind])
        who = number("Buyer’s directory ID")
        self.show(r.STOCK)
        cart = {}
        while True:
            key = number("Item ID")
            require(key not in cart, "Use one line per item.")
            cart[key] = (number("Units"),ask("Total line discount INR","0"))
            lines = self.g.quote(cart)
            table(["Item","Qty","Unit","Off","INR"],lines)
            if ask("Another item? y/N","n").lower() != "y":
                break
        method = choose("Payment",PAYMENTS)
        confirm(f"Record INR {sum(x[-1] for x in lines)} received")
        return f"Invoice #{self.g.checkout(kind,who,cart,method,lines)}"

    def bills(self):
        self.show(r.BILLS)
        bill = number("Invoice number")
        _, rows = self.show(r.RECEIPT,bill,title=f"Invoice #{bill}")
        require(rows,"No such invoice.")
        ui.print(f"Net INR {sum(money(x[-2])-money(x[-1]) for x in rows)}")
        if self.admin and ask("Return a full line? y/N","n") == "y":
            item = number("Item ID")
            method, reason = choose("Refund method",REFUNDS), ask("Reason")
            confirm("Confirm refund paid and all units returned")
            return self.g.refund(bill,item,method,reason)

    def reports(self):
        views = r.reports(self.s.pg)
        title = choose("Reports",views)
        headers, rows = self.show(*views[title], title=title)
        if ask("Save all rows to CSV? y/N","n").lower() == "y":
            export(headers,rows)

    def staff(self):
        self.show("SELECT username,role,enabled FROM ledger_users")
        action = choose("Accounts",["Create","Enable","Disable"])
        name = ask("Username")
        if action == "Create":
            return self.g.account(name,secret(),choose("Role",["desk","admin"]))
        return self.g.access(name,action=="Enable")

    def password(self):
        return self.g.password(getpass.getpass(" Current password  "),secret())


def main():
    parser = argparse.ArgumentParser(description="LiftLedger gym operations")
    parser.add_argument("--demo",action="store_true",help="Disposable sample gym")
    args = parser.parse_args()
    os.umask(0o077)
    dsn = os.getenv("LIFTLEDGER_DSN")
    s = Store() if args.demo else Store(Path.home()/".liftledger.db",dsn)
    try:
        s.setup()
        mode = "DEMO" if args.demo else ("PostgreSQL" if s.pg else "SQLite")
        if args.demo:
            populate(s)
        while True:
            if ui.is_terminal:
                ui.clear()
            ui.print(Panel(f"[bold {MINT}] ◢  LIFTLEDGER[/]   /   {mode}",border_style=MINT))
            try:
                if not s.rows("SELECT 1 FROM ledger_users"):
                    ui.print("Create the first administrator")
                    s.bootstrap(ask("Username"),secret())
                if args.demo:
                    ui.print(" Sample login   demo or desk   /   password liftledger")
                name = ask("Username • / quits")
                role = s.login(name,getpass.getpass(" Password  "))
                if Desk(s,name,role,mode).loop() == "q":
                    return
            except ValueError as error:
                ui.print(Text(str(error),style="yellow"))
                ui.input(" Enter to retry ")
    finally:
        s.db.close()


if __name__ == "__main__":
    try:
        main()
    except (EOFError,KeyboardInterrupt,Back):
        pass
    except (ImportError,OSError) as error:
        sys.exit(str(error))
