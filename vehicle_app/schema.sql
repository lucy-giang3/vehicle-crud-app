
-- Schema
-- Select an empty database before running this script. Existing tables are dropped.

-- DROP TABLES (for reset)
-- Parts
DROP TABLE IF EXISTS Part;
DROP TABLE IF EXISTS PartsOrder;
DROP TABLE IF EXISTS PartsVendor;
-- Vehicle
DROP TABLE IF EXISTS VehicleColor;
DROP TABLE IF EXISTS Vehicle;
DROP TABLE IF EXISTS Color;
DROP TABLE IF EXISTS VehicleType;
DROP TABLE IF EXISTS VehicleManufacturer;
-- Sales & Acquisitions
DROP TABLE IF EXISTS Purchase;
DROP TABLE IF EXISTS Sale;
-- Customer
DROP TABLE IF EXISTS Individual;
DROP TABLE IF EXISTS Business;
DROP TABLE IF EXISTS Customer;
-- Users
DROP TABLE IF EXISTS AcquisitionSpecialist;
DROP TABLE IF EXISTS SalesAgent;
DROP TABLE IF EXISTS OperationsManager;
DROP TABLE IF EXISTS OwnerUser;
DROP TABLE IF EXISTS PrivilegedUser;


-- CREATE TABLE (initial state)

-- Users
CREATE TABLE PrivilegedUser (
    username VARCHAR(50) PRIMARY KEY,
    password VARCHAR(255) NOT NULL,
    firstName VARCHAR(50),
    lastName VARCHAR(50)
);
CREATE TABLE OwnerUser (
    username VARCHAR(50) PRIMARY KEY,
    FOREIGN KEY (username) REFERENCES PrivilegedUser(username)
);
CREATE TABLE AcquisitionSpecialist (
    username VARCHAR(50) PRIMARY KEY,
    FOREIGN KEY (username) REFERENCES PrivilegedUser(username)
);
CREATE TABLE SalesAgent (
    username VARCHAR(50) PRIMARY KEY,
    FOREIGN KEY (username) REFERENCES PrivilegedUser(username)
);
CREATE TABLE OperationsManager (
    username VARCHAR(50) PRIMARY KEY,
    FOREIGN KEY (username) REFERENCES PrivilegedUser(username)
);


-- Customer
CREATE TABLE Customer (
    customerId INT AUTO_INCREMENT PRIMARY KEY,
    customerPhone VARCHAR(20),
    customerEmail VARCHAR(100),
    streetAddress VARCHAR(255),
    city VARCHAR(50),
    state VARCHAR(50),
    postalCode VARCHAR(10)
);
CREATE TABLE Individual (
    customerId INT PRIMARY KEY,
    firstName VARCHAR(50),
    lastName VARCHAR(50),
    ssn VARCHAR(9) UNIQUE NOT NULL,
    FOREIGN KEY (customerId) REFERENCES Customer(customerId)
);
CREATE TABLE Business (
    customerId INT PRIMARY KEY,
    businessName VARCHAR(100),
    taxIdNumber VARCHAR(13) UNIQUE NOT NULL,
    contactFirstName VARCHAR(50),
    contactLastName VARCHAR(50),
    contactTitle VARCHAR(50),
    FOREIGN KEY (customerId) REFERENCES Customer(customerid)
);

-- Sales & Acquisitions
CREATE TABLE Purchase (
    purchaseId INT AUTO_INCREMENT PRIMARY KEY,
    customer INT NOT NULL,
    purchasePrice DECIMAL(10,2) NOT NULL,
    purchaseDate DATE NOT NULL,
    acquisitionSpecialist VARCHAR(50) NOT NULL,
    FOREIGN KEY (customer) REFERENCES Customer(customerId),
    FOREIGN KEY (acquisitionSpecialist) REFERENCES AcquisitionSpecialist(username)
);
CREATE TABLE Sale (
    saleId INT AUTO_INCREMENT PRIMARY KEY,
    customer INT NOT NULL,
    saleDate DATE NOT NULL,
    salesAgent VARCHAR(50) NOT NULL,
    FOREIGN KEY (customer) REFERENCES Customer(customerId),
    FOREIGN KEY (salesAgent) REFERENCES SalesAgent(username)
);

-- Vehicle
CREATE TABLE VehicleManufacturer (
    vehicleManufacturerId INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL
);
CREATE TABLE VehicleType (
    vehicleTypeId INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(15) UNIQUE NOT NULL
);
CREATE TABLE Color (
    name VARCHAR(10) PRIMARY KEY
);
CREATE TABLE Vehicle (
    vin VARCHAR(17) PRIMARY KEY,
    vcondition ENUM('Excellent','Very Good','Good','Fair','Rough'),
    drivetrainLayout  ENUM('4WD', 'AWD', 'FWD', 'RWD'),
    fuelType ENUM ('Gas', 'Diesel', 'Natural Gas', 'Hybrid', 'Plugin Hybrid', 'Battery', 'Fuel Cell'),
    horsepower INT,
    modelYear INT CHECK (modelYear BETWEEN 1000 AND 9999),
    modelName VARCHAR(100),
    notes TEXT,
    isA INT NOT NULL,
    madeBy INT NOT NULL,
    purchase INT,
    sale INT,
    price DECIMAL(10,2),
    FOREIGN KEY (isA) REFERENCES VehicleType(vehicleTypeId),
    FOREIGN KEY (madeBy) REFERENCES VehicleManufacturer(vehicleManufacturerId),
    FOREIGN KEY (purchase) REFERENCES Purchase(purchaseId),
    FOREIGN KEY (sale) REFERENCES Sale(saleId)
);
CREATE TABLE VehicleColor (
    vin VARCHAR(17) NOT NULL,
    color VARCHAR(10) NOT NULL,
    PRIMARY KEY (VIN, color),
    FOREIGN KEY (vin) REFERENCES Vehicle(vin),
    FOREIGN KEY (color) REFERENCES Color(name)
);

-- Parts
CREATE TABLE PartsVendor (
    partsVendorId INT AUTO_INCREMENT PRIMARY KEY,
    vendorName VARCHAR(100) UNIQUE,
    vendorPhoneNumber VARCHAR(20),
    streetAddress VARCHAR(255),
    city VARCHAR(50),
    state VARCHAR(50),
    postalCode VARCHAR(10)
);
CREATE TABLE PartsOrder (
    vin VARCHAR(17) NOT NULL,
    orderNumber INT(50) NOT NULL,
    orderTotal DECIMAL(10,2) NOT NULL,
    orderFrom VARCHAR(100) NOT NULL,
    PRIMARY KEY(vin, orderNumber),
    FOREIGN KEY (vin) REFERENCES Vehicle(vin),
    FOREIGN KEY (orderFrom) REFERENCES PartsVendor(vendorName)
);
CREATE TABLE Part (
    vin VARCHAR(17) NOT NULL,
    orderNumber INT CHECK (orderNumber BETWEEN 1 AND 999) NOT NULL,
    partName VARCHAR(100) NOT NULL,
    status ENUM('Ordered','Received','Installed') NOT NULL,
    description TEXT,
    vendorPartnumber VARCHAR(100),
    quantity INT NOT NULL,
    cost DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (vin, orderNumber, partName),
    FOREIGN KEY (vin) REFERENCES Vehicle(vin),
    FOREIGN KEY (vin, orderNumber) REFERENCES PartsOrder(vin, orderNumber)
);
