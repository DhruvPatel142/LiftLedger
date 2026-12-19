"""Business operations. Every public mutation commits together with its audit entry."""
import calendar
import os
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from functools import wraps

from storage import digest

PAYMENTS = ("Cash", "UPI", "Credit Card", "Debit Card", "Net Banking", "Cheque")
REFUNDS = ("Cash", "Net Banking", "Cheque")
ACTIVE = "status='A' AND startdate<=? AND enddate>?"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def money(value):
    try:
        amount = Decimal(str(value))
        require(amount.is_finite() and 0 <= amount < 100000000, "Amount out of range.")
        return amount.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        raise ValueError("Enter a valid rupee amount.") from None


def months_after(now, count):
    year, month = divmod(now.month - 1 + count, 12)
    year += now.year
    return now.replace(year=year, month=month+1, day=min(now.day, calendar.monthrange(year, month+1)[1]))


def operation(fn=None, *, admin=False):
    def decorate(method):
        @wraps(method)
        def wrapped(self, *args, **kwargs):
            with self.s.transaction():
                role = self.s.one("SELECT role FROM ledger_users WHERE username=? AND enabled=1",
                                  self.actor)[0]
                require(not admin or role == "admin", "Administrator access required.")
                result = method(self, *args, **kwargs)
                self.s.run("INSERT INTO ledger_events(actor,action,reference) VALUES (?,?,?)",
                           self.actor, method.__name__, str(result))
                return result
        return wrapped
    return decorate(fn) if fn else decorate


class Gym:
    def __init__(self, store, actor):
        self.s, self.actor = store, actor

    @operation(admin=True)
    def account(self, name, password, role):
        self.s.create_user(name, password, role)
        return name

    @operation(admin=True)
    def access(self, name, enabled):
        require(name != self.actor, "You cannot disable your own login.")
        self.s.one("UPDATE ledger_users SET enabled=? WHERE username=? RETURNING username",
                   int(enabled), name)
        return name

    @operation
    def password(self, old, new):
        self.s.login(self.actor, old)
        require(len(new) >= 10, "Use at least 10 characters.")
        salt = os.urandom(16).hex()
        self.s.run("UPDATE ledger_users SET salt=?,digest=? WHERE username=?",
                   salt, digest(new, salt), self.actor)
        return self.actor

    @operation
    def person(self, first, last, phone, email, address, pin, district, state, dob=None, coach=None):
        s = self.s
        require(first and last and address and district and state, "Complete the contact fields.")
        require(re.fullmatch(r"[0-9]{10}", phone) and re.fullmatch(r"[0-9]{6}", pin),
                "Enter a 10-digit phone and 6-digit PIN.")
        require(re.fullmatch(r"[^@\s]+@[^@\s]{2,}\.[^@\s]{2,}", email), "Invalid email.")
        s.run("INSERT INTO location VALUES (?,?,?) ON CONFLICT(pincode) DO NOTHING", pin, district, state)
        require(tuple(x.lower() for x in s.one("SELECT district,state FROM location WHERE pincode=?", pin))
                == (district.lower(), state.lower()), "PIN already registered to another location.")
        fields = "firstname,lastname,phonenumber,email,addressline_1,pincode"
        data = (first, last, phone, email.lower(), address, pin)
        if coach is not None:
            require(s.one("SELECT role FROM ledger_users WHERE username=?", self.actor)[0] == "admin",
                    "Administrator access required.")
            years, rate, rating = coach
            require(years >= 0 and money(rate) < 100 and money(rating) <= 5, "Invalid trainer data.")
            key = s.next_id("trainer", "trainerid")
            s.run(f"""INSERT INTO trainer(trainerid,{fields},experienceyears,commissionrate,trainerrating)
                      VALUES (?,?,?,?,?,?,?,?,?,?)""", key, *data, years, str(money(rate)), str(money(rating)))
        else:
            if dob:
                require(date.fromisoformat(dob) <= months_after(date.today(), -180), "Minimum age is 15.")
            key = s.next_id("member", "memberid")
            s.run(f"INSERT INTO member(memberid,{fields},dateofbirth) VALUES (?,?,?,?,?,?,?,?)",
                  key, *data, dob or None)
        return key

    @operation
    def contact(self, member, phone, email):
        require(re.fullmatch(r"[0-9]{10}", phone) and " " not in email, "Check contact details.")
        return self.s.one("UPDATE member SET phonenumber=?,email=? WHERE memberid=? RETURNING memberid",
                          phone, email.lower(), member)[0]

    @operation
    def walk_in(self, name, phone):
        key = self.s.next_id("walkincustomer", "customerid")
        self.s.run("INSERT INTO walkincustomer(customerid,customername,phonenumber) VALUES (?,?,?)",
                   key, name, phone or None)
        return key

    def active(self, member):
        now = str(datetime.now())
        rows = self.s.rows(f"""SELECT subscriptionid,planid,billingamount FROM subscription
                               WHERE memberid=? AND {ACTIVE}""", member, now, now)
        require(len(rows) <= 1, "Overlapping plans. Review subscription history first.")
        return rows[0] if rows else None

    def price(self, plan):
        length, price, discount = self.s.one(
            "SELECT durationmonths,planprice,plandiscountpercentage FROM plan WHERE planid=?", plan)
        require(length and 0 < length <= 120 and price is not None, "Incomplete or invalid plan.")
        amount = money(money(price) * (100 - money(discount or 0)) / 100)
        require(amount > 0, "Invalid plan price.")
        return length, amount

    @operation(admin=True)
    def plan(self, code, name, months, price, discount, categories):
        require(re.fullmatch(r"[A-Z0-9]{2}", code) and 1 <= months <= 120, "Check code and duration.")
        require(categories and money(discount) < 100 and money(price) > 0, "Check access and pricing.")
        self.s.run("INSERT INTO plan VALUES (?,?,?,?,?)", code, name, months, str(money(price)),
                   str(money(discount)))
        for category in categories:
            self.s.run("INSERT INTO planequipmentaccess VALUES (?,?)", code, category)
        self.price(code)
        return code

    @operation(admin=True)
    def reprice(self, code, price, discount):
        require(money(discount) < 100 and money(price) > 0, "Check price and discount.")
        self.s.run("UPDATE plan SET planprice=?,plandiscountpercentage=? WHERE planid=?",
                   str(money(price)), str(money(discount)), code)
        self.price(code)
        return code

    @operation
    def subscribe(self, member, plan, trainer, method, upgrade=False, quoted=None):
        s = self.s
        now = datetime.now()
        length, amount = self.price(plan)
        require(quoted is None or amount == quoted, "Price changed. Review again.")
        old = self.active(member)
        require(not s.rows("SELECT 1 FROM subscription WHERE memberid=? AND status='A' AND startdate>?",
                           member, str(now)), "A future subscription already exists.")
        s.run("UPDATE subscription SET status='F' WHERE memberid=? AND status='A' AND enddate<=?",
              member, str(now))
        if upgrade:
            require(old and old[1] != plan, "Select a different plan for an active member.")
            previous = {r[0] for r in s.rows("SELECT equipmentcategory FROM planequipmentaccess WHERE planid=?", old[1])}
            current = {r[0] for r in s.rows("SELECT equipmentcategory FROM planequipmentaccess WHERE planid=?", plan)}
            duration = self.price(old[1])[0]
            require(current >= previous and length >= duration and (current > previous or length > duration),
                    "Upgrade must extend the term or add equipment without reducing either.")
            s.run("UPDATE subscription SET status='U',enddate=? WHERE subscriptionid=?", str(now), old[0])
        else:
            require(not old, "Already active. Upgrade now or renew after expiry.")
        key = s.next_id("subscription", "subscriptionid")
        s.run("""INSERT INTO subscription(subscriptionid,planid,upgradefromplanid,memberid,trainerid,
                 status,billingamount,paymentmethod,startdate,enddate) VALUES (?,?,?,?,?,'A',?,?,?,?)""",
              key, plan, old[1] if old else None, member, trainer, str(amount), method,
              str(now), str(months_after(now, length)))
        return key

    def current(self, member):
        row = self.active(member)
        require(row, "No active membership.")
        return row

    @operation
    def assign(self, member, trainer):
        key = self.current(member)[0]
        self.s.run("UPDATE subscription SET trainerid=? WHERE subscriptionid=?", trainer, key)
        return key

    @operation
    def cancel(self, member, reason, penalty):
        key, _, bill = self.current(member)
        require(money(penalty) <= money(bill), "Penalty exceeds billed amount.")
        ref = self.s.next_id("cancellation", "cancellationid")
        now = str(datetime.now())
        self.s.run("UPDATE subscription SET status='C',enddate=? WHERE subscriptionid=?", now, key)
        self.s.run("INSERT INTO cancellation VALUES (?,?,?,?,?,'P')", ref, key, now, reason, str(money(penalty)))
        return ref

    @operation(admin=True)
    def settle(self, ref):
        return self.s.one("""UPDATE cancellation SET refundstatus='D' WHERE cancellationid=?
                             AND refundstatus='P' RETURNING cancellationid""", ref)[0]

    def allowed(self, member):
        plan = self.current(member)[1]
        return self.s.rows("""SELECT equipmentid,equipmentname FROM equipment JOIN planequipmentaccess
                              USING(equipmentcategory) WHERE planid=? AND equipmentstatus='A' ORDER BY 1""", plan)

    @operation
    def check_in(self, member, equipment=None):
        key = self.current(member)[0]
        if equipment is not None:
            require(equipment in dict(self.allowed(member)), "Unavailable or outside this plan.")
        now = datetime.now()
        require(not self.s.rows("SELECT 1 FROM attendance WHERE subscriptionid=? AND checkintimestamp>?",
                                key, str(now - timedelta(minutes=5))), "Already checked in within 5 minutes.")
        self.s.run("INSERT INTO attendance VALUES (?,?)", key, str(now))
        return key

    @operation(admin=True)
    def equipment(self, name, category, cost, due):
        key = self.s.next_id("equipment", "equipmentid")
        self.s.run("""INSERT INTO equipment(equipmentid,equipmentname,equipmentcategory,purchasecost,
                      nextservicedate,equipmentstatus) VALUES (?,?,?,?,?,'A')""",
                   key, name, category, str(money(cost)), date.fromisoformat(due).isoformat())
        return key

    @operation(admin=True)
    def service(self, key, status, due=None):
        if status == "A":
            self.s.run("UPDATE equipment SET lastservicedate=CURRENT_DATE,nextservicedate=? WHERE equipmentid=?",
                       date.fromisoformat(due).isoformat(), key)
        return self.s.one("UPDATE equipment SET equipmentstatus=? WHERE equipmentid=? RETURNING equipmentid",
                          status, key)[0]

    @operation(admin=True)
    def item(self, name, category, buy, sell, stock):
        require(stock >= 0 and money(sell) > 0, "Check stock and price.")
        key = self.s.next_id("items", "itemid")
        self.s.run("INSERT INTO items VALUES (?,?,?,?,?,?)",
                   key, name, category, str(money(sell)), str(money(buy)), stock)
        return key

    @operation(admin=True)
    def restock(self, key, count):
        require(count > 0, "Enter a positive quantity.")
        return self.s.one("UPDATE items SET stockquantity=stockquantity+? WHERE itemid=? RETURNING stockquantity",
                          count, key)[0]

    def quote(self, cart):
        require(cart, "Empty cart.")
        lines = []
        for item, (qty, discount) in cart.items():
            price, available = self.s.one("SELECT sellingprice,stockquantity FROM items WHERE itemid=?", item)
            require(1 <= qty <= min(100, available), f"Check quantity for item {item}. Available {available}.")
            unit, off = money(price), money(discount)
            require(off < unit * qty, "Discount must be below line total.")
            lines.append((item, qty, unit, off, unit * qty - off))
        return lines

    @operation
    def checkout(self, kind, who, cart, method, quoted=None):
        s = self.s
        column = {"M":"memberid", "C":"customerid", "T":"trainerid"}[kind]
        lines = self.quote(cart)
        require(quoted is None or quoted == lines, "Prices changed. Review cart again.")
        buyer = s.rows(f"SELECT buyerid FROM buyer WHERE {column}=?", who)
        if buyer:
            buyer_id = buyer[0][0]
        else:
            buyer_id = s.next_id("buyer", "buyerid")
            s.run(f"INSERT INTO buyer(buyerid,{column},type) VALUES (?,?,?)", buyer_id, who, kind)
        number = s.next_id("invoice", "invoiceno")
        s.run("INSERT INTO invoice VALUES (?,?,?,?)", number, str(datetime.now()), method, buyer_id)
        for item, qty, unit, off, _ in lines:
            s.one("""UPDATE items SET stockquantity=stockquantity-? WHERE itemid=? AND stockquantity>=?
                     RETURNING itemid""", qty, item, qty)
            s.run("INSERT INTO invoicedetails VALUES (?,?,?,?,?)", number, item, qty, str(unit), str(off))
        return number

    @operation(admin=True)
    def refund(self, invoice, item, method, reason):
        s = self.s
        qty, unit, off = s.one("""SELECT quantity,unitprice,discountapplied FROM invoicedetails
                                  WHERE invoiceno=? AND itemid=?""", invoice, item)
        require(not s.rows("SELECT 1 FROM refund WHERE invoiceno=? AND itemid=?", invoice, item),
                "This line was already returned.")
        amount = money(unit)*qty - money(off)
        s.run("INSERT INTO refund VALUES (?,?,?,?,?,?,?)", s.next_id("refund", "refundid"),
              invoice, item, method, str(amount), str(datetime.now()), reason)
        s.run("UPDATE items SET stockquantity=stockquantity+? WHERE itemid=?", qty, item)
        return f"Invoice {invoice} · item {item} · INR {amount}"
