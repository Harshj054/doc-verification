# Convenience targets. On Windows without `make`, run the commands directly —
# each one is a single line.

.PHONY: up down reset backend frontend smoke test logs ps

up:            ## start postgres, ipfs and both stubs
	docker compose up -d

down:          ## stop everything (keeps volumes)
	docker compose down

nuke:          ## stop everything and delete data volumes
	docker compose down -v

reset:         ## drop, recreate and reseed the database
	cd backend && python -m app.initdb --reset

backend:       ## run the API with auto-reload
	cd backend && python -m uvicorn app.main:app --reload --port 8000

frontend:      ## run the Vite dev server
	cd frontend && npm run dev

smoke:         ## end-to-end check of the golden path
	python scripts/smoke_test.py

test:          ## unit tests (canonical hashing)
	cd backend && python -m pytest -q

ps:
	docker compose ps

logs:
	docker compose logs -f --tail=50
