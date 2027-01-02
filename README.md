# Vehicle Management CRUD App

[Try the interactive demo](https://lucy-giang3.github.io/vehicle-crud-app/) · No installation or account required.

Browse as a customer without signing in. Open **Demo logins** to fill either account, then select **Sign in**.

| View | Username | Password | Try it |
| --- | --- | --- | --- |
| Staff | staff | staff123 | Select the Toyota Camry, receive and install the brake pads, then record a sale. |
| Manager | manager | manager123 | Check the sales report after the staff sale, or add a vehicle. |

The GitHub Pages demo uses fictional records and simulated logins. Changes stay in memory when you switch roles. Refresh to reset. These accounts do not access the Flask application or its database.

The actual app is a Flask and MySQL inventory management tool designed for a used-vehicles dealership. Visitors can browse available inventory. Staff can manage acquisitions, parts orders, sales, and management reports according to their role.

## Features

- Public inventory search by vehicle type, manufacturer, year, color, fuel, drivetrain, keyword, and price.
- Responsive storefront with database-backed featured inventory, vehicle-type browsing, and a focused search panel.
- Staff inventory tools and role-based workflows for vehicle acquisitions, parts, and sales.
- Customer and vendor lookup, plus operational and sales reports.
- SQL schema and vehicle lookup tables for a local MySQL setup.

## Tech stack

- Python 3.10+
- Flask
- MySQL 8+
- Bootstrap 5

## Run locally

1. Start the MySQL client from the project root. Use a fresh database. **The schema script drops existing application tables in the selected database.**

   ```sql
   CREATE DATABASE vehicle_db;
   USE vehicle_db;
   SOURCE vehicle_app/schema.sql;
   SOURCE vehicle_app/load_lookups.sql;
   ```

   Inventory starts empty. To create a local owner account, run the following in the same MySQL session. Save the generated password privately.

   ```sql
   SET @demo_password = HEX(RANDOM_BYTES(24));
   INSERT INTO PrivilegedUser (username, password, firstName, lastName)
   VALUES ('owner', @demo_password, 'Local', 'Owner');
   INSERT INTO OwnerUser (username) VALUES ('owner');
   INSERT INTO AcquisitionSpecialist (username) VALUES ('owner');
   INSERT INTO SalesAgent (username) VALUES ('owner');
   SELECT @demo_password AS local_owner_password;
   SET @demo_password = NULL;
   ```

2. In PowerShell, install the dependencies and start Flask.

   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   $env:DB_USER = Read-Host "MySQL user"
   $env:DB_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host "MySQL password" -AsSecureString)).Password
   python vehicle_app/app.py
   ```

3. Open <http://127.0.0.1:5000> and sign in as `owner` to manage inventory.

## Configuration

Flask reads environment variables from the shell. The database defaults to `vehicle_db` on `localhost:3306` with user `root` and an empty password. Override these with `DB_NAME`, `DB_HOST`, `DB_PORT`, `DB_USER`, and `DB_PASSWORD`. Set `FLASK_SECRET_KEY` to a private random value to preserve sessions across restarts. Otherwise the app generates a new key at startup.

## Local demo only

Staff passwords are stored in plaintext. Use unique demo credentials and fictional customer records. Keep database exports, environment files, and private keys out of Git.

## Author

Lucy Giang ([lucy-giang3](https://github.com/lucy-giang3)).

## License

This code is shared for personal use only. Commercial use is prohibited.
