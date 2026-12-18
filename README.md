# running

Application personnelle d'entraînement à la course à pied : une PWA React servie par un backend FastAPI, accessible depuis l'iPhone par Tailscale.

## Prérequis

- [uv](https://docs.astral.sh/uv/) pour le backend Python
- Node 26 (via [fnm](https://github.com/Schniz/fnm), qui lit `.node-version`) et pnpm 12 pour le front
- Docker (OrbStack sur le Mac)
- Tailscale, sur le Mac et sur l'iPhone

## Lancer l'application

```bash
cp deploy/.env.example deploy/.env   # puis y choisir un mot de passe, avant le premier lancement
docker compose -f deploy/compose.yaml up --build -d
```

L'application répond sur <http://127.0.0.1:8080>. Pour l'ouvrir depuis l'iPhone :

```bash
tailscale serve --bg 8080
```

Les conteneurs redémarrent seuls avec Docker. Ne jamais utiliser `tailscale funnel`, qui publierait l'application sur Internet.

## Développer

Dans deux terminaux, depuis la racine du dépôt :

```bash
cd backend
uv run uvicorn running.api.main:app --reload --root-path /api
```

```bash
cd frontend
pnpm dev
```

Le front est alors sur <http://localhost:5173> ; Vite transmet `/api` au backend, et la doc de l'API est sur <http://localhost:5173/api/docs>.

## Après un changement de l'API

```bash
cd backend
uv run python tools/export_openapi.py > ../frontend/openapi.json
cd ../frontend
pnpm generate:api
```

Le contrat `frontend/openapi.json` et le client `frontend/src/api/` sont commités ; la CI échoue s'ils ne sont plus à jour.

## Vérifier comme la CI

Backend, depuis `backend/` :

```bash
uv run ruff check
uv run lint-imports
uv run pytest
uv run python tools/export_openapi.py > ../frontend/openapi.json
git status --porcelain ../frontend/openapi.json   # doit être vide
```

Front, depuis `frontend/` :

```bash
pnpm generate:api
git status --porcelain src/api   # doit être vide
pnpm lint
pnpm test
pnpm build
```

La CI démarre aussi la stack Docker Compose et vérifie que `/api/health` répond à travers Caddy.

## Décisions

Les choix d'architecture sont dans `_bmad-output/planning-artifacts/architecture/` et les décisions ponctuelles dans [`docs/decisions/`](docs/decisions/).
