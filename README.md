# Bookmarks API Project

## Introduction

The Bookmarks API is a small but complete backend service that lets users save, tag, search, and manage web bookmarks.
The project defines the models and generates initial migrations. It also exposes API endpoints for User, Bookmarks and Tags to be used along with user registration and login endpoints. All endpoints require a valid JWT token. The Bookmarks endpoint contain full CRUD capability. Test functions are included to test the various capabilities, conforming to OpenAPI 3.0 specification schemas.

---

# Project Structure
``` bash
bookmarks_api/  
├─ bookmarks/
    └── migrations/
    └── tests/
├─ config/
├─ .env.template
├─ docker-compose.yml
├─ manage.py
├─ README.md
└─ requirements.txt
```

---

# Requirements
1. Python3.10+
1. Docker and Docker Compose

---

# Setup
1. `python3 -m venv .venv` - Creating virtual environment and isolating app so that packages are not installed on host machine
1. `source .venv/bin/activate` - Activating the created virtual environment
1. `pip3 install -r requirements.txt` - Installing required modules in our virtual environment
1. `cp .env.template .env` - Copy the template environment variables to its actual untracked .env file
1. `docker compose up -d` - Isolating DB so we do not modify host machine

---

# Database Migrations & Admin User Setup
1. `python manage.py makemigrations & python manage.py migrate` - Create and apply migrations
1. `docker compose exec db psql -U postgres -d bookmarks_db -c "\dt"` - Check to see if migrations have completed successfully. Should see quite a few tables
1. `python manage.py createsuperuser` - Create an admin user
1. `python manage.py runserver` - Run the development server
1. Navigate to [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/) to access the admin panel

---

# Running the tests
1. `python manage.py test bookmarks.tests.test_full_validation_w_openapi`

---

# Closing Environment
1. `docker compose down` - Stops and removes the database container
1. `deactivate` - Exits the active virtual environment
1. To completely reset the database within Docker - `docker compose down -v`