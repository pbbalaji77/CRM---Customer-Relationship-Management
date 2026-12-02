# CRM Pro – Customer Relationship Management System

A full-stack Customer Relationship Management (CRM) web application built with **Python, Flask, MySQL, Redis, JavaScript and REST APIs**. Designed to help businesses manage customers, leads, deals, sales activities and team performance through a centralized platform.

![Python](https://img.shields.io/badge/Python-3.12+-blue?logo=python)
![Flask](https://img.shields.io/badge/Flask-Web%20Framework-black?logo=flask)
![MySQL](https://img.shields.io/badge/MySQL-8.0-orange?logo=mysql)
![Redis](https://img.shields.io/badge/Redis-Cache-red?logo=redis)
![JavaScript](https://img.shields.io/badge/JavaScript-ES6+-yellow?logo=javascript)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Overview

CRM Pro provides a centralized platform for managing customer relationships and sales operations. It includes role-based access, customer and lead management, deal tracking, task reminders, real-time notifications, reporting and REST API documentation.

The project also demonstrates practical implementation of data structures and algorithms to solve application-level problems such as searching, sorting, caching and task prioritization.

## Key Features

- **User Authentication & Role-Based Access:** Admin, Manager and Executive roles with controlled permissions.
- **Customer Management:** Create, view, update, search, filter, import and export customer records.
- **Lead Management:** Track leads through a sales pipeline with a Kanban board.
- **Deal Management:** Manage deal values, expected closing dates and sales status.
- **Tasks & Reminders:** Organize activities, priorities and due dates.
- **Dashboard & Analytics:** View customer statistics, sales performance and lead conversion information.
- **Real-Time Notifications:** Receive updates through Socket.IO.
- **Reports & Exports:** Export customer, deal and activity reports in CSV and Excel formats.
- **Audit Logging:** Track important application activities.
- **REST API Documentation:** Explore API endpoints using Swagger UI.

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, Flask |
| Frontend | HTML5, CSS3, JavaScript |
| Database | MySQL 8, SQLAlchemy |
| Caching & Messaging | Redis |
| Real-Time Communication | Flask-SocketIO |
| API | REST API, Marshmallow, OpenAPI |
| Database Migrations | Alembic |
| Background Tasks | APScheduler |
| Server | Gunicorn, Nginx |
| Testing | Pytest |
| Deployment | Docker, Docker Compose |

## Data Structures & Algorithms

The project uses custom data structures and algorithms for selected CRM operations.

| Data Structure / Algorithm | Application |
|---|---|
| Trie | Customer name autocomplete |
| Min-Heap | Task reminder prioritization |
| LRU Cache | Recently viewed customer records |
| Merge Sort & Quick Sort | Deal sorting |
| Binary Search | Deal value lookup |
| Top-K Heap | Sales performance leaderboard |
| Stack | Undo selected operations |
| Hash Set | Duplicate customer detection |

## Project Structure

```text
CRM/
├── app/
│   ├── routes/
│   ├── models/
│   ├── services/
│   ├── dsa/
│   └── templates/
├── docker/
├── migrations/
├── public/
├── tests/
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── requirements-dev.txt
├── config.py
├── seed.py
└── wsgi.py
```

## Getting Started

### Prerequisites

- Python 3.12 or later
- Git
- Docker Desktop (recommended for the complete application)
- MySQL 8 and Redis if running the services locally

### 1. Clone the repository

```bash
git clone https://github.com/pbbalaji77/CRM---Customer-Relationship-Management.git
cd CRM---Customer-Relationship-Management
```

### 2. Create a virtual environment

**Windows (Command Prompt):**

```cmd
python -m venv .venv
.venv\Scripts\activate
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements-dev.txt
```

### 4. Configure environment variables

Copy the example environment file:

**Windows CMD:**

```cmd
copy .env.example .env
```

**macOS / Linux:**

```bash
cp .env.example .env
```

Update `.env` with your local database connection, secret keys and other required configuration. Never commit real credentials.

### 5. Run database migrations

```bash
flask db upgrade
```

### 6. Start the application

```bash
python wsgi.py
```

Follow the application's configured local address in your terminal.

> For the complete MySQL and Redis setup, Docker Compose is the recommended option. See the project's Docker configuration before starting the services.

## Docker Setup

Make sure Docker Desktop is running, then configure your `.env` file using `.env.example`.

```bash
docker compose up --build -d
```

To stop the services:

```bash
docker compose down
```

## API Documentation

The application provides REST API endpoints for authentication, customers, leads, deals, tasks, reports and notifications.

| Resource | Endpoint |
|---|---|
| API documentation | `/api/docs` |
| OpenAPI specification | `/api/openapi.json` |
| Health check | `/health` |
| API version | `/api/v1` |

Open the API documentation endpoint after starting the application to explore the available operations.

## Testing

Run the test suite:

```bash
pytest
```

Run tests with coverage:

```bash
pytest --cov=app --cov-report=term-missing --cov-fail-under=80
```

Run code quality checks:

```bash
make lint
```

## Screenshots

Add actual screenshots of your application in `docs/screenshots/` and display them here.

Suggested screenshots:

- Dashboard and analytics
- Customer management page
- Lead Kanban board
- Deal management page
- Tasks and reminders
- API documentation

## Future Enhancements

- Enhanced dashboard analytics and visualizations
- Additional CRM integrations
- Improved automated testing
- More reporting and business intelligence features
- Further deployment and performance improvements

## Learning Outcomes

Through this project, I gained practical experience in:

- Full-stack web application development using Python and Flask
- REST API development and database integration
- Relational database design and migrations
- Authentication and role-based access control
- Implementing data structures and algorithms in a real application
- Docker-based development workflows
- Testing, debugging and Git-based version control

## Author

**P B Balaji**

Software Developer | Python Full Stack Development

- GitHub: https://github.com/pbbalaji77
- LinkedIn: https://linkedin.com/in/pbalaji-ai

---

If you find this project useful, consider giving the repository a ⭐.

**Thank you for visiting CRM Pro!**
