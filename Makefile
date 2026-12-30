DEV = docker compose -f docker-compose.dev.yml

.PHONY: lint check test dev-up dev-down use-init use-up use-down

lint:
	$(DEV) run --rm --no-deps backend sh -c "ruff check . && ruff format --check ."
	$(DEV) run --rm --no-deps frontend npm run lint

# What lint and the tests do not see: the Markdown renderer, a build that breaks, a missing migration.
check:
	$(DEV) run --rm --no-deps frontend sh -c "npm run check:markdown && npm run build -- --outDir /tmp/dist"
	$(DEV) run --rm backend python backend/manage.py makemigrations --check --dry-run

test:
	$(DEV) run --rm backend pytest

dev-up:
	$(DEV) up -d --build

dev-down:
	$(DEV) down

use-init:
	python scripts/use.py init

use-up:
	python scripts/use.py up

use-down:
	python scripts/use.py down
