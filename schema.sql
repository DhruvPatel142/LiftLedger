CREATE TABLE Location(
	Pincode CHAR(6) PRIMARY KEY,
	District VARCHAR(20) NOT NULL,
	State VARCHAR(20) NOT NULL,

    CONSTRAINT chk_location_pincode CHECK (Pincode ~ '^[0-9]{6}$')
);

CREATE TABLE Member (
    MemberID INT PRIMARY KEY,
    FirstName VARCHAR(40) NOT NULL,
    MiddleName VARCHAR(40),
    LastName VARCHAR(40) NOT NULL,
    Gender CHAR(1),
    DateOfBirth DATE,
    AddressLine_1 VARCHAR(255) NOT NULL,
    AddressLine_2 VARCHAR(255),
    Pincode CHAR(6) NOT NULL,
    JoinDate DATE DEFAULT CURRENT_DATE NOT NULL,
    Email VARCHAR(255) UNIQUE NOT NULL,
    PhoneNumber CHAR(10) UNIQUE NOT NULL,
	CONSTRAINT fk_member_location FOREIGN KEY(Pincode) REFERENCES Location(Pincode) ON UPDATE CASCADE,
    CONSTRAINT chk_member_gender CHECK (Gender IN ('M', 'F', 'O')),
    CONSTRAINT chk_member_email_format CHECK (Email LIKE '%_@__%.__%'),
    CONSTRAINT chk_member_dob CHECK (DateOfBirth <= CURRENT_DATE - INTERVAL '15 YEARS'),
    CONSTRAINT chk_member_phone_number CHECK (PhoneNumber ~ '^[0-9]{10}$')
);

CREATE TABLE Plan (
    PlanID CHAR(2) PRIMARY KEY,
    PlanName VARCHAR(20) UNIQUE NOT NULL,
    DurationMonths INT,
    PlanPrice DECIMAL(10, 2),
    PlanDiscountPercentage DECIMAL(4,2),
    CONSTRAINT chk_planprice CHECK (PlanPrice > 0),
    CONSTRAINT chk_durationmonths CHECK (DurationMonths > 0)
);

CREATE TABLE Category (
    CategoryName VARCHAR(50) PRIMARY KEY
);

CREATE TABLE Equipment (
    EquipmentID INT PRIMARY KEY,
    EquipmentName VARCHAR(255) NOT NULL,
    EquipmentCategory VARCHAR(50) NOT NULL,
    PurchaseCost DECIMAL(10, 2) NOT NULL,
    PurchaseDate DATE DEFAULT CURRENT_DATE NOT NULL,
    LastServiceDate DATE DEFAULT CURRENT_DATE NOT NULL,
    NextServiceDate DATE,
    EquipmentStatus CHAR(1) NOT NULL,
    CONSTRAINT chk_equip_status CHECK (EquipmentStatus IN ('A', 'M', 'R')), -- Active, Maintenance, Retired
    CONSTRAINT chk_servicedate CHECK (LastServiceDate >= PurchaseDate AND NextServiceDate > LastServiceDate),
    CONSTRAINT fk_equip_category FOREIGN KEY (EquipmentCategory) REFERENCES Category(CategoryName) ON UPDATE CASCADE
);


CREATE TABLE PlanEquipmentAccess (
    PlanID CHAR(2),
    EquipmentCategory VARCHAR(50),
    PRIMARY KEY (PlanID, EquipmentCategory),
    CONSTRAINT fk_pea_plan FOREIGN KEY (PlanID) REFERENCES Plan(PlanID) ON DELETE CASCADE,
    CONSTRAINT fk_pea_category FOREIGN KEY (EquipmentCategory) REFERENCES Category(CategoryName) ON UPDATE CASCADE
);

CREATE TABLE Trainer (
    TrainerID INT PRIMARY KEY,
    FirstName VARCHAR(40) NOT NULL,
	MiddleName VARCHAR(40),
	LastName VARCHAR(40) NOT NULL,
    PhoneNumber CHAR(10) UNIQUE NOT NULL,
    Email VARCHAR(255) UNIQUE NOT NULL,
    Gender CHAR(1),
    Pincode CHAR(6) NOT NULL, 
    AddressLine_1 VARCHAR(255) NOT NULL,
    AddressLine_2 VARCHAR(255),
    JoinDate DATE DEFAULT CURRENT_DATE NOT NULL,
    TrainerRating DECIMAL(3,2) NOT NULL,
    CommissionRate DECIMAL(4,2) NOT NULL,
    ExperienceYears INT NOT NULL,
    CONSTRAINT fk_trainer_location FOREIGN KEY (Pincode) REFERENCES Location(Pincode) ON UPDATE CASCADE,
    CONSTRAINT chk_trainer_gender CHECK (Gender IN ('M', 'F', 'O')),
    CONSTRAINT chk_trainer_rating CHECK (TrainerRating >= 0 AND TrainerRating <= 5.0),
    CONSTRAINT chk_trainer_email_format CHECK (Email LIKE '%_@__%.__%'),
    CONSTRAINT chk_trainer_phone_number CHECK (PhoneNumber ~ '^[0-9]{10}$')
);

CREATE TABLE WalkInCustomer (
    CustomerID INT PRIMARY KEY,
    CustomerName VARCHAR(40) NOT NULL,
    PhoneNumber CHAR(10) UNIQUE,
    Email VARCHAR(255) UNIQUE,
    CONSTRAINT chk_wic_email_format CHECK (Email LIKE '%_@__%.__%'),
    CONSTRAINT chk_wic_phone_number CHECK (PhoneNumber ~ '^[0-9]{10}$')
);

CREATE TABLE Items (
    ItemID INT PRIMARY KEY,
    ItemName VARCHAR(70) NOT NULL,
    Category VARCHAR(40),
    SellingPrice DECIMAL(10,2),
    PurchasePrice DECIMAL(10,2),
    StockQuantity INT NOT NULL,
    CONSTRAINT chk_positive_selling_price CHECK (SellingPrice >= 0),
    CONSTRAINT chk_positive_purchase_price CHECK (PurchasePrice >= 0)
);

CREATE TABLE Buyer (
    BuyerID INT PRIMARY KEY,
    MemberID INT UNIQUE,
    CustomerID INT UNIQUE,
    TrainerID INT UNIQUE,
    Type CHAR(1) NOT NULL,
    CONSTRAINT fk_buyer_member FOREIGN KEY (MemberID) REFERENCES Member(MemberID),
    CONSTRAINT fk_buyer_customer FOREIGN KEY (CustomerID) REFERENCES WalkInCustomer(CustomerID),
    CONSTRAINT fk_buyer_trainer FOREIGN KEY (TrainerID) REFERENCES Trainer(TrainerID),
    CONSTRAINT chk_buyer_exclusive CHECK (
    (MemberID IS NOT NULL AND CustomerID IS NULL AND TrainerID IS NULL AND Type='M') OR
    (MemberID IS NULL AND CustomerID IS NOT NULL AND TrainerID IS NULL AND Type='C') OR
    (MemberID IS NULL AND CustomerID IS NULL AND TrainerID IS NOT NULL AND Type='T')
    )
);

CREATE TABLE Subscription (
    SubscriptionID INT PRIMARY KEY,
    PlanID CHAR(2) NOT NULL,
	UpgradeFromPlanID CHAR(2),
    MemberID INT NOT NULL,
    TrainerID INT,
    Status CHAR(1) NOT NULL,
    BillingAmount DECIMAL(10, 2) NOT NULL,
    PaymentMethod VARCHAR(20) NOT NULL,
    StartDate TIMESTAMP NOT NULL,
    EndDate TIMESTAMP NOT NULL,
    CONSTRAINT fk_sub_plan FOREIGN KEY (PlanID) REFERENCES Plan(PlanID) ON UPDATE CASCADE,
    CONSTRAINT fk_sub_upg_from_plan FOREIGN KEY (UpgradeFromPlanID) REFERENCES Plan(PlanID) ON UPDATE CASCADE,
    CONSTRAINT fk_sub_member FOREIGN KEY (MemberID) REFERENCES Member(MemberID),
    CONSTRAINT fk_sub_trainer FOREIGN KEY (TrainerID) REFERENCES Trainer(TrainerID) ON DELETE SET NULL,
    CONSTRAINT chk_sub_dates CHECK (EndDate >= StartDate),
    CONSTRAINT chk_sub_status CHECK (Status IN ('A', 'F', 'C', 'U')), -- Active, Finished, Cancelled
    CONSTRAINT chk_sub_payment_method CHECK (PaymentMethod IN ('Cash', 'Credit Card', 'Debit Card', 'UPI', 'Net Banking', 'Cheque')),
    CONSTRAINT chk_unique_active_sub UNIQUE(MemberID, PlanID, StartDate)
);

CREATE TABLE Cancellation (
    CancellationID INT PRIMARY KEY,
    SubscriptionID INT UNIQUE NOT NULL,
    CancellationDate TIMESTAMP NOT NULL,
    Reason VARCHAR(100),
    PenaltyAmount DECIMAL(10, 2) NOT NULL,
    RefundStatus CHAR(1) NOT NULL,
    CONSTRAINT fk_cancel_sub FOREIGN KEY (SubscriptionID) REFERENCES Subscription(SubscriptionID) ON DELETE CASCADE,
    CONSTRAINT chk_refund_status CHECK (RefundStatus IN ('P', 'D')), -- Pending, Done
    CONSTRAINT chk_penaltyamount CHECK (PenaltyAmount >= 0)
);

CREATE TABLE Attendance (
    SubscriptionID INT,
    CheckInTimeStamp TIMESTAMP, 
    PRIMARY KEY (SubscriptionID, CheckInTimeStamp),
    CONSTRAINT fk_attendance_sub FOREIGN KEY (SubscriptionID) REFERENCES Subscription(SubscriptionID) ON DELETE CASCADE
);

CREATE TABLE Invoice (
    InvoiceNo INT PRIMARY KEY,
    InvoiceDate TIMESTAMP NOT NULL,
    PaymentMethod VARCHAR(20) NOT NULL,
    BuyerID INT NOT NULL,
    CONSTRAINT fk_invoice_buyer FOREIGN KEY (BuyerID) REFERENCES Buyer(BuyerID),
    CONSTRAINT chk_inv_payment_method CHECK (PaymentMethod IN ('Cash', 'Credit Card', 'Debit Card', 'UPI', 'Net Banking', 'Cheque'))
);

CREATE TABLE InvoiceDetails (
    InvoiceNo INT,
    ItemID INT,
    Quantity INT NOT NULL,
    UnitPrice DECIMAL(10,2) NOT NULL,
    DiscountApplied DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (InvoiceNo, ItemID),
    CONSTRAINT fk_invdet_invoice FOREIGN KEY (InvoiceNo) REFERENCES Invoice(InvoiceNo),
    CONSTRAINT fk_invdet_item FOREIGN KEY (ItemID) REFERENCES Items(ItemID),
    CONSTRAINT chk_quantity CHECK (Quantity > 0 AND Quantity <= 100),
    CONSTRAINT chk_unitprice CHECK (UnitPrice > 0),
    CONSTRAINT chk_discountapplied CHECK (DiscountApplied >= 0 AND DiscountApplied < UnitPrice * Quantity)
);

CREATE TABLE Refund (
    RefundId INT PRIMARY KEY,
    InvoiceNo INT NOT NULL,
    ItemID INT NOT NULL,
    RefundMethod VARCHAR(20) NOT NULL,
    RefundAmount DECIMAL(10,2) NOT NULL,
    RefundDate TIMESTAMP NOT NULL,
    RefundReason VARCHAR(100),
	CONSTRAINT unique_fk UNIQUE (InvoiceNo, ItemID),
    CONSTRAINT fk_refund_invdet FOREIGN KEY (InvoiceNo, ItemID) REFERENCES InvoiceDetails(InvoiceNo, ItemID),
    CONSTRAINT chk_refundamount CHECK (RefundAmount >= 0),
    CONSTRAINT chk_refundmethod CHECK (RefundMethod IN ('Cash', 'Net Banking', 'Cheque'))
);
