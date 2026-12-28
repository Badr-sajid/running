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

En production, l'application tourne sur un VPS joignable par Tailscale seulement. Sa mise en place est décrite dans [`docs/procedures/mise-en-place-du-vps.md`](docs/procedures/mise-en-place-du-vps.md), et chaque version s'y déploie avec `DEPLOY_HOST=running-vps deploy/deploy.sh X.Y.Z`.

## Développer

L'API a besoin de la base `app`. Lance Postgres et les migrations de la stack, avec Postgres ouvert sur la boucle locale (`127.0.0.1:5433`) :

```bash
docker compose -f deploy/compose.yaml -f deploy/compose.dev.yaml up -d --wait migrate
```

Ajoute ensuite dans `backend/.env` (ignoré par git) les variables `DATABASE_HOST=127.0.0.1`, `DATABASE_PORT=5433`, `DATABASE_NAME=app`, `DATABASE_USER=app_rw`, et `DATABASE_PASSWORD` avec la valeur de `APP_DB_PASSWORD` de `deploy/.env`.

Puis, dans deux terminaux, depuis la racine du dépôt :

```bash
cd backend
uv run --env-file .env uvicorn running.bootstrap.api:app --reload --root-path /api
```

```bash
cd frontend
pnpm dev
```

Le front est alors sur <http://localhost:5173> ; Vite transmet `/api` au backend, et la doc de l'API est sur <http://localhost:5173/api/docs>.

L'import de l'historique et les synchros tournent dans le `worker` (Procrastinate), le seul à écrire dans le lake. Comme tout ce qui touche au lake, il tourne dans un conteneur, et l'API du conteneur lit `gold` dans le même volume. Pour suivre un import de bout en bout, lance plutôt toute la stack, avec la clé intervals.icu dans `deploy/.env` (`INTERVALS_API_KEY`, celle du **compte de test** tant que l'app n'est pas sur le VPS) :

```bash
docker compose -f deploy/compose.yaml -f deploy/compose.dev.yaml up -d --build --wait
docker compose -f deploy/compose.yaml logs -f worker
```

L'app est alors sur <http://127.0.0.1:8080>. L'API et le worker ne font que lire intervals.icu.

Les tests des dépôts Postgres et de la file de jobs, exclus de `pytest` par défaut, tournent sur cette même base. Ils vident les tables de l'app puis les remettent en état :

```bash
cd backend && uv run --env-file .env pytest -m integration
```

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

Les modèles dbt ont leurs tests dans `backend/tests/lake/`, lancés par `pytest` : un DuckLake local (catalogue fichier, cible dbt `test`), des Courses synthétiques aux temps connus, deux builds pour vérifier l'incrémental. `silver_best_effort` est incrémental : un build ne calcule que les streams reçus depuis le précédent. Après un changement de son calcul, reconstruis-le en entier dans le worker :

```bash
docker compose -f deploy/compose.yaml exec worker /app/.venv/bin/dbt build --full-refresh --select silver_best_effort+ --project-dir /app/dbt --profiles-dir /app/dbt
```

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
