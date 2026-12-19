import os
import tempfile
import unittest
from datetime import date
from pathlib import Path

import reports as r
from demo import populate
from gym import Gym, months_after, money
from storage import Store


class Operations(unittest.TestCase):
    def setUp(self):
        self.s = Store()
        self.addCleanup(self.s.db.close)
        self.s.setup()
        self.g = populate(self.s)

    def test_login(self):
        self.assertEqual(self.s.login("demo","liftledger"),"admin")
        with self.assertRaises(ValueError):
            self.s.login("demo","wrong")
        self.g.password("liftledger", "longer-test-pass")
        self.assertEqual(self.s.login("demo","longer-test-pass"),"admin")

    def test_roles_and_revocation(self):
        desk = Gym(self.s,"desk")
        with self.assertRaises(ValueError):
            desk.restock(1,5)
        self.g.access("desk",False)
        with self.assertRaises(ValueError):
            desk.walk_in("Sam",None)
        with self.assertRaises(ValueError):
            self.s.login("desk","liftledger")

    def test_subscription_lifecycle(self):
        with self.assertRaises(ValueError):
            self.g.subscribe(1,"01",None,"Cash")
        new = self.g.subscribe(1,"13",1,"UPI",True)
        self.assertEqual(self.s.one("SELECT status FROM subscription WHERE subscriptionid=1"),("U",))
        self.assertEqual(self.g.current(1),(new,"13",6175))
        self.g.assign(1,2)
        self.g.settle(self.g.cancel(1,"Moved",175))
        self.assertIsNone(self.g.active(1))
        self.assertEqual(self.s.one(r.CANCEL)[3:],(6000,"D"))
        self.g.subscribe(1,"01",None,"Cash")

    def test_failed_upgrade_rollback(self):
        with self.assertRaises(self.s.errors):
            self.g.subscribe(1,"13",999,"UPI",True)
        self.assertEqual(self.g.current(1)[1],"01")
        with self.assertRaises(ValueError):
            self.g.subscribe(3,"01",None,"UPI",True)

    def test_expiration(self):
        self.s.run("UPDATE subscription SET startdate='2020-01-01',enddate='2020-02-01' WHERE memberid=1")
        with self.assertRaises(ValueError):
            self.g.check_in(1)
        self.g.subscribe(1,"11",None,"Cash")
        self.assertEqual(self.s.one("SELECT status FROM subscription WHERE subscriptionid=1"),("F",))

    def test_access(self):
        self.assertEqual(list(dict(self.g.allowed(1))),[1,2])
        self.g.service(2,"M")
        self.assertEqual(len(self.g.allowed(1)),1)
        with self.assertRaises(ValueError):
            self.g.check_in(1,4)
        with self.assertRaises(ValueError):
            self.g.check_in(1)
        self.g.check_in(3,3)

    def test_plan_price_snapshot(self):
        self.g.reprice("01",2500,5)
        self.assertEqual(self.g.current(1)[2],1500)
        self.assertEqual(self.g.price("01")[1],2375)
        self.g.plan("X1","Flex",2,2500,10,["Free Weights"])
        self.assertEqual(self.g.price("X1")[1],2250)

    def test_invalid_dob(self):
        with self.assertRaises(ValueError):
            self.g.person("A","B","1234567890","ab@example.org","Sample","123456","Test","Test","2024-01-01")
        self.assertFalse(self.s.rows("SELECT 1 FROM location WHERE pincode='123456'"))

    def test_rollback_after_first_line(self):
        before = self.s.rows(r.STOCK)
        self.s.run("""CREATE TRIGGER fail_line BEFORE INSERT ON invoicedetails WHEN NEW.itemid=3
                      BEGIN SELECT RAISE(ABORT,'failure'); END""")
        with self.assertRaises(self.s.errors):
            self.g.checkout("T",1,{1:(2,0),3:(1,0)},"Cash")
        self.assertEqual(self.s.rows(r.STOCK),before)
        self.assertEqual(len(self.s.rows(r.BILLS)),2)
        self.assertFalse(self.s.rows("SELECT 1 FROM buyer WHERE type='T'"))

    def test_returns(self):
        self.s.run("UPDATE items SET sellingprice=300 WHERE itemid=4")
        self.g.refund(1,4,"Cash","Returned")
        self.assertEqual(self.s.one("SELECT refundamount FROM refund"),(188,))
        with self.assertRaises(ValueError):
            self.g.refund(1,4,"Cash","Returned")
        self.assertEqual(self.s.one("SELECT stockquantity FROM items WHERE itemid=4"),(30,))

    def test_invalid_cart(self):
        for cart in [{},{1:(0,0)},{1:(1,399)},{2:(5,0)},{1:(1,-1)}]:
            with self.assertRaises(ValueError):
                self.g.checkout("M",1,cart,"Cash")

    def test_reports(self):
        for sql in r.reports(False).values():
            self.s.rows(*sql)
        self.assertEqual(len(r.reports(True)),33)
        self.assertEqual(self.s.one(r.BILLS)[3],"Guest")

    def test_persistence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"sample.db"
            for i in range(2):
                s = Store(path)
                s.setup()
                if not i:
                    s.bootstrap("user","test-secret")
                self.assertEqual(s.login("user","test-secret"),"admin")
                self.assertEqual(len(s.rows(r.PLANS)),12)
                s.db.close()

    def test_rounding_and_calendar(self):
        self.assertEqual(months_after(date(2024,1,31),1),date(2024,2,29))
        self.assertEqual(str(money("10.125")),"10.13")


@unittest.skipUnless(os.getenv("LIFTLEDGER_TEST_DSN"), "Needs an empty PostgreSQL test database")
class Postgres(unittest.TestCase):
    def test_end_to_end(self):
        s = Store(dsn=os.environ["LIFTLEDGER_TEST_DSN"])
        self.addCleanup(s.db.close)
        self.assertEqual(s.one("SELECT current_database()")[0],"liftledger_test")
        self.assertTrue(s.one("SELECT to_regclass('gym.member') IS NULL")[0])
        s.setup()
        g = populate(s)
        s.setup()
        self.assertEqual(s.login("demo","liftledger"),"admin")
        g.subscribe(1,"13",1,"UPI",True)
        g.refund(1,4,"Cash","Returned")
        self.assertEqual(len(s.rows(r.BILLS)),2)
        for sql in r.reports(True).values():
            s.rows(*sql)
