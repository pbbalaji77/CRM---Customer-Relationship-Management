.PHONY: install run test lint format migrate seed docker-up docker-down

PYTHON ?= python
FLASK_APP ?= wsgi.py

install:
	$(PYTHON) -m pip install -r requirements-dev.txt

run:
	$(PYTHON) wsgi.py

test:
	pytest --cov=app --cov-report=term-missing

lint:
	flake8 app tests config.py wsgi.py seed.py
	black --check app tests config.py wsgi.py seed.py
	isort --check-only app tests config.py wsgi.py seed.py

format:
	isort app tests config.py wsgi.py seed.py
	black app tests config.py wsgi.py seed.py

migrate:
	flask db upgrade

seed:
	flask seed --demo

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
