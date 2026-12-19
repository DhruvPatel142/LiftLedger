"""Operational views and the original PostgreSQL analytics library."""
from datetime import date, datetime, timedelta
from storage import source

MEMBERS = """SELECT memberid AS id,firstname||' '||lastname AS member,phonenumber AS phone,email
             FROM member"""
TRAINERS = """SELECT trainerid AS id,firstname||' '||lastname AS trainer,experienceyears AS years,
              trainerrating AS rating,commissionrate AS pct FROM trainer"""
WALKINS = "SELECT customerid AS id,customername AS customer,phonenumber AS phone FROM walkincustomer"
PLANS = """SELECT planid AS id,planname AS plan,durationmonths AS months,planprice AS inr,
           plandiscountpercentage AS off_pct FROM plan ORDER BY 1"""
STOCK = """SELECT itemid AS id,itemname AS product,category,sellingprice AS inr,
           stockquantity AS stock FROM items ORDER BY stockquantity"""
GEAR = """SELECT equipmentid AS id,equipmentname AS equipment,equipmentcategory AS category,
          equipmentstatus AS state,nextservicedate AS due FROM equipment ORDER BY nextservicedate"""
CANCEL = """SELECT cancellationid AS id,memberid,reason,billingamount-penaltyamount AS due_inr,
            refundstatus AS state FROM cancellation JOIN subscription USING(subscriptionid) ORDER BY 1 DESC"""
BILLS = """SELECT invoiceno AS bill,invoicedate AS sold,paymentmethod AS method,
           COALESCE(m.firstname||' '||m.lastname,t.firstname||' '||t.lastname,w.customername) AS buyer,
           SUM(quantity*unitprice-discountapplied) AS inr FROM invoice JOIN buyer USING(buyerid)
           JOIN invoicedetails USING(invoiceno) LEFT JOIN member m USING(memberid)
           LEFT JOIN trainer t ON t.trainerid=buyer.trainerid LEFT JOIN walkincustomer w USING(customerid)
           GROUP BY 1,2,3,4 ORDER BY 1 DESC"""
RECEIPT = """SELECT itemid AS id,itemname AS product,quantity AS qty,unitprice AS price,
             discountapplied AS discount,quantity*unitprice-discountapplied AS paid,
             COALESCE(refundamount,0) AS returned FROM invoicedetails JOIN items USING(itemid)
             LEFT JOIN refund USING(invoiceno,itemid) WHERE invoiceno=?"""
LIVE = "status='A' AND startdate<=? AND enddate>?"


def reports(pg):
    now = str(datetime.now())
    live = (now, now)
    week = str(datetime.now() + timedelta(days=7))
    views = {
        "Expiring in 7 days": (f"""SELECT memberid,firstname,phonenumber,enddate FROM member
            JOIN subscription USING(memberid) WHERE {LIVE} AND enddate<=? ORDER BY enddate""", *live, week),
        "Trainer commissions": (f"""SELECT trainerid,firstname,COUNT(*) AS clients,
            ROUND(SUM(billingamount)*commissionrate/100,2) AS projected_inr FROM trainer
            JOIN subscription USING(trainerid) WHERE {LIVE} GROUP BY trainerid,firstname,commissionrate""", *live),
        "Daily attendance": ("""SELECT substr(CAST(checkintimestamp AS TEXT),1,10) AS day,
            COUNT(*) AS visits,COUNT(DISTINCT memberid) AS members FROM attendance
            JOIN subscription USING(subscriptionid) GROUP BY 1 ORDER BY 1 DESC""",),
        "Retail sales by product": ("""SELECT itemname,SUM(quantity) AS units,
            SUM(quantity*unitprice-discountapplied) AS gross_inr,SUM(COALESCE(refundamount,0)) AS returns_inr,
            SUM(quantity*unitprice-discountapplied-COALESCE(refundamount,0)) AS net_inr
            FROM invoicedetails JOIN items USING(itemid) LEFT JOIN refund USING(invoiceno,itemid)
            GROUP BY itemid,itemname""",),
        "Membership billing": ("""SELECT planname,COUNT(*) AS terms,SUM(billingamount) AS billed_inr,
            SUM(CASE WHEN refundstatus='D' THEN billingamount-penaltyamount ELSE 0 END) AS returned_inr
            FROM plan JOIN subscription USING(planid) LEFT JOIN cancellation USING(subscriptionid)
            GROUP BY planname""",),
        "Service due": (GEAR.replace(" ORDER BY", " WHERE nextservicedate<=? AND equipmentstatus<>'R' ORDER BY"),
                        str(date.today())),
        "Low stock": (STOCK.replace(" ORDER BY", " WHERE stockquantity<=5 ORDER BY"),),
        "Audit log": ("SELECT * FROM ledger_events ORDER BY happened DESC",),
    }
    if pg:
        for query in source("analytics.sql").split(";"):
            if query.strip():
                title = next(line for line in query.splitlines() if line.startswith("-- ") and line[3].isdigit())
                views[title.split(". ", 1)[1]] = (query,)
    return views
