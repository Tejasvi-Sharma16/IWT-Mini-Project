# Collaborative Student Resource Exchange Library

A beginner-friendly IWT mini project using **Python Flask, MySQL, HTML, CSS and JavaScript**.

## Features
- Student registration and login (passwords are hashed)
- Upload study resources (PDF, PPT, PPTX, DOC, DOCX; maximum 10 MB)
- Search and filter approved resources by subject
- Download resources after login
- Student dashboard with upload status
- Admin approval/rejection of pending uploads

## Requirements
- Python 3.10 or newer
- MySQL Server (or XAMPP MySQL)
- VS Code (recommended)

## Setup

1. Extract this folder and open it in VS Code.
2. Start MySQL from XAMPP Control Panel or your MySQL service.
3. Open phpMyAdmin at `http://localhost/phpmyadmin`, choose **Import**, and import `database.sql`.
   - Alternatively, run the SQL file in MySQL Workbench.
4. Open the VS Code terminal in this project folder.
5. Create and activate a virtual environment (recommended):

   Windows:
   ```bash
   py -m venv venv
   venv\Scripts\activate
   ```

   macOS/Linux:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

6. Install packages:
   ```bash
   pip install -r requirements.txt
   ```
7. If your MySQL username/password differs from the defaults, set environment variables before running:

   Windows PowerShell:
   ```powershell
   $env:DB_HOST="localhost"
   $env:DB_USER="root"
   $env:DB_PASSWORD="your_mysql_password"
   $env:DB_NAME="student_resource_library"
   ```

   macOS/Linux:
   ```bash
   export DB_HOST="localhost"
   export DB_USER="root"
   export DB_PASSWORD="your_mysql_password"
   export DB_NAME="student_resource_library"
   ```

8. Run the app:
   ```bash
   python app.py
   ```
9. Open `http://127.0.0.1:5000` in your browser.

## Create the first admin
1. Register a normal account through the website.
2. In phpMyAdmin, open the `student_resource_library` database and run:
   ```sql
   UPDATE users SET is_admin = TRUE WHERE email = 'your-email@example.com';
   ```
3. Log out and log in again. The Admin link will appear in the navigation.

## Important notes
- Uploaded files are saved under `static/uploads/`; the database stores their filenames and metadata.
- New resources remain **pending** until an admin approves them.
- This is an educational mini-project starter. Before public deployment, set a strong `SECRET_KEY`, disable Flask debug mode, add CSRF protection, rate limiting, malware scanning and stricter production upload/storage controls.
- Do not upload copyrighted or private documents without permission.
