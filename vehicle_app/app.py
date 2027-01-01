import os
import re
import secrets

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import mysql.connector

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)

# Database connection helper
# Change information here to match own local database
def get_db_connection():
    return mysql.connector.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=os.environ.get("DB_USER", "root"),
        password=os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME", "vehicle_db")
    )


def get_vehicle_choices(cursor):
    """Return dropdown values from the database schema and lookup tables."""
    choices = {}
    for field in ("fuelType", "drivetrainLayout", "vcondition"):
        cursor.execute(
            """SELECT COLUMN_TYPE FROM INFORMATION_SCHEMA.COLUMNS
               WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'Vehicle' AND COLUMN_NAME = %s""",
            (field,),
        )
        row = cursor.fetchone()
        choices[field] = re.findall(r"'([^']*)'", row["COLUMN_TYPE"]) if row else []
    cursor.execute("SELECT name FROM VehicleType ORDER BY name")
    choices["types"] = [row["name"] for row in cursor.fetchall()]
    return choices

# --- PUBLIC ROUTES ---

@app.route("/")
def home():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    count_query = """
    SELECT COUNT(*) as count FROM Vehicle 
    WHERE sale IS NULL 
    AND vin NOT IN (
        SELECT vin FROM Part WHERE status IN ('Ordered', 'Received')
    )
    """
    cursor.execute(count_query)
    count = cursor.fetchone()['count']

    choices = get_vehicle_choices(cursor)
    types = choices['types']
    
    cursor.execute("SELECT name FROM VehicleManufacturer")
    manufacturers = [row['name'] for row in cursor.fetchall()]
    
    cursor.execute("SELECT DISTINCT modelYear FROM Vehicle ORDER BY modelYear DESC")
    years = [row['modelYear'] for row in cursor.fetchall()]
    
    cursor.execute("SELECT name FROM Color")
    colors = [row['name'] for row in cursor.fetchall()]

    cursor.execute("""
        SELECT v.vin, v.modelYear, v.modelName, v.price,
               vt.name AS type, vm.name AS manufacturer
        FROM Vehicle v
        JOIN VehicleType vt ON v.isA = vt.vehicleTypeId
        JOIN VehicleManufacturer vm ON v.madeBy = vm.vehicleManufacturerId
        WHERE v.sale IS NULL
          AND v.vin NOT IN (SELECT vin FROM Part WHERE status IN ('Ordered', 'Received'))
        ORDER BY v.modelYear DESC, v.vin
        LIMIT 2
    """)
    featured_vehicles = cursor.fetchall()

    cursor.close()
    conn.close()
    
    return render_template("index.html", 
                           available_count=count,
                           types=types,
                           manufacturers=manufacturers,
                           years=years,
                           colors=colors,
                           featured_vehicles=featured_vehicles,
                           fuel_types=choices['fuelType'],
                           drivetrains=choices['drivetrainLayout'])

@app.route("/public_search", methods=["GET"])
def public_search():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query = """
    SELECT 
        v.vin, v.modelYear, v.modelName, vt.name as type, vm.name as manufacturer,
        v.fuelType, v.drivetrainLayout, v.horsepower, v.notes,
        GROUP_CONCAT(vc.color SEPARATOR ', ') as colors,
        v.price as salePrice
    FROM Vehicle v
    JOIN VehicleType vt ON v.isA = vt.vehicleTypeId
    JOIN VehicleManufacturer vm ON v.madeBy = vm.vehicleManufacturerId
    JOIN Purchase p ON v.purchase = p.purchaseId
    LEFT JOIN VehicleColor vc ON v.vin = vc.vin
    LEFT JOIN Part pa ON v.vin = pa.vin
    WHERE v.sale IS NULL 
    AND v.vin NOT IN (SELECT vin FROM Part WHERE status IN ('Ordered', 'Received'))
    """
    
    filters = []
    params = []
    
    if request.args.get('type'):
        filters.append("vt.name = %s")
        params.append(request.args.get('type'))
    if request.args.get('manufacturer'):
        filters.append("vm.name = %s")
        params.append(request.args.get('manufacturer'))
    if request.args.get('year'):
        filters.append("v.modelYear = %s")
        params.append(request.args.get('year'))
    if request.args.get('color'):
        filters.append("vc.color = %s")
        params.append(request.args.get('color'))
    if request.args.get('fuelType'):
        filters.append("v.fuelType = %s")
        params.append(request.args.get('fuelType'))
    if request.args.get('drivetrain'):
        filters.append("v.drivetrainLayout = %s")
        params.append(request.args.get('drivetrain'))
    if request.args.get('keyword'):
        filters.append("(v.modelName LIKE %s OR v.notes LIKE %s OR vm.name LIKE %s)")
        key = f"%{request.args.get('keyword')}%"
        params.extend([key, key, key])

    if filters:
        query += " AND " + " AND ".join(filters)
    
    query += " GROUP BY v.vin "

    having_filters = []
    
    min_price = request.args.get('min_price')
    max_price = request.args.get('max_price')

    if min_price:
        having_filters.append("salePrice >= %s")
        params.append(min_price)
    if max_price:
        having_filters.append("salePrice <= %s")
        params.append(max_price)
        
    if having_filters:
        query += " HAVING " + " AND ".join(having_filters)
    
    query += " ORDER BY v.vin ASC"
    
    cursor.execute(query, params)
    results = cursor.fetchall()
    
    cursor.close()
    conn.close()
    return render_template("public_results.html", vehicles=results)

@app.route("/public_details/<vin>")
def public_details(vin):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query = """
    SELECT 
        v.*, 
        vt.name as type, 
        vm.name as manufacturer, 
        GROUP_CONCAT(vc.color SEPARATOR ', ') as colors,
        v.price as salePrice
    FROM Vehicle v
    JOIN VehicleType vt ON v.isA = vt.vehicleTypeId
    JOIN VehicleManufacturer vm ON v.madeBy = vm.vehicleManufacturerId
    JOIN Purchase p ON v.purchase = p.purchaseId
    LEFT JOIN VehicleColor vc ON v.vin = vc.vin
    LEFT JOIN Part pa ON v.vin = pa.vin
    WHERE v.vin = %s
    GROUP BY v.vin
    """
    
    cursor.execute(query, (vin,))
    vehicle = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    if not vehicle:
        return "Vehicle not found", 404
        
    return render_template("public_details.html", v=vehicle)

@app.route("/search", methods=["GET"])
def search():
    role = session.get('role')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    conditions = []
    params = []

    status_filter = request.args.get('status_filter', 'all')
    if role == 'Agent':
        conditions.append("v.sale IS NULL AND v.vin NOT IN (SELECT vin FROM Part WHERE status IN ('Ordered', 'Received'))")
    elif role in ['Manager', 'Owner']:
        if status_filter == 'sold':
            conditions.append("v.sale IS NOT NULL")
        elif status_filter == 'unsold':
            conditions.append("v.sale IS NULL")
        elif status_filter == 'available':
            conditions.append("v.sale IS NULL AND v.vin NOT IN (SELECT vin FROM Part WHERE status IN ('Ordered', 'Received'))")
    else:
        conditions.append("v.sale IS NULL")

    filter_map = {
        'type': 'vt.name = %s',
        'manufacturer': 'vm.name = %s',
        'year': 'v.modelYear = %s',
        'color': 'vc.color = %s',
        'vin': 'v.vin = %s',
        'fuelType': 'v.fuelType = %s',
        'drivetrain': 'v.drivetrainLayout = %s'
    }

    for key, sql in filter_map.items():
        val = request.args.get(key)
        if val:
            conditions.append(sql)
            params.append(val)

    if request.args.get('keyword'):
        conditions.append("(v.modelName LIKE %s OR v.notes LIKE %s OR vm.name LIKE %s)")
        k = f"%{request.args.get('keyword')}%"
        params.extend([k, k, k])

    query = """
    SELECT v.vin, v.modelYear, v.modelName, vt.name as type, vm.name as manufacturer,
           v.fuelType, v.drivetrainLayout, v.horsepower, v.notes,
           GROUP_CONCAT(DISTINCT vc.color SEPARATOR ', ') as colors,
           v.price as salePrice
    FROM Vehicle v
    JOIN VehicleType vt ON v.isA = vt.vehicleTypeId
    JOIN VehicleManufacturer vm ON v.madeBy = vm.vehicleManufacturerId
    JOIN Purchase p ON v.purchase = p.purchaseId
    LEFT JOIN VehicleColor vc ON v.vin = vc.vin
    LEFT JOIN Part pa ON v.vin = pa.vin
    """
    
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    
    query += " GROUP BY v.vin "

    having = []
    if request.args.get('min_price'):
        having.append("salePrice >= %s")
        params.append(request.args.get('min_price'))
    if request.args.get('max_price'):
        having.append("salePrice <= %s")
        params.append(request.args.get('max_price'))
        
    if having:
        query += " HAVING " + " AND ".join(having)
    
    query += " ORDER BY v.vin ASC"
    
    cursor.execute(query, params)
    results = cursor.fetchall()
    
    cursor.close()
    conn.close()
    return render_template("results.html", vehicles=results)

@app.route("/vehicle/<vin>")
def vehicle_details(vin):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    role = session.get('role')
    is_privileged = role in ['Manager', 'Specialist', 'Owner']
    
    query = """
    SELECT v.*, vt.name as typeName, vm.name as manufacturerName,
           p.purchasePrice, p.purchaseDate, 
           ap.firstName as acqFirstName, ap.lastName as acqLastName,
           c_seller.customerPhone as sellerPhone, c_seller.customerEmail as sellerEmail,
           c_seller.streetAddress as sellerAddress, c_seller.city as sellerCity, c_seller.state as sellerState,
           s.saleDate,
           sp.firstName as salesFirstName, sp.lastName as salesLastName,
           c_buyer.customerPhone as buyerPhone, c_buyer.customerEmail as buyerEmail,
           c_buyer.streetAddress as buyerAddress, c_buyer.city as buyerCity, c_buyer.state as buyerState,
           SUM(pa.cost) as totalPartsCost,
           GROUP_CONCAT(DISTINCT vc.color SEPARATOR ', ') as colors,
           v.price as currentPrice
    FROM Vehicle v
    JOIN VehicleType vt ON v.isA = vt.vehicleTypeId
    JOIN VehicleManufacturer vm ON v.madeBy = vm.vehicleManufacturerId
    JOIN Purchase p ON v.purchase = p.purchaseId
    JOIN PrivilegedUser ap ON p.acquisitionSpecialist = ap.username
    JOIN Customer c_seller ON p.customer = c_seller.customerId
    LEFT JOIN Sale s ON v.sale = s.saleId
    LEFT JOIN PrivilegedUser sp ON s.salesAgent = sp.username
    LEFT JOIN Customer c_buyer ON s.customer = c_buyer.customerId
    LEFT JOIN Part pa ON v.vin = pa.vin
    LEFT JOIN VehicleColor vc ON v.vin = vc.vin
    WHERE v.vin = %s
    GROUP BY v.vin
    """
    
    cursor.execute(query, (vin,))
    vehicle = cursor.fetchone()
    
    parts = []
    vehicle_status = None

    if is_privileged:
        cursor.execute("SELECT * FROM Part WHERE vin = %s", (vin,))
        parts = cursor.fetchall()
        
        # get status
        if vehicle.get('saleDate'): # If saleDate is present, its sold
            vehicle_status = {'label': 'Sold', 'class': 'bg-danger'}
        elif any(p['status'] in ['Ordered', 'Received'] for p in parts):
            vehicle_status = {'label': 'Pending Repairs', 'class': 'bg-warning text-dark'}
        else:
            vehicle_status = {'label': 'Available', 'class': 'bg-success'}
        
    cursor.close()
    conn.close()
        
    return render_template("details.html", 
                           vehicle=vehicle, 
                           parts=parts, 
                           is_privileged=is_privileged,
                           vehicle_status=vehicle_status)

# --- AUTHENTICATION ---

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")
    
    username = request.form.get("username")
    password = request.form.get("password")
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # check if user exists in PrivilegedUser
    cursor.execute("SELECT * FROM PrivilegedUser WHERE username = %s AND password = %s", (username, password))
    user = cursor.fetchone()
    
    if user:
        session['user'] = user['username']
        session['first_name'] = user['firstName']
        
        cursor.execute("SELECT username FROM OwnerUser WHERE username = %s", (username,))
        is_owner = cursor.fetchone()

        cursor.execute("SELECT username FROM OperationsManager WHERE username = %s", (username,))
        is_man = cursor.fetchone()
        
        cursor.execute("SELECT username FROM AcquisitionSpecialist WHERE username = %s", (username,))
        is_spec = cursor.fetchone()
        
        cursor.execute("SELECT username FROM SalesAgent WHERE username = %s", (username,))
        is_agent = cursor.fetchone()

        if is_owner:
            session['role'] = 'Owner'
        elif is_man:
            session['role'] = 'Manager'
        elif is_spec:
            session['role'] = 'Specialist'
        elif is_agent:
            session['role'] = 'Agent'
        
        return redirect(url_for('dashboard'))
    
    cursor.close()
    conn.close()
    return render_template("login.html", error="Invalid username or password.")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for('home'))

# --- STAFF DASHBOARD ---

@app.route("/dashboard", methods=["GET"])
def dashboard():
    if 'user' not in session:
        return redirect(url_for('home'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    query = """
        SELECT COUNT(*) as count 
        FROM Vehicle 
        WHERE sale IS NULL 
        AND vin NOT IN (
            SELECT vin FROM Part WHERE status IN ('Ordered', 'Received')
        )
    """
    cursor.execute(query)
    available_count = cursor.fetchone()['count']
    
    pending_parts_count = 0
    role = session.get('role')
    if role in ['Manager', 'Owner', 'Specialist']:
        cursor.execute("SELECT COUNT(DISTINCT vin) as count FROM Part WHERE status IN ('Ordered', 'Received')")
        pending_parts_count = cursor.fetchone()['count']

    cursor.execute("SELECT name FROM Color ORDER BY name ASC")
    colors = cursor.fetchall()
    choices = get_vehicle_choices(cursor)
    cursor.execute("SELECT name FROM VehicleManufacturer ORDER BY name ASC")
    manufacturers = cursor.fetchall()

    results = None
    if request.args.get('search_submitted'):
        conditions = []
        params = []
        
        status_filter = request.args.get('status_filter', 'all')
        if role in ['Manager', 'Owner']:
            if status_filter == 'sold':
                conditions.append("v.sale IS NOT NULL")
            elif status_filter == 'unsold':
                conditions.append("v.sale IS NULL")
            elif status_filter == 'available':
                conditions.append("v.sale IS NULL AND v.vin NOT IN (SELECT vin FROM Part WHERE status IN ('Ordered', 'Received'))")
        else:
            conditions.append("v.sale IS NULL")

        # Apply Standard Filters
        if request.args.get('type'):
            conditions.append("vt.name = %s")
            params.append(request.args.get('type'))
        if request.args.get('manufacturer'):
            conditions.append("vm.name = %s")
            params.append(request.args.get('manufacturer'))
        if request.args.get('year'):
            conditions.append("v.modelYear = %s")
            params.append(request.args.get('year'))
        if request.args.get('color'):
            conditions.append("vc.color = %s")
            params.append(request.args.get('color'))
        if request.args.get('keyword'):
            conditions.append("(v.modelName LIKE %s OR v.notes LIKE %s OR vm.name LIKE %s)")
            k = f"%{request.args.get('keyword')}%"
            params.extend([k, k, k])

        base_query = """
            SELECT v.vin, v.modelYear, v.modelName, vt.name as type, vm.name as manufacturer 
            FROM Vehicle v
            JOIN VehicleType vt ON v.isA = vt.vehicleTypeId
            JOIN VehicleManufacturer vm ON v.madeBy = vm.vehicleManufacturerId
            LEFT JOIN VehicleColor vc ON v.vin = vc.vin
        """
        if conditions:
            base_query += " WHERE " + " AND ".join(conditions)
        base_query += " GROUP BY v.vin ORDER BY v.vin ASC"

        cursor.execute(base_query, params)
        results = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("dashboard.html", 
                           name=session['first_name'], 
                           role=role, 
                           all_colors=colors,
                           manufacturers=manufacturers,
                           types=choices['types'],
                           fuel_types=choices['fuelType'],
                           drivetrains=choices['drivetrainLayout'],
                           conditions=choices['vcondition'],
                           available_count=available_count,
                           pending_parts_count=pending_parts_count,
                           search_results=results)

# --- DATA ENTRY ---

@app.route("/add_vehicle", methods=["POST"])
def add_vehicle():
    if session.get('role') not in ['Specialist', 'Manager', 'Owner']:
        return "Unauthorized", 403
    
    data = request.form
    conn = get_db_connection()
    cursor = conn.cursor()

    try:

        # look up type id from type name
        cursor.execute("SELECT vehicleTypeId FROM VehicleType WHERE name = %s", (data['type_name'],))
        result = cursor.fetchone()
        
        if not result:
            raise Exception("Invalid Vehicle Type selected.")
        
        type_id = result[0]

        # look up manufacturer id from manufacturer name
        cursor.execute("SELECT vehicleManufacturerId FROM VehicleManufacturer WHERE name = %s", (data['manu_name'],))
        m_result = cursor.fetchone()
        
        if not m_result:
            raise Exception("Invalid Vehicle Manufacturer selected.")
        
        manu_id = m_result[0]
        
        # look up customer id from email
        cursor.execute("SELECT customerId FROM Customer WHERE customerEmail = %s", (data['customerEmail'],))
        c_result = cursor.fetchone()
        
        if not c_result:
            raise Exception("Invalid Customer selected.")
        
        customer_id = c_result[0]
        
        # create Purchase record 
        purchase_query = "INSERT INTO Purchase (customer, purchasePrice, purchaseDate, acquisitionSpecialist) VALUES (%s, %s, %s, %s)"
        cursor.execute(purchase_query, (customer_id, data['p_price'], data['p_date'], session['user']))
        p_id = cursor.lastrowid

        # insert Vehicle
        initial_price = float(data['p_price']) * 1.25

        v_query = """
        INSERT INTO Vehicle (vin, modelName, modelYear, fuelType, horsepower, drivetrainLayout, vcondition, madeBy, isA, purchase, notes, price)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        cursor.execute(v_query, (
            data['vin'], data['model'], data['year'], data['fuel'], 
            data['hp'], data['drivetrain'], data['vcondition'], 
            manu_id, type_id, p_id, data.get('notes'), initial_price # Added price here
        ))

        cursor.execute("INSERT INTO VehicleColor (vin, color) VALUES (%s, %s)", (data['vin'], data['color']))
        
        conn.commit()
        flash("Vehicle and Purchase records created successfully!")
        return redirect(url_for('vehicle_details', vin=data['vin']))
    
    except Exception as e:
        conn.rollback()
        flash(f"Error: {str(e)}")
    
    return redirect(url_for('dashboard'))

@app.route("/search_vendors")
def search_vendors():
    query = request.args.get('q', '')
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT vendorName FROM PartsVendor WHERE vendorName LIKE %s LIMIT 5", (f"%{query}%",))
    results = [row[0] for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return jsonify(results)

@app.route("/add_vendor_ajax", methods=["POST"])
def add_vendor_ajax():
    # role check:
    if session.get('role') not in ['Specialist', 'Manager', 'Owner']:
        return jsonify({"success": False, "error": "Unauthorized"}), 403

    data = request.json 
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        query = """
            INSERT INTO PartsVendor (vendorName, vendorPhoneNumber, streetAddress, city, state, postalCode)
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (
            data['name'], 
            data['phone'], 
            data['street'], 
            data['city'], 
            data['state'], 
            data['zip']
        ))
        conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "error": str(e)})
    finally:
        cursor.close()
        conn.close()

@app.route("/search_customers")
def search_customers():
    query = request.args.get('q', '')
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT c.customerEmail, 
            COALESCE(i.lastName, b.businessName) as displayName
        FROM Customer c
        LEFT JOIN Individual i ON c.customerId = i.customerId
        LEFT JOIN Business b ON c.customerId = b.customerId
        WHERE c.customerEmail LIKE %s LIMIT 5
    """, (f"%{query}%",))
    
    results = [{'email': row[0]} for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()
    return jsonify(results)

@app.route("/add_customer_ajax", methods=["POST"])
def add_customer_ajax():

    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # insert into Customer table
        query = """INSERT INTO Customer (customerPhone, customerEmail, streetAddress, city, state, postalCode) 
                   VALUES (%s, %s, %s, %s, %s, %s)"""
        cursor.execute(query, (data['phone'], data['email'], data['street'], data['city'], data['state'], data['zip']))
        
        new_customer_id = cursor.lastrowid
        
        # insert into child table
        if data['type'] == 'Individual':
            cursor.execute("""INSERT INTO Individual (customerId, firstName, lastName, ssn) 
                              VALUES (%s, %s, %s, %s)""", 
                           (new_customer_id, data['firstName'], data['lastName'], data['ssn']))
        else:
            cursor.execute("""INSERT INTO Business (customerId, businessName, taxIdNumber, contactFirstName, contactLastName, contactTitle) 
                              VALUES (%s, %s, %s, %s, %s, %s)""", 
                           (new_customer_id, data['businessName'], data['taxId'], data['contactFirst'], data['contactLast'], data['contactTitle']))
        
        conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "error": str(e)})
    finally:
        cursor.close()
        conn.close()
    
@app.route("/submit_order", methods=["POST"])
def submit_order():
    # role check: 
    if session.get('role') not in ['Specialist', 'Manager', 'Owner']:
        return jsonify({"error": "Unauthorized"}), 403

    data = request.get_json()
    vin = data['vin']
    vendor = data['vendor']
    parts = data['parts']

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # get next order number
        cursor.execute("SELECT IFNULL(MAX(orderNumber), 0) + 1 FROM PartsOrder WHERE vin = %s", (vin,))
        next_order_num = cursor.fetchone()[0]

        # calculate total cost
        order_total = sum(float(p['cost']) * int(p['qty']) for p in parts)

        # insert into PartsOrder
        cursor.execute("""
            INSERT INTO PartsOrder (vin, orderNumber, orderTotal, orderFrom) 
            VALUES (%s, %s, %s, %s)
        """, (vin, next_order_num, order_total, vendor))

        # insert all parts
        part_insert_query = """
            INSERT INTO Part (vin, orderNumber, partName, status, description, vendorPartnumber, quantity, cost)
            VALUES (%s, %s, %s, 'Ordered', '', %s, %s, %s)
        """
        for p in parts:
            total_line_cost = float(p['cost']) * int(p['qty'])
            
            cursor.execute(part_insert_query, (
                vin, next_order_num, p['name'], p['partNum'], p['qty'], total_line_cost
            ))

        conn.commit()
        return jsonify({"status": "success", "orderNumber": next_order_num})

    except Exception as e:
        conn.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@app.route("/sell_vehicle/<vin>", methods=["GET"])
def sell_vehicle(vin):
    return render_template("record_sale.html", vin=vin)

@app.route("/process_sale/<vin>", methods=["POST"])
def process_sale(vin):
    
    data = request.form
    customer_email = data.get('customerEmail')
    
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT customerId FROM Customer WHERE customerEmail = %s", (customer_email,))
        result = cursor.fetchone()
        
        if not result:
            flash(f"Error: Customer {customer_email} not found.")
            return redirect(url_for('record_sale', vin=vin))
        
        customer_id = result[0]

        sale_query = """
            INSERT INTO Sale (customer, saleDate, salesAgent) 
            VALUES (%s, %s, %s)
        """
        cursor.execute(sale_query, (customer_id, data['sale_date'], session['user']))
        s_id = cursor.lastrowid

        update_vehicle = "UPDATE Vehicle SET sale = %s WHERE vin = %s"
        cursor.execute(update_vehicle, (s_id, vin))
        
        conn.commit()
        flash("Sale recorded successfully!")
        
    except Exception as e:
        conn.rollback()
        flash(f"Error recording sale: {str(e)}")
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('dashboard'))
    

# helper func to run reports
def get_report_data(query, params=None):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(query, params or ())
    results = cursor.fetchall()
    
    # get column names for the table headers
    columns = list(results[0].keys()) if results else []
    
    cursor.close()
    conn.close()
    return columns, results

@app.route("/reports/<report_type>")
def view_report(report_type):
    if session.get('role') not in ['Manager', 'Owner']:
        return "Unauthorized", 403

    title = ""
    query = ""
    
    if report_type == "avg_time":
        title = "Average Time in Inventory (Days)"
        query = """
        WITH inventory AS (
            SELECT 
                v.vin, 
                vt.name AS vehicle_type, 
                p.purchaseDate, 
                s.saleDate, 
                DATEDIFF(s.saleDate, p.purchaseDate) + 1 AS time_in_inventory
            FROM Vehicle v
            JOIN VehicleType vt ON v.isA = vt.vehicleTypeId
            JOIN Purchase p ON v.purchase = p.purchaseId
            LEFT JOIN Sale s ON v.sale = s.saleId
            WHERE s.saleDate IS NOT NULL
        )
        SELECT 
            vehicle_type, 
            CEIL(AVG(time_in_inventory)) AS avg_time_in_inventory
        FROM inventory
        GROUP BY vehicle_type
        ORDER BY vehicle_type;
        """

    elif report_type == "seller_history":
        title = "Seller History Report"
        query = """
        WITH parts_needed AS (
            SELECT v.vin, pr.customer AS seller, SUM(p.quantity) AS num_parts, SUM(p.quantity*p.cost) AS total_parts_cost
            FROM Vehicle v
            JOIN Purchase pr ON v.purchase = pr.purchaseId
            LEFT JOIN Part p ON v.vin = p.vin
            GROUP BY v.vin
        )
        SELECT 
            c.customerId AS seller, 
            COALESCE(b.businessName, CONCAT(i.firstName, ' ', i.lastName)) AS seller_name, 
            COUNT(DISTINCT p.purchaseId) AS num_sales, 
            AVG(p.purchasePrice) AS avg_price, 
            COALESCE(AVG(pn.num_parts), 0) AS avg_num_parts, 
            COALESCE(AVG(pn.total_parts_cost), 0) AS avg_parts_cost
        FROM Purchase p
        JOIN Customer c ON p.customer = c.customerId
        LEFT JOIN Individual i ON c.customerId = i.customerId
        LEFT JOIN Business b ON c.customerId = b.customerId
        LEFT JOIN parts_needed pn ON pn.seller = c.customerId
        GROUP BY c.customerId
        ORDER BY num_sales DESC, avg_price;
        """
                   
    elif report_type == "price_condition":
        title = "Price Per Condition Matrix"
        query = """
        WITH condition_price AS (
            SELECT v.vin, vt.name AS type, v.vcondition, p.purchasePrice
            FROM Vehicle v
            JOIN VehicleType vt ON v.isA = vt.vehicleTypeId
            JOIN Purchase p ON v.purchase = p.purchaseId
        )
        SELECT 'Excellent' AS `Condition`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Excellent' AND cp_e.type='Convertible') AS `Convertible`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Excellent' AND cp_e.type='Coupe') AS `Coupe`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Excellent' AND cp_e.type='Minivan') AS `Minivan`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Excellent' AND cp_e.type='Other') AS `Other`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Excellent' AND cp_e.type='Sedan') AS `Sedan`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Excellent' AND cp_e.type='SUV') AS `SUV`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Excellent' AND cp_e.type='Truck') AS `Truck`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Excellent' AND cp_e.type='Van') AS `Van`
        UNION
        SELECT 'Very Good' AS `Condition`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Very Good' AND cp_e.type='Convertible') AS `Convertible`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Very Good' AND cp_e.type='Coupe') AS `Coupe`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Very Good' AND cp_e.type='Minivan') AS `Minivan`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Very Good' AND cp_e.type='Other') AS `Other`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Very Good' AND cp_e.type='Sedan') AS `Sedan`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Very Good' AND cp_e.type='SUV') AS `SUV`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Very Good' AND cp_e.type='Truck') AS `Truck`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Very Good' AND cp_e.type='Van') AS `Van`
        UNION
        SELECT 'Good' AS `Condition`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Good' AND cp_e.type='Convertible') AS `Convertible`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Good' AND cp_e.type='Coupe') AS `Coupe`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Good' AND cp_e.type='Minivan') AS `Minivan`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Good' AND cp_e.type='Other') AS `Other`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Good' AND cp_e.type='Sedan') AS `Sedan`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Good' AND cp_e.type='SUV') AS `SUV`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Good' AND cp_e.type='Truck') AS `Truck`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Good' AND cp_e.type='Van') AS `Van`
        UNION
        SELECT 'Fair' AS `Condition`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Fair' AND cp_e.type='Convertible') AS `Convertible`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Fair' AND cp_e.type='Coupe') AS `Coupe`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Fair' AND cp_e.type='Minivan') AS `Minivan`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Fair' AND cp_e.type='Other') AS `Other`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Fair' AND cp_e.type='Sedan') AS `Sedan`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Fair' AND cp_e.type='SUV') AS `SUV`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Fair' AND cp_e.type='Truck') AS `Truck`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Fair' AND cp_e.type='Van') AS `Van`
        UNION
        SELECT 'Rough' AS `Condition`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Rough' AND cp_e.type='Convertible') AS `Convertible`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Rough' AND cp_e.type='Coupe') AS `Coupe`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Rough' AND cp_e.type='Minivan') AS `Minivan`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Rough' AND cp_e.type='Other') AS `Other`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Rough' AND cp_e.type='Sedan') AS `Sedan`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Rough' AND cp_e.type='SUV') AS `SUV`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Rough' AND cp_e.type='Truck') AS `Truck`,
            (SELECT COALESCE(AVG(cp_e.purchasePrice),0) FROM condition_price cp_e WHERE cp_e.vcondition = 'Rough' AND cp_e.type='Van') AS `Van`;
        """
    
    elif report_type == "parts_statistics":
        title = "Parts Statistics Report"
        query = """
        SELECT 
            pv.vendorName AS vendor, 
            SUM(p.quantity) AS total_parts, 
            SUM(p.quantity * p.cost) AS total_cost
        FROM PartsVendor pv
        LEFT JOIN PartsOrder po ON po.orderFrom = pv.vendorName
        LEFT JOIN Part p ON po.vin = p.vin AND po.orderNumber = p.orderNumber
        GROUP BY pv.vendorName
        ORDER BY pv.vendorName;
        """

    elif report_type == "sales_report_summary":
        title = "Monthly Sales Report"
        query = """
        WITH sales AS (
            SELECT 
                DATE_FORMAT(s.saleDate, '%Y-%m') AS sold_during, 
                v.vin, 
                v.price AS sale_price, 
                p.purchasePrice
            FROM Sale s
            JOIN Vehicle v ON v.sale = s.saleId
            JOIN Purchase p ON p.purchaseId = v.purchase
        ),
        finance AS (
            SELECT 
                ss.sold_during, 
                ss.vin, 
                ss.sale_price, 
                ss.purchasePrice,
                (SELECT SUM(po.orderTotal) FROM PartsOrder po WHERE ss.vin = po.vin) AS parts_cost
            FROM sales ss
        )
        SELECT 
            sold_during, 
            COUNT(vin) AS units_sold, 
            SUM(sale_price - purchasePrice - COALESCE(parts_cost, 0)) AS net_profit
        FROM finance
        GROUP BY sold_during
        ORDER BY sold_during DESC;
        """

    elif report_type == "sales_report_drilldown":
        title = "Sales Report Drilldown"
        year = request.args.get('year')
        month = request.args.get('month')
        
        base_query = """
        WITH sales AS (
            SELECT DATE_FORMAT(s.saleDate, '%Y-%m') AS sold_during, v.vin, v.price AS sale_price, p.purchasePrice, s.salesAgent AS sold_by
            FROM Sale s
            JOIN Vehicle v ON v.sale = s.saleId
            JOIN Purchase p ON p.purchaseId = v.purchase
        ),
        finance AS (
            SELECT ss.sold_during, ss.vin, ss.sale_price, ss.purchasePrice, ss.sold_by,
            (SELECT SUM(po.orderTotal) FROM PartsOrder po WHERE ss.vin = po.vin) AS parts_cost
            FROM sales ss
        ),
        ranking AS (
            SELECT 
                f.sold_during, 
                f.sold_by, 
                COUNT(f.vin) AS num_sold, 
                COALESCE(SUM(f.sale_price), 0) AS gross_sales
            FROM finance f
            GROUP BY f.sold_during, f.sold_by
        )
        SELECT * FROM ranking r
        """
        params = []
        if year and month:
            formatted_date = f"{year}-{month.zfill(2)}"
            query = base_query + " WHERE r.sold_during = %s ORDER BY r.sold_during DESC, r.num_sold DESC, r.gross_sales DESC"
            params = [formatted_date]
        elif year:
            query = base_query + " WHERE r.sold_during LIKE %s ORDER BY r.sold_during DESC, r.num_sold DESC, r.gross_sales DESC"
            params = [f"{year}%"]
        else:
            query = base_query + " ORDER BY r.sold_during DESC, r.num_sold DESC, r.gross_sales DESC"

        columns, data = get_report_data(query, tuple(params))
        return render_template("report.html", title=title, columns=columns, data=data)
    
    else:
        return f"Report type '{report_type}' not found or not yet implemented.", 404
    
    columns, data = get_report_data(query)
    return render_template("report.html", title=title, columns=columns, data=data)

@app.route("/api/search_customers_detailed", methods=["GET"])
def search_customers_detailed():
    query = request.args.get('q', '')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM Customer WHERE customerEmail LIKE %s", (f"%{query}%",))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(results)

@app.route("/api/search_orders", methods=["GET"])
def search_orders():
    q = request.args.get('q', '')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query = """
        SELECT p.*, o.orderTotal, o.orderFrom, v.modelName 
        FROM Part p 
        JOIN PartsOrder o ON p.vin = o.vin AND p.orderNumber = o.orderNumber
        JOIN Vehicle v ON p.vin = v.vin 
        WHERE p.vin LIKE %s
        ORDER BY p.vin, p.orderNumber
    """
    cursor.execute(query, (f"%{q}%",))
    results = cursor.fetchall()
    
    cursor.close()
    conn.close()
    return jsonify(results)

@app.route("/api/search_vendors_detailed", methods=["GET"])
def search_vendors_detailed():
    query = request.args.get('q', '')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM PartsVendor WHERE vendorName LIKE %s", (f"%{query}%",))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(results)
    
@app.route("/update_all_parts", methods=["POST"])
def update_all_parts():
    if session.get('role') not in ['Specialist', 'Owner']:
        return "Unauthorized", 403

    vin = request.form.get("vin")
    order_numbers = request.form.getlist("orderNumber[]")
    part_names = request.form.getlist("partName[]")
    new_statuses = request.form.getlist("status[]")

    status_order = {'Ordered': 0, 'Received': 1, 'Installed': 2}

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    for order_num, part_name, new_status in zip(order_numbers, part_names, new_statuses):
        cursor.execute("SELECT status FROM Part WHERE vin = %s AND orderNumber = %s AND partName = %s", 
                       (vin, order_num, part_name))
        current = cursor.fetchone()
        
        if current:
            current_status = current['status']
            
            if current_status == 'Installed':
                continue

            if status_order.get(new_status, 0) < status_order.get(current_status, 0):
                continue

            cursor.execute("""
                UPDATE Part SET status = %s 
                WHERE vin = %s AND orderNumber = %s AND partName = %s
            """, (new_status, vin, order_num, part_name))

    conn.commit()
    cursor.close()
    conn.close()

    return redirect(url_for('vehicle_details', vin=vin))

if __name__ == "__main__":
    app.run()
