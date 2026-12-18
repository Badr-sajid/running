# running

## Prérequis
uv, Node 26 (fnm), pnpm 12, Docker (OrbStack), Tailscale.

## Lancer l'application
cp deploy/.env.example deploy/.env   # puis choisir un mot de passe
docker compose -f deploy/compose.yaml up --build -d
# http://127.0.0.1:8080, ou depuis l'iPhone : tailscale serve --bg 8080

## Développer
cd backend && uv run uvicorn running.api.main:app --reload
cd frontend && pnpm dev

## Vérifier comme la CI
cd backend && uv run ruff check && uv run lint-imports && uv run pytest
cd frontend && pnpm lint && pnpm test && pnpm build