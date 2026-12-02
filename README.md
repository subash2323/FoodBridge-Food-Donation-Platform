# FoodBridge – Food Donation & Waste Reduction Platform

A beginner-friendly but full-stack portfolio project built with **Python Flask, SQLite, HTML, CSS and JavaScript**. FoodBridge connects food donors with verified NGOs and community organizations to help redirect suitable surplus food to people who need it.

## Features

### Donors
- Create a donor account and log in securely.
- Publish food listings with quantity, estimated servings, location and collection deadline.
- Add a food photo (PNG, JPG, JPEG or WEBP; up to 4 MB).
- Provide preparation time, storage conditions and allergen details.
- View and remove their own donation listings.
- Review NGO requests in the admin workflow (donor approval is represented in request management).

### NGOs / receivers
- Register an organization account.
- Wait for administrator verification.
- Browse and search available donations by keyword, category and city.
- Request a donation and track request status.
- Mark approved donations as collected.

### Admin
- Review and verify NGO accounts.
- View users, donations, requests and platform statistics.

### General
- Responsive modern interface.
- SQLite database created automatically.
- Passwords stored as Werkzeug password hashes.
- Role-based route access.
- Upload filename sanitization and file type / size checks.

## Requirements
- Python 3.10 or newer
- VS Code (recommended)
- A modern browser

## Run on Windows

1. Extract the ZIP file.
2. Open the `FoodBridge` folder in VS Code.
3. Open the VS Code terminal: **Terminal → New Terminal**.
4. Create a virtual environment:

   ```bash
   python -m venv venv
   ```

5. Activate it in Windows Command Prompt:

   ```bat
   venv\Scripts\activate
   ```

   If you use PowerShell:

   ```powershell
   .\venv\Scripts\Activate.ps1
   ```

6. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

7. Start the application:

   ```bash
   python app.py
   ```

8. Open this address in Chrome:

   `http://127.0.0.1:5000`

## Demo administrator account

For local learning and demonstration only:

- Email: `admin@foodbridge.local`
- Password: `Admin@12345`

Change this password and set a strong random `SECRET_KEY` before deploying anywhere public. The default secret key is for local development only.

## Suggested demo workflow

1. Log in as the demo administrator in one browser session.
2. Register a donor account in another browser/incognito window and publish a food listing.
3. Register an NGO account.
4. Log back in as admin and verify the NGO.
5. Log in as the verified NGO and request the donation.
6. Review the request workflow and mark the approved request as collected.

## Project structure

```text
FoodBridge/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── instance/
│   └── .gitkeep
├── uploads/
│   └── .gitkeep
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── auth.html
│   ├── donor_dashboard.html
│   ├── receiver_dashboard.html
│   ├── donations.html
│   ├── donation_form.html
│   ├── donation_detail.html
│   ├── admin_dashboard.html
│   └── error.html
└── static/
    ├── css/style.css
    ├── js/app.js
    └── images/
```

## Important notes before real-world deployment

This is a working educational portfolio starter, not a production-ready food safety or logistics service. Before public deployment:
- Set a strong `SECRET_KEY` using an environment variable.
- Use HTTPS and add CSRF protection.
- Add email / phone verification and stronger organization verification.
- Configure secure image storage and backup.
- Add moderation, audit logs, rate limiting and privacy controls.
- Establish local food handling, transport and donation safety procedures.
- Do not list food that is spoiled or has not been safely handled.
- Use a production WSGI server; do not run Flask's debug server publicly.

## Resume description

**FoodBridge – Food Donation & Waste Reduction Platform**  
Developed a responsive full-stack web application using Python Flask, SQLite, HTML, CSS and JavaScript to connect food donors with verified NGOs. Implemented role-based authentication, food donation listings with image uploads, search and filters, donation requests, collection status tracking and an admin verification dashboard.
