-- FITZONE GYM MANAGEMENT SYSTEM -  QUERIES

-- 1. The "All-Access" Plans (Relational Division)
-- Business Question: Which gym plans grant members access to every single equipment category available in the gym?
-- Concepts: Relational Division, Double NOT EXISTS.
SELECT P.PlanName 
FROM Plan P
WHERE NOT EXISTS (
    SELECT C.CategoryName 
    FROM Category C
    WHERE NOT EXISTS (
        SELECT 1 
        FROM PlanEquipmentAccess PEA 
        WHERE PEA.PlanID = P.PlanID 
        AND PEA.EquipmentCategory = C.CategoryName
    )
);

-- 2. The "Supplement Loyalists" (Relational Division)
-- Business Question: Find Members who have purchased every single item we sell in the 'Supplements' category.
-- Concepts: Relational Division across 4 joined tables.
SELECT M.MemberID, M.FirstName, M.LastName
FROM Member M
WHERE NOT EXISTS (
    SELECT I.ItemID 
    FROM Items I 
    WHERE I.Category = 'Supplements'
    AND NOT EXISTS (
        SELECT 1 
        FROM Buyer B
        JOIN Invoice INV ON B.BuyerID = INV.BuyerID
        JOIN InvoiceDetails ID ON INV.InvoiceNo = ID.InvoiceNo
        WHERE B.MemberID = M.MemberID 
        AND ID.ItemID = I.ItemID
    )
);

-- 3. The Ultimate Polymorphic Receipt (Universal Buyer Resolution)
-- Business Question: Generate a master ledger of all retail sales, dynamically resolving the buyer's name regardless of whether they are a Member, Trainer, or Walk-in Customer.
-- Concepts: Polymorphic LEFT JOINs, COALESCE().
SELECT 
    INV.InvoiceNo, 
    INV.InvoiceDate,
    I.ItemName,
    COALESCE(M.FirstName || ' ' || M.LastName, W.CustomerName, T.FirstName || ' ' || T.LastName) AS BuyerName,
    B.Type AS BuyerRole,
    (ID.Quantity * ID.UnitPrice) - ID.DiscountApplied AS NetAmountPaid
FROM Invoice INV
JOIN Buyer B ON INV.BuyerID = B.BuyerID
JOIN InvoiceDetails ID ON INV.InvoiceNo = ID.InvoiceNo
JOIN Items I ON ID.ItemID = I.ItemID
LEFT JOIN Member M ON B.MemberID = M.MemberID
LEFT JOIN WalkInCustomer W ON B.CustomerID = W.CustomerID
LEFT JOIN Trainer T ON B.TrainerID = T.TrainerID
ORDER BY INV.InvoiceDate DESC;

-- 4. The "Ghost" Subscribers (Set Difference Logic)
-- Business Question: Which members bought a subscription but have never checked into the gym? (Identifies wasted money / high churn risk).
-- Concepts: NOT EXISTS / Unmatched records.
SELECT M.FirstName, M.LastName, S.PlanID, S.StartDate
FROM Member M
JOIN Subscription S ON M.MemberID = S.MemberID
WHERE S.Status = 'A'
AND NOT EXISTS (
    SELECT 1 
    FROM Attendance A 
    WHERE A.SubscriptionID = S.SubscriptionID
);

-- 5. Net Retail Profit Margins
-- Business Question: What is the actual net profit of each item category, factoring in the purchase cost, selling price, applied discounts, and quantities sold?
-- Concepts: Complex Aggregation, Mathematical projections.
SELECT 
    I.Category,
    SUM(ID.Quantity) AS TotalUnitsSold,
    SUM(ID.Quantity * I.PurchasePrice) AS TotalCostOfGoods,
    SUM((ID.Quantity * ID.UnitPrice) - ID.DiscountApplied) AS NetRevenue,
    SUM((ID.Quantity * ID.UnitPrice) - ID.DiscountApplied) - SUM(ID.Quantity * I.PurchasePrice) AS GrossProfit
FROM Items I
JOIN InvoiceDetails ID ON I.ItemID = ID.ItemID
GROUP BY I.Category
ORDER BY GrossProfit DESC;

-- 6. The Financial Impact of Cancellations
-- Business Question: Which subscription plans have the highest cancellation rates, and how much penalty revenue have we recovered from them?
-- Concepts: GROUP BY, HAVING, multiple JOINs.
SELECT 
    P.PlanName, 
    COUNT(C.CancellationID) AS TotalCancellations,
    SUM(C.PenaltyAmount) AS TotalPenaltiesCollected
FROM Cancellation C
JOIN Subscription S ON C.SubscriptionID = S.SubscriptionID
JOIN Plan P ON S.PlanID = P.PlanID
GROUP BY P.PlanName
HAVING COUNT(C.CancellationID) > 0
ORDER BY TotalPenaltiesCollected DESC;

-- 7. Refund Leakage Identification
-- Business Question: Identify retail items that have an abnormally high refund amount compared to how much they cost.
-- Concepts: LEFT JOIN, SUM(), GROUP BY.
SELECT 
    I.ItemName, 
    COUNT(ID.InvoiceNo) AS TimesSold,
    SUM(R.RefundAmount) AS TotalMoneyRefunded
FROM Items I
JOIN InvoiceDetails ID ON I.ItemID = ID.ItemID
LEFT JOIN Refund R ON ID.InvoiceNo = R.InvoiceNo AND ID.ItemID = R.ItemID
GROUP BY I.ItemName
HAVING SUM(COALESCE(R.RefundAmount, 0)) > 0
ORDER BY TotalMoneyRefunded DESC;

-- 8. Heavy Retail Spenders (Correlated Subquery)
-- Business Question: Find all Walk-In Customers who spent more on a single invoice than the average invoice amount of the entire gym.
-- Concepts: Correlated Subquery in WHERE clause.
SELECT W.CustomerName, INV.InvoiceNo, INV.InvoiceDate
FROM WalkInCustomer W
JOIN Buyer B ON W.CustomerID = B.CustomerID
JOIN Invoice INV ON B.BuyerID = INV.BuyerID
WHERE (
    SELECT SUM((ID.Quantity * ID.UnitPrice) - ID.DiscountApplied)
    FROM InvoiceDetails ID
    WHERE ID.InvoiceNo = INV.InvoiceNo
) > (SELECT AVG(InvoiceTotal) FROM (
       SELECT SUM((Quantity * UnitPrice) - DiscountApplied) AS InvoiceTotal
       FROM InvoiceDetails GROUP BY InvoiceNo
   ) AS Totals
);

-- 9. Discount Abuse Detection
-- Business Question: Find invoices where the cashier gave a discount that was 20% or more of the original total price.
-- Concepts: Aggregation, Mathematical filtering in HAVING.
SELECT 
    ID.InvoiceNo, 
    SUM(ID.Quantity * ID.UnitPrice) AS RawTotal,
    SUM(ID.DiscountApplied) AS TotalDiscount
FROM InvoiceDetails ID
GROUP BY ID.InvoiceNo
HAVING SUM(ID.DiscountApplied) >= (SUM(ID.Quantity * ID.UnitPrice) * 0.20);

-- 10. High-Risk Churn Indicator
-- Business Question: Find members with Active subscriptions who haven't checked in for the last 30 days.
-- Concepts: Aggregate MAX(), Temporal/Date Math in HAVING.
SELECT 
    M.MemberID, 
    M.FirstName, 
    M.LastName, 
    MAX(A.CheckInTimeStamp) AS LastCheckIn
FROM Member M
JOIN Subscription S ON M.MemberID = S.MemberID
JOIN Attendance A ON S.SubscriptionID = A.SubscriptionID
WHERE S.Status = 'A'
GROUP BY M.MemberID, M.FirstName, M.LastName
HAVING MAX(A.CheckInTimeStamp) < CURRENT_DATE - INTERVAL '30 days';

-- 11. Peak Gym Hours Optimization
-- Business Question: What are the busiest hours of the day across the gym's history to optimize trainer and janitor schedules?
-- Concepts: EXTRACT(), sorting aggregations.
SELECT 
    EXTRACT(HOUR FROM CheckInTimeStamp) AS HourOfDay, 
    COUNT(*) AS TotalFootTraffic
FROM Attendance
GROUP BY EXTRACT(HOUR FROM CheckInTimeStamp)
ORDER BY TotalFootTraffic DESC;

-- 12. Premium Recovery Access Tracking
-- Business Question: Generate a list of all active members who are paying for a tier high enough to access the 'Premium Recovery' equipment (Massage chairs).
-- Concepts: Multi-level joins bridging the schema.
SELECT DISTINCT M.FirstName, M.LastName, P.PlanName
FROM Member M
JOIN Subscription S ON M.MemberID = S.MemberID
JOIN Plan P ON S.PlanID = P.PlanID
JOIN PlanEquipmentAccess PEA ON P.PlanID = PEA.PlanID
WHERE S.Status = 'A' 
AND PEA.EquipmentCategory = 'Premium Recovery';

-- 13. Cross-Selling Success Rate
-- Business Question: Find all active gym members who have also purchased retail items (Supplements/Gear).
-- Concepts: EXISTS spanning polymorphic boundaries.
SELECT M.FirstName, M.LastName 
FROM Member M
JOIN Subscription S ON M.MemberID = S.MemberID
WHERE S.Status = 'A'
AND EXISTS (
    SELECT 1 
    FROM Buyer B 
    JOIN Invoice INV ON B.BuyerID = INV.BuyerID
    JOIN InvoiceDetails ID ON INV.InvoiceNo = ID.InvoiceNo
    JOIN Items I ON ID.ItemID = I.ItemID
    WHERE B.MemberID = M.MemberID
    AND I.Category IN ('Supplements', 'Gear')
);

-- 14. Multiple Active Subscriptions Anomaly
-- Business Question: Find members who accidentally have more than one 'Active' subscription running concurrently.
-- Concepts: GROUP BY anomalies.
SELECT M.MemberID, M.FirstName, M.LastName, COUNT(S.SubscriptionID) AS ActiveSubs
FROM Member M
JOIN Subscription S ON M.MemberID = S.MemberID
WHERE S.Status = 'A'
GROUP BY M.MemberID, M.FirstName, M.LastName
HAVING COUNT(S.SubscriptionID) > 1;

-- 15. Projected Trainer Commission
-- Business Question: Calculate how much commission each trainer is projected to earn from the active plans they currently manage.
-- Concepts: Inline math with SUM, JOINs, and grouping.
SELECT 
    T.FirstName || ' ' || T.LastName AS TrainerFullName,
    COUNT(S.SubscriptionID) AS ActiveClients,
    SUM(S.BillingAmount * (T.CommissionRate / 100)) AS ProjectedCommission
FROM Trainer T
JOIN Subscription S ON T.TrainerID = S.TrainerID
WHERE S.Status = 'A'
GROUP BY T.TrainerID, T.FirstName, T.LastName
ORDER BY ProjectedCommission DESC;

-- 16. Trainer Client-Retention Ratio
-- Business Question: For each trainer, compare how many of their clients cancelled vs how many stayed active or finished normally.
-- Concepts: Conditional Aggregation using CASE (standard SQL).
SELECT 
    T.FirstName || ' ' || T.LastName AS TrainerFullName,
    COUNT(CASE WHEN S.Status = 'C' THEN 1 END) AS CancelledClients,
    COUNT(CASE WHEN S.Status IN ('A', 'F') THEN 1 END) AS SuccessfulClients
FROM Trainer T
LEFT JOIN Subscription S ON T.TrainerID = S.TrainerID
GROUP BY T.FirstName, T.LastName;

-- 17. Top-Rated Trainers With Heavy Workloads
-- Business Question: Find elite trainers (Rating >= 4.5) who are managing more than 3 active subscriptions.
-- Concepts: Combining WHERE filtering with HAVING post-aggregation filtering.
SELECT T.FirstName || ' ' || T.LastName AS TrainerFullName, T.TrainerRating, COUNT(S.SubscriptionID) AS ClientCount
FROM Trainer T
JOIN Subscription S ON T.TrainerID = S.TrainerID
WHERE T.TrainerRating >= 4.5 AND S.Status = 'A'
GROUP BY T.FirstName, T.LastName, T.TrainerRating
HAVING COUNT(S.SubscriptionID) > 3;

-- 18. Hyper-Local Trainer Matches
-- Business Question: Find instances where a Trainer and a Member live in the exact same Pincode (useful for assigning local neighborhood trainers).
-- Concepts: Joining disparate entities based on geographic keys.
SELECT T.FirstName || ' ' || T.LastName AS TrainerFullName, M.FirstName AS MemberName, L.District, L.Pincode
FROM Trainer T
JOIN Member M ON T.Pincode = M.Pincode
JOIN Location L ON T.Pincode = L.Pincode
ORDER BY L.Pincode;

-- 19. Dead Stock Identification
-- Business Question: Find retail items sitting in the inventory that have never been sold.
-- Concepts: LEFT JOIN where child is NULL.
SELECT I.ItemName, I.Category, I.StockQuantity
FROM Items I
LEFT JOIN InvoiceDetails ID ON I.ItemID = ID.ItemID
WHERE ID.InvoiceNo IS NULL;

-- 20. Overdue Equipment Maintenance Liability
-- Business Question: Identify equipment that is currently marked 'Active' but has passed its scheduled Next Service Date.
-- Concepts: Date comparison.
SELECT EquipmentName, EquipmentCategory, LastServiceDate, NextServiceDate
FROM Equipment
WHERE EquipmentStatus = 'A' 
AND NextServiceDate < CURRENT_DATE
ORDER BY NextServiceDate ASC;

-- 21. Inventory Depletion Warning
-- Business Question: Find items where the remaining StockQuantity is less than the total amount of that item we have sold historically (Time to restock).
-- Concepts: Aggregating subqueries against a scalar column.
SELECT I.ItemName, I.StockQuantity, SUM(ID.Quantity) AS TotalSoldHistorically
FROM Items I
JOIN InvoiceDetails ID ON I.ItemID = ID.ItemID
GROUP BY I.ItemID, I.ItemName, I.StockQuantity
HAVING I.StockQuantity < SUM(ID.Quantity);

-- 22. Global Gym Reach (UNION)
-- Business Question: Generate a master marketing list of every single unique email address in our system across all human entities.
-- Concepts: UNION (removes duplicates natively).
SELECT Email, 'Member' AS Persona FROM Member WHERE Email IS NOT NULL
UNION
SELECT Email, 'Trainer' AS Persona FROM Trainer WHERE Email IS NOT NULL
UNION
SELECT Email, 'Walk-In' AS Persona FROM WalkInCustomer WHERE Email IS NOT NULL;

-- 23. The Master Event Timeline (UNION with Sorting)
-- Business Question: The auditors want a unified, chronological timeline of all negative financial events: Cancellations and Refunds.
-- Concepts: UNION, standardizing column names, ORDER BY across a union.
SELECT 
    'Subscription Cancelled' AS EventType, 
    CancellationDate AS EventDate, 
    Reason AS EventReason, 
    PenaltyAmount AS FinancialImpact
FROM Cancellation
UNION
SELECT 
    'Item Refunded' AS EventType, 
    RefundDate AS EventDate, 
    RefundReason AS EventReason, 
    RefundAmount AS FinancialImpact
FROM Refund
ORDER BY EventDate DESC;

-- 24. Incremental Revenue from Upgrades
-- Business Question: Exactly how much pure "upsell" revenue has the gym generated strictly by members choosing to upgrade their plans mid-cycle?
SELECT SUM(BillingAmount) AS TotalUpsellRevenue
FROM Subscription
WHERE UpgradeFromPlanID IS NOT NULL;

-- 25. Most Popular Upgrade Paths (The "Upsell Pipeline")
-- Business Question: What is the most common path users take when upgrading their memberships (e.g., jumping from Silver I to Gold I)?
SELECT 
    P_OLD.PlanName AS FromPlan, 
    P_NEW.PlanName AS ToPlan, 
    COUNT(S.SubscriptionID) AS TimesUpgraded,
    SUM(S.BillingAmount) AS TotalRevenueFromPath
FROM Subscription S
JOIN Plan P_NEW ON S.PlanID = P_NEW.PlanID
JOIN Plan P_OLD ON S.UpgradeFromPlanID = P_OLD.PlanID
WHERE S.UpgradeFromPlanID IS NOT NULL
GROUP BY P_OLD.PlanName, P_NEW.PlanName
ORDER BY TimesUpgraded DESC, TotalRevenueFromPath DESC;
