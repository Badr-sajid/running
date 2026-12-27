# running

Application personnelle d'entraînement à la course à pied : une PWA React servie par un backend FastAPI, accessible depuis l'iPhone par Tailscale.

## Prérequis

- [uv](https://docs.astral.sh/uv/) pour le backend Python
- Node 26 (via [fnm](https://github.com/Schniz/fnm), qui lit `.node-version`) et pnpm 12 pour le front
- Docker (OrbStack sur le Mac)
- Tailscale, sur le Mac et sur l'iPhone

## Lancer l'application

```bash
cp deploy/.env.example deploy/.env   # puis y choisir les quatre mots de passe (openssl rand -hex 24), avant le premier lancement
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

## Publier dans intervals.icu (compte de test)

Jusqu'à l'epic 3, seule la Séance de test est écrite dans intervals.icu, et seulement sur le **compte de test** (AD-19). La clé API de ce compte va dans `backend/.env`, ignoré par git :

```bash
INTERVALS_API_KEY=...
INTERVALS_ATHLETE_ID=0
```

L'outil d'essai, depuis `backend/` :

```bash
uv run python tools/trial_workout.py account                                    # le compte de la clé : id, zones FC, seuil, modèle GAP
uv run python tools/trial_workout.py scenario --athlete i… --day 2027-01-05     # publier, republier, modifier, déplacer, supprimer
uv run python tools/trial_workout.py publish --athlete i… --day 2027-01-05      # la laisser dans le calendrier (--edited : version modifiée)
uv run python tools/trial_workout.py show                                       # la relire telle qu'intervals.icu l'a comprise
uv run python tools/trial_workout.py fit                                        # le fichier FIT que la montre recevra
uv run python tools/trial_workout.py delete --athlete i…
```

Chaque commande qui écrit exige `--athlete` et refuse une clé d'un autre compte.

Relire une Course, sans rien écrire (story 1.6) :

```bash
uv run python tools/inspect_run.py run --day 2027-01-05        # laps face aux Blocs, puis le rapport FC, altitude, GAP, température, charge
uv run python tools/inspect_run.py inventory --since 2025-01-01  # zones FC et Courses structurées passées (AR72)
```

Sur le **vrai compte**, ces deux outils ne tournent que depuis la version déployée sur le VPS (service `intervals-trial`, AD-19) : voir [`docs/procedures/`](docs/procedures/).

Le contrat du calendrier contre le vrai compte de test, exclu de `pytest` par défaut :

```bash
set -a; . ./.env; set +a; uv run pytest -m live
```

La CI ne tourne que sur les réponses enregistrées : **lancer ce contrat réel avant chaque tag**. C'est l'aller-retour réel sur le compte de test demandé par AR42 ; il reste manuel pour ne pas mettre la clé du compte dans les secrets GitHub.

Le format de publication est décrit dans [`docs/decisions/0003-publication-intervals.md`](docs/decisions/0003-publication-intervals.md).

## Le lake (DuckLake et dbt)

Les faits lus dans intervals.icu vivent dans le lake : un catalogue DuckLake dans la base Postgres `lake`, et des fichiers Parquet dans le volume `lakedata` (`/data/lake/` dans les conteneurs). L'ingestion écrit `bronze` ; dbt construit `silver` et `gold` à partir du projet [`data/dbt/`](data/dbt/).

Tout ce qui touche au lake tourne dans un conteneur, sur le Mac comme sur le VPS : DuckLake enregistre le chemin des fichiers à la première écriture et refuse ensuite tout autre chemin.

L'essai de la story 1.4 charge des Courses synthétiques, lance dbt, vérifie les droits et mesure les durées, puis efface ses données :

```bash
docker compose -f deploy/compose.yaml --profile trial run --rm lake-trial
docker compose -f deploy/compose.yaml --profile trial run --rm lake-trial /app/.venv/bin/python tools/trial_sync.py --history 300 --syncs 2   # version courte, celle de la CI
```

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

La CI démarre aussi la stack Docker Compose et vérifie que `/api/health` répond à travers Caddy. Elle vérifie avant que la configuration de prod, utilisée par `deploy/deploy.sh`, se résout. Depuis la racine du dépôt :

```bash
APP_VERSION=0.0.0 POSTGRES_PASSWORD=x docker compose -f deploy/compose.yaml -f deploy/compose.prod.yaml config --quiet
```

## Décisions

Les choix d'architecture sont dans `_bmad-output/planning-artifacts/architecture/` et les décisions ponctuelles dans [`docs/decisions/`](docs/decisions/).
