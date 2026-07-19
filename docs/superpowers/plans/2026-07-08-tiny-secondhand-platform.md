# Tiny Second-hand Platform Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a small Django-based second-hand shopping platform with authentication, product management, favorites, secure image upload, tests, and README instructions.

**Architecture:** The application uses Django's MTV structure with server-rendered templates. `accounts` handles registration and authentication, while `products` handles products, categories, favorites, search, status changes, ownership checks, and image upload validation.

**Tech Stack:** Python 3.12, Django, SQLite, Pillow for image validation, Django test framework.

## Global Constraints

- Use Django server-rendered templates rather than a separate frontend framework.
- Use Django's built-in user model, password hashing, session authentication, CSRF middleware, template escaping, and ORM.
- Store favorite relationships in a `Favorite` table managed inside the `products` app.
- Product image upload is required and must validate extension, MIME/content type, and file size.
- Keep the app easy to run locally and document setup in `README.md`.

---

## File Structure

- Create: `requirements.txt` - Python package list.
- Create: `.gitignore` - Generated local files to exclude.
- Create: `manage.py` - Django command entry point.
- Create: `tiny_market/settings.py` - Project configuration, installed apps, media/static paths, security defaults.
- Create: `tiny_market/urls.py` - Root URL routes.
- Create: `tiny_market/wsgi.py` and `tiny_market/asgi.py` - Django server entry points.
- Create: `accounts/forms.py` - Registration form.
- Create: `accounts/views.py` - Registration view.
- Create: `accounts/urls.py` - Account routes.
- Create: `products/models.py` - Category, Product, Favorite models and validation.
- Create: `products/forms.py` - Product form with image validation.
- Create: `products/views.py` - List, detail, create, update, delete, favorite, status, and my page views.
- Create: `products/urls.py` - Product routes.
- Create: `templates/` files - Shared layout and page templates.
- Create: `products/tests.py` and `accounts/tests.py` - Behavior and security tests.
- Modify: `README.md` - Setup and run instructions.

## Task 1: Project Scaffold and Smoke Test

**Files:**
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: Django project/app files
- Test: `python manage.py test`

**Interfaces:**
- Produces: importable Django project named `tiny_market`, apps named `accounts` and `products`.

- [ ] **Step 1: Create virtual environment and install dependencies**

Run: `python3 -m venv .venv`

Run: `.venv/bin/python -m pip install django pillow`

- [ ] **Step 2: Freeze dependencies**

Run: `.venv/bin/python -m pip freeze > requirements.txt`

- [ ] **Step 3: Create Django project and apps**

Run: `.venv/bin/python -m django startproject tiny_market .`

Run: `.venv/bin/python manage.py startapp accounts`

Run: `.venv/bin/python manage.py startapp products`

- [ ] **Step 4: Configure settings and URLs**

Add `accounts` and `products` to `INSTALLED_APPS`, configure templates, media, static files, login redirects, and root URL includes.

- [ ] **Step 5: Verify scaffold**

Run: `.venv/bin/python manage.py test`

Expected: `Ran 0 tests` with `OK`.

## Task 2: Accounts

**Files:**
- Create: `accounts/forms.py`
- Modify: `accounts/views.py`
- Create: `accounts/urls.py`
- Create: `templates/accounts/signup.html`
- Test: `accounts/tests.py`

**Interfaces:**
- Produces: `signup` route at `/accounts/signup/`.
- Consumes: Django built-in login/logout views.

- [ ] **Step 1: Write failing registration tests**

Test that a user can register, the password is hashed, and duplicate usernames are rejected.

- [ ] **Step 2: Run tests to verify RED**

Run: `.venv/bin/python manage.py test accounts`

Expected: failures because signup form and route do not exist yet.

- [ ] **Step 3: Implement registration**

Use `UserCreationForm`, save through Django's user APIs, and redirect to login after signup.

- [ ] **Step 4: Run tests to verify GREEN**

Run: `.venv/bin/python manage.py test accounts`

Expected: all account tests pass.

## Task 3: Product Domain and Image Validation

**Files:**
- Modify: `products/models.py`
- Create: `products/forms.py`
- Test: `products/tests.py`

**Interfaces:**
- Produces: `Category`, `Product`, and `Favorite` models.
- Produces: `ProductForm` validating title, description, price, category, status, required image, extension, content type, and size.

- [ ] **Step 1: Write failing model and form tests**

Test product creation, non-negative price validation, required image validation, invalid extension rejection, and duplicate favorite prevention.

- [ ] **Step 2: Run tests to verify RED**

Run: `.venv/bin/python manage.py test products`

Expected: failures because models/forms are not implemented.

- [ ] **Step 3: Implement models and form validation**

Define product status choices, foreign keys, timestamps, unique favorite constraint, and image validation.

- [ ] **Step 4: Run migrations and tests**

Run: `.venv/bin/python manage.py makemigrations`

Run: `.venv/bin/python manage.py migrate`

Run: `.venv/bin/python manage.py test products`

Expected: product tests pass.

## Task 4: Product Views, Ownership, Search, and Favorites

**Files:**
- Modify: `products/views.py`
- Create: `products/urls.py`
- Create: `templates/products/*.html`
- Test: `products/tests.py`

**Interfaces:**
- Produces: product list, detail, create, update, delete, favorite toggle, status update, and my page routes.
- Consumes: `Product`, `Category`, `Favorite`, `ProductForm`.

- [ ] **Step 1: Write failing view/security tests**

Test login-required create/favorite/my page, owner-only update/delete/status change, search by keyword, and 403 for non-owner modification.

- [ ] **Step 2: Run tests to verify RED**

Run: `.venv/bin/python manage.py test products`

Expected: failures because routes/views/templates are incomplete.

- [ ] **Step 3: Implement views and templates**

Use Django generic or function-based views with `login_required`, `get_object_or_404`, ORM filters, POST-only state changes, and owner checks.

- [ ] **Step 4: Run tests to verify GREEN**

Run: `.venv/bin/python manage.py test products`

Expected: all product tests pass.

## Task 5: Documentation and Final Verification

**Files:**
- Modify: `README.md`

**Interfaces:**
- Produces: setup, migration, run, test, and admin instructions.

- [ ] **Step 1: Update README**

Document Python version, virtual environment setup, dependency install, migrations, server run command, test command, and feature list.

- [ ] **Step 2: Run full verification**

Run: `.venv/bin/python manage.py test`

Expected: all tests pass.

- [ ] **Step 3: Run Django checks**

Run: `.venv/bin/python manage.py check`

Expected: `System check identified no issues`.

## Self-Review

- Spec coverage: authentication, products, favorites, image validation, ownership checks, search, README, and tests are covered.
- Placeholder scan: no TODO or TBD items remain in the plan.
- Type consistency: model and form names are consistent across tasks.
