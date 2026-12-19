from datetime import date, timedelta
from gym import Gym


def populate(s):
    s.bootstrap("demo", "liftledger")
    g = Gym(s, "demo")
    g.account("desk", "liftledger", "desk")
    due = str(date.today() + timedelta(days=60))
    for name, group in [("Rowing machine", "Cardio Machines"), ("Squat rack", "Free Weights"),
                        ("Leg press", "Assisted Machines"), ("Recovery pod", "Premium Recovery")]:
        g.equipment(name, group, 45000, due)
    for name, category, price, stock in [("Steel shaker", "Gear", 399, 18), ("Whey isolate", "Supplement", 2499, 5),
                                         ("Resistance band", "Gear", 299, 14), ("Electrolytes", "Nutrition", 99, 30)]:
        g.item(name, category, price // 2, price, stock)
    for i, (first, last) in enumerate([("Asha","Sen"), ("Ravi","Roy"), ("Diya","Rao"), ("Kabir","Shah"),
                                       ("Anya","Das"), ("Isha","Patel"), ("Neel","Joshi")]):
        g.person(first, last, f"900000000{i}", first.lower()+"@example.org", "Demo Road",
                 "382007", "Gandhinagar", "Gujarat", coach=(4, 12, 4.8) if i < 2 else None)
    for i, plan in enumerate(["01","13","22","31"], 1):
        g.subscribe(i, plan, i % 2 + 1, "UPI")
        if i <= 2:
            g.check_in(i)
    g.checkout("M", 1, {1:(1,0), 4:(2,10)}, "UPI")
    g.checkout("C", g.walk_in("Guest", None), {2:(1,100)}, "Cash")
    return g
