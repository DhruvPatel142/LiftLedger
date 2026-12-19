INSERT INTO Plan (PlanID, PlanName, DurationMonths, PlanPrice, PlanDiscountPercentage) VALUES
('01', 'Silver I',   1, 1500.00, 0.00),
('02', 'Silver II',  1, 2000.00, 0.00),
('03', 'Silver III', 1, 2500.00, 0.00),
('11', 'Gold I',     3, 4000.00, 5.00),
('12', 'Gold II',    3, 5200.00, 5.00),
('13', 'Gold III',   3, 6500.00, 5.00),
('21', 'Platinum I',   6,  7500.00, 10.00),
('22', 'Platinum II',  6,  9500.00, 10.00),
('23', 'Platinum III', 6, 12000.00, 10.00),
('31', 'Diamond I',   12, 13000.00, 15.00),
('32', 'Diamond II',  12, 16000.00, 15.00),
('33', 'Diamond III', 12, 20000.00, 15.00);
INSERT INTO Category (CategoryName) VALUES
('Cardio Machines'), ('Free Weights'), ('Assisted Machines'), ('Premium Recovery');
INSERT INTO PlanEquipmentAccess (PlanID, EquipmentCategory) VALUES
('01', 'Cardio Machines'), ('01', 'Free Weights'),
('11', 'Cardio Machines'), ('11', 'Free Weights'),
('21', 'Cardio Machines'), ('21', 'Free Weights'),
('31', 'Cardio Machines'), ('31', 'Free Weights'),
('02', 'Cardio Machines'), ('02', 'Free Weights'), ('02', 'Assisted Machines'),
('12', 'Cardio Machines'), ('12', 'Free Weights'), ('12', 'Assisted Machines'),
('22', 'Cardio Machines'), ('22', 'Free Weights'), ('22', 'Assisted Machines'),
('32', 'Cardio Machines'), ('32', 'Free Weights'), ('32', 'Assisted Machines'),
('03', 'Cardio Machines'), ('03', 'Free Weights'), ('03', 'Assisted Machines'), ('03', 'Premium Recovery'),
('13', 'Cardio Machines'), ('13', 'Free Weights'), ('13', 'Assisted Machines'), ('13', 'Premium Recovery'),
('23', 'Cardio Machines'), ('23', 'Free Weights'), ('23', 'Assisted Machines'), ('23', 'Premium Recovery'),
('33', 'Cardio Machines'), ('33', 'Free Weights'), ('33', 'Assisted Machines'), ('33', 'Premium Recovery');
