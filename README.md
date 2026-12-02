# CRM Pro — Production Customer Relationship Management Platform

A production-ready, full-stack Customer Relationship Management (CRM) web application built with **Flask**, **MySQL 8**, **Redis**, **Socket.IO**, **APScheduler**, **Marshmallow**, and custom **Data Structures & Algorithms (DSA)** implemented from scratch.

---

## 1. Overview

CRM Pro provides end-to-end sales pipeline management with strict Role-Based Access Control (RBAC) across **Admin**, **Manager**, and **Executive** roles, real-time WebSocket notifications, scheduled task reminders, custom DSA-backed search/sorting/undo/leaderboard engines, CSV/Excel reporting, and full audit logging.

---

## 2. Architecture Diagram

```mermaid
flowchart LR
    Client["Browser / API Client (HTML5, Vanilla ES Modules, Chart.js, Socket.IO)"]
    Nginx["Nginx Reverse Proxy (Gzip, Static Cache, Rate Limit, WebSocket Upgrade)"]
    Gunicorn["Gunicorn + Eventlet Workers (Flask App Factory + Flask-SocketIO)"]
    APScheduler["APScheduler (Min-Heap Task Reminder Job)"]
    MySQL[("MySQL 8 (SQLAlchemy + Alembic Migrations)")]
    Redis[("Redis (Socket.IO Queue, Limiter Storage, Session Cache)")]

    Client -->|HTTP / HTTPS / WS| Nginx
    Nginx -->|Proxy + /socket.io| Gunicorn
    Gunicorn --> MySQL
    Gunicorn --> Redis
    APScheduler --> MySQL
    APScheduler --> Redis
```

```
+----------------+     +------------------+     +-------------------------+
| Browser / REST | --> | Nginx (80 / 443) | --> | Gunicorn (Eventlet x N) |
+----------------+     +------------------+     +------------+------------+
                                                             |
                                        +--------------------+--------------------+
                                        |                                         |
                                        v                                         v
                              +-------------------+                    +--------------------+
                              | MySQL 8 (Volume)  |                    | Redis 7 (Queue/RL) |
                              +-------------------+                    +--------------------+
```

---

## 3. Core Features

- **Authentication & RBAC**: Admin, Manager, and Executive roles; Admin-created accounts; bcrypt password hashing; account lockout after repeated failed logins; forgot/reset password via timed signed email tokens; `@roles_required` / `@admin_required` decorators + resource-level ownership enforcement.
- **Customer Management**: Full CRUD, soft delete & restore, multi-field search, filters (`city`, `company`, `owner`), sorting, server-side pagination, duplicate detection on email & normalized phone, CSV import and export.
- **Lead Pipeline & Kanban**: Validated state machine (`New -> Contacted -> Qualified -> Proposal -> Won/Lost`) with vanilla JS drag-and-drop Kanban board updating stages over `/api/v1/leads/<id>/stage`.
- **Deals & Activities**: Deal value, currency, expected close date, probability, status (`Open`, `Won`, `Lost`), plus per-customer chronological interaction timeline (`call`, `meeting`, `email`, `note`).
- **Tasks & Reminders**: Priority and due-date tracking; Executives see their own tasks, Managers see their team's tasks, Admins see all.
- **Role-Aware Dashboard**: Total customers, Leads funnel chart, Monthly won revenue line chart, Top Performers bar chart, and Tasks due today.
- **Real-Time Notifications**: Authenticated Socket.IO connections with per-user rooms (`user_<id>`), persistent DB notifications, live toast alerts, unread bell counter, and mark-as-read actions on lead assignment, deal won, and due task reminders.
- **Audit Log & Reports**: Admin-only audit trail recording before/after JSON snapshots and IP addresses; CSV and Excel (`.xlsx` via `openpyxl`) exports for customers, deals, and activities.
- **OpenAPI / Swagger Documentation**: Interactive API documentation at `/api/docs` and OpenAPI 3.0 spec at `/api/openapi.json`.

---

## 4. DSA Usage Table (`app/dsa/`)

| Data Structure / Algorithm | CRM Feature | Time Complexity | Space Complexity | Source |
| :--- | :--- | :--- | :--- | :--- |
| **Trie (`CustomerTrie`)** | Customer-name autocomplete (`/api/customers/autocomplete?q=`), updated on create/update/delete/restore | `O(L)` insert/remove, `O(P + M)` prefix search | `O(N * L)` | [app/dsa/trie.py](app/dsa/trie.py) |
| **Min-Heap Priority Queue** | Task reminder scheduler ordered by `(due_date, priority, id)` popped by APScheduler | `O(log N)` push/pop, `O(1)` peek, `O(N)` heapify | `O(N)` | [app/dsa/min_heap.py](app/dsa/min_heap.py) |
| **LRU Cache (Dict + Doubly Linked List)** | Caches recently viewed customer records (`/api/v1/customers/<id>`, `/recent`) | `O(1)` get, put, invalidate | `O(C)` | [app/dsa/lru_cache.py](app/dsa/lru_cache.py) |
| **Merge Sort & 3-Way Quick Sort** | Custom deal list sorting (`/api/v1/deals/sorted?algo=merge\|quick`), benchmarked against `sorted()` | `O(N log N)` worst (Merge) / expected (Quick) | `O(N)` / `O(log N)` stack | [app/dsa/sorting.py](app/dsa/sorting.py) |
| **Binary Search & Range Search** | Exact deal value lookup (`/api/v1/deals/lookup?value=`) and value range filtering | `O(log N)` exact, `O(log N + M)` range | `O(1)` / `O(M)` | [app/dsa/binary_search.py](app/dsa/binary_search.py) |
| **Top-K Heap (`TopKHeap`)** | Salesperson revenue leaderboard (`/api/v1/deals/leaderboard?k=`) & Dashboard chart | `O(N log K)` build, `O(K log K)` extract | `O(K)` | [app/dsa/top_k_heap.py](app/dsa/top_k_heap.py) |
| **Stack (`UndoStack`)** | Per-user undo of last customer soft-delete or lead stage transition (`POST /api/v1/undo`) | `O(1)` push/pop/peek | `O(D)` | [app/dsa/undo_stack.py](app/dsa/undo_stack.py) |
| **Hash Set (`HashSet`)** | Fast O(1) duplicate email/phone detection during customer creation and CSV import | `O(1)` avg add/contains/remove | `O(N)` | [app/dsa/hash_set.py](app/dsa/hash_set.py) |

---

## 5. Setup (Local & Docker)

### Option A: Docker Compose (Recommended)

1. Copy `.env.example` to `.env` and update secrets (`SECRET_KEY`, `SECURITY_PASSWORD_SALT`, database passwords, `ADMIN_EMAIL`, `ADMIN_PASSWORD`):
   ```bash
   cp .env.example .env
   ```
2. Build and start MySQL 8, Redis, Flask/Gunicorn, and Nginx:
   ```bash
   docker compose up --build -d
   ```
3. Optionally seed demo customers, leads, deals, activities, and tasks:
   ```bash
   docker compose exec app flask seed --demo
   ```
4. Open `http://localhost` in your browser and sign in with `ADMIN_EMAIL` / `ADMIN_PASSWORD`.

### Option B: Local Development (Python 3.12+)

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
# Update DATABASE_URL in .env (or use sqlite:///crm_dev.db for quick local runs)
flask db upgrade
flask seed --demo
python wsgi.py
```

### Option C: Zero-Server Static Deployment (GitHub + Vercel / GitHub Pages)

The `public/` folder contains a 100% client-side browser edition (`public/index.html`, `public/css/main.css`, `public/js/app.js`, `public/js/theme.js`) backed by `localStorage`, and [vercel.json](vercel.json) configures Vercel to serve `public/` directly with **no backend server or database required**:

1. Push this repository to GitHub:
   ```bash
   git init
   git add .
   git commit -m "feat: CRM Pro full-stack + static Vercel edition"
   git push -u origin main
   ```
2. Import the repository in **Vercel** and click **Deploy** (it automatically reads `vercel.json` and serves `public/index.html`).
3. Or enable **GitHub Pages** pointing to the `public/` directory (or open `public/index.html` directly in your browser).

---

## 6. Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `FLASK_ENV` | `development` | `development`, `testing`, or `production` |
| `SECRET_KEY` | *(required in prod)* | Flask session & token signing secret |
| `SECURITY_PASSWORD_SALT` | *(required in prod)* | Salt for password reset tokens |
| `DATABASE_URL` | `sqlite:///crm_dev.db` | SQLAlchemy URI (MySQL 8: `mysql+pymysql://...`) |
| `REDIS_URL` | `""` | Redis URL for healthchecks and caching |
| `RATELIMIT_STORAGE_URI` | `memory://` | Redis URI for Flask-Limiter (`redis://redis:6379/1`) |
| `SOCKETIO_MESSAGE_QUEUE` | `None` | Redis URI required for multi-worker Socket.IO |
| `MAIL_SERVER` / `MAIL_PORT` | `localhost` / `587` | SMTP server for password reset emails |
| `MAIL_USERNAME` / `MAIL_PASSWORD` | `""` | SMTP authentication credentials |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` / `ADMIN_NAME` | `admin@crm.local` | Initial Admin user seeded via `flask seed` |
| `SESSION_COOKIE_SECURE` | `false` (`true` in prod) | Enforce HTTPS-only session cookies |
| `MAX_FAILED_LOGINS` / `LOCKOUT_MINUTES` | `5` / `15` | Failed-login account lockout policy |
| `LOG_LEVEL` / `LOG_DIR` | `INFO` / `logs` | JSON rotating log configuration |

---

## 7. API Overview

All REST endpoints are mounted under `/api/v1` and return a uniform envelope:

```json
{
  "success": true,
  "data": {},
  "error": null,
  "meta": { "page": 1, "per_page": 20, "total": 42, "pages": 3 }
}
```

Key endpoints:
- `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`, `POST /api/v1/auth/change-password`, `POST /api/v1/auth/forgot-password`, `POST /api/v1/auth/reset-password`
- `GET/POST /api/v1/users`, `PATCH /api/v1/users/<id>` (Admin only)
- `GET/POST /api/v1/customers`, `GET/PATCH/DELETE /api/v1/customers/<id>`, `POST /api/v1/customers/<id>/restore`, `GET /api/v1/customers/export`, `POST /api/v1/customers/import`, `GET /api/customers/autocomplete?q=`, `GET /api/v1/customers/recent`
- `GET/POST /api/v1/leads`, `PATCH /api/v1/leads/<id>/stage`, `GET/PATCH/DELETE /api/v1/leads/<id>`
- `GET/POST /api/v1/deals`, `GET /api/v1/deals/sorted`, `GET /api/v1/deals/lookup`, `GET /api/v1/deals/leaderboard`
- `GET/POST /api/v1/activities`, `GET/POST /api/v1/tasks`, `PATCH/DELETE /api/v1/tasks/<id>`
- `GET /api/v1/dashboard`, `GET /api/v1/notifications`, `PATCH /api/v1/notifications/<id>/read`
- `GET /api/v1/reports/<customers|deals|activities>?format=csv|xlsx`
- `GET /api/v1/audit` (Admin only), `POST /api/v1/undo`
- `GET /api/docs` (Swagger UI), `GET /health`, `GET /ready`

---

## 8. Testing & Code Quality

Run the full test suite with coverage enforcement (minimum 80%):

```bash
pytest --cov=app --cov-report=term-missing --cov-fail-under=80
```

Run linters and formatters:

```bash
make lint
# or:
flake8 app tests config.py wsgi.py seed.py
black --check app tests config.py wsgi.py seed.py
isort --check-only app tests config.py wsgi.py seed.py
```

---

## 9. Deployment Guide

### Ubuntu VPS (Docker + Nginx + Certbot HTTPS)

1. Provision an Ubuntu 24.04 VPS with Docker Engine and Docker Compose plugin installed.
2. Clone the repository and configure `.env` (`FLASK_ENV=production`, strong `SECRET_KEY`, `SESSION_COOKIE_SECURE=true`, MySQL & Redis URLs).
3. Start the stack:
   ```bash
   docker compose up --build -d
   ```
4. For HTTPS with Let's Encrypt, install Certbot on the host (or use a certbot container), obtain certificates for your domain (`certbot certonly --webroot -w /var/www/certbot -d crm.yourdomain.com`), mount `/etc/letsencrypt` into the Nginx service, and enable the port `443` SSL server block in [docker/nginx.conf](docker/nginx.conf).

### Render / Railway

1. Provision managed **MySQL 8** and **Redis** services.
2. Connect the repository as a Docker Web Service (or Python service using `gunicorn -c docker/gunicorn.conf.py wsgi:app`).
3. Set `FLASK_ENV=production`, `DATABASE_URL` (`mysql+pymysql://...`), `REDIS_URL`, `RATELIMIT_STORAGE_URI`, `SOCKETIO_MESSAGE_QUEUE`, `SECRET_KEY`, `SECURITY_PASSWORD_SALT`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and `RUN_SEED=true` (for first boot).
4. Set Health Check Path to `/health`.

---

## 10. Security Notes

- **Zero hardcoded secrets**: all secrets and credentials load from environment variables.
- **CSRF & Cookies**: Flask-WTF `CSRFProtect` secures all forms and `fetch` calls via `X-CSRFToken`; cookies enforce `HttpOnly` and `SameSite=Lax` (`Secure=True` in production).
- **CSP & Headers**: Strict Content-Security-Policy with zero inline scripts in application templates, `X-Frame-Options: SAMEORIGIN`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, and `Strict-Transport-Security`.
- **Rate Limiting & Lockout**: Redis-backed `Flask-Limiter` + Nginx `limit_req` zones + 5-attempt account lockout.
- **Data Isolation**: Every query and single-resource endpoint validates user role and ownership so Executives cannot access other users' records.

---

## 11. Screenshots

- **Dashboard**: `docs/screenshots/dashboard.png` *(Add screenshot after deployment)*
- **Lead Kanban Board**: `docs/screenshots/kanban.png` *(Add screenshot after deployment)*
- **Customer Directory & Autocomplete**: `docs/screenshots/customers.png` *(Add screenshot after deployment)*
- **Swagger API Docs (`/api/docs`)**: `docs/screenshots/swagger.png` *(Add screenshot after deployment)*
