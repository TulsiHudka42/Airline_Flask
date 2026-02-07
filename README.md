# Airline Demo (Flask + Jinja2)

A simplified single-airline website implementing login/enrollment, flight booking, seat reservation, flight status/schedules, account management, and logout.

## Features covered
- Login & Enrollment, FF number generation, password recovery
- Book round trips with pricing by miles, pay by 25,000 miles or card
- Reserve seats with a visual seat map (outbound flight demo)
- Public flight status and schedules (no login)
- My Account: view/update profile, view reservations
- Logout

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export FLASK_APP=app.py  # Windows PowerShell: $env:FLASK_APP="app.py"
python app.py  # launches with auto-init DB if missing
```

Open http://127.0.0.1:5000/

Demo login:
- FF number: `FF00000001`
- Password: `demo1234`

## Development notes

- SQLite DB lives in `instance/airline.db`. If you want to reset the DB:
  ```bash
  flask init-db
  ```
- Flight seed uses cities: TXS, NYC, LAX, CHI and next 10 days of flights.
- Seat reservation is implemented for the outbound flight in the reservation flow for clarity; you can expand it to handle return flight similarly.

## Project layout
```
airline_flask/
  app.py
  config.py
  requirements.txt
  templates/
  static/
  instance/airline.db
  seed/schema.sql
  seed/seed.sql
  README.md
```
# Airline_Flask
