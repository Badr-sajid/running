# 0002 — Assemblage des adaptateurs (composition root)

- Statut : accepté, mis en œuvre par la story 2.1 (2026-12-27) : `running.bootstrap.api:app`, `running.api.app.create_app(Services)`
- Date : 2026-12-18

## Contexte

AD-1 fixe le sens des dépendances : `domain` ← `application` ← `adapters`, `api`, `worker`.
Le contrat import-linter `Hexagonal layers` rend `api`, `worker` et `adapters` indépendants les uns des autres.
AD-1 ne dit pas où un adaptateur concret, par exemple `SystemClock`, est branché sur un port : dès qu'un endpoint aura besoin de l'heure ou d'un dépôt, `api` ne pourra pas l'importer.
Constat D1 de la revue de la story 1.1.

## Options

1. Autoriser `api` et `worker` à importer `adapters` (séparateur `:` au lieu de `|`). Simple, mais `api` peut alors appeler un adaptateur sans passer par un cas d'usage.
2. Ajouter une couche d'assemblage `running.bootstrap`, au-dessus de toutes les autres, seule à connaître à la fois les entrées et les adaptateurs.

## Décision

Option 2.

- `running.api` expose une fabrique, par exemple `create_app(clock: Clock, ...)`, qui ne reçoit que des ports.
- `running.bootstrap` crée les adaptateurs (`SystemClock()`, dépôts, clients) et appelle les fabriques de `api` et de `worker`. C'est la cible d'uvicorn et du worker.
- Le contrat devient : `running.bootstrap` au-dessus de `running.api | running.worker | running.adapters`.
- Les tests appellent directement `create_app` avec de faux adaptateurs, par exemple une horloge fixe.

Raison : la règle stricte reste vérifiée par la CI ; un seul module sait comment l'application est câblée.

## Conséquences

- Rien à coder tant qu'aucun endpoint ni aucune tâche n'utilise d'adaptateur : la couche n'est créée qu'à ce moment-là.
- Ce jour-là, la cible d'uvicorn passe de `running.api.main:app` à `running.bootstrap...` dans le Dockerfile, le README et la commande de développement.
- `backend/tools/export_openapi.py`, qui importe aujourd'hui `running.api.main:app` et sert au contrôle de dérive en CI, devra lui aussi construire l'application par `create_app`, avec de faux adaptateurs si besoin : le schéma ne dépend pas des adaptateurs.
