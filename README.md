# Airbnb Automation

Automate an Airbnb property search with Django and synchronous Playwright. Each check saves its result, page URL, and comment in SQLite.

## Features

- Choose a random destination, select a 10-night stay, and set guest counts.
- Verify search dates and guest totals, then check each listing’s title, price, and image URL.
- Open a random listing in a new tab, capture its title and subtitle, and save unique gallery URLs in one result.
- Capture timestamped screenshots in `screenshots/` and review results in Django Admin.

## Clone the repository

Use Python 3.12, Git, and a desktop session for Chromium. Run these commands on Ubuntu from the same terminal.

```bash
git clone https://github.com/Fail2/airbnb_automation.git
cd airbnb_automation
```

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install --with-deps chromium
python manage.py migrate
python manage.py createsuperuser
```

## Run and review

```bash
python manage.py run_automation
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) to access Django Admin. Sign in with your superuser account. Open **Test results** to search records, filter by status or test case, and open the original page URL.
