---
type: review
lens: tech-currency (fraîcheur et réalité des choix techniques), passe 3
target: ../ARCHITECTURE-SPINE.md (updated 2026-12-13)
previous: review-tech-currency-2026-11-25.md
date: 2026-12-13
---

# Revue « fraîcheur technique » (passe 3) — ARCHITECTURE-SPINE (running)

## Verdict

La Stack reste saine et aucun choix n'est à abandonner en urgence. En revanche, **13 versions sont dépassées, dont 2 pour des raisons de sécurité** (Python et Node.js), et **openapi-typescript n'est plus maintenu depuis le 29/11/2026**, ce qui rend caduque l'entrée « TypeScript 7 » des Deferred.

Réponses aux quatre questions posées :

| Question | Réponse |
| --- | --- |
| duckdb / dbt-duckdb / DuckLake compatibles ? | **Oui sur le papier** : DuckDB 1.5.6 + extension ducklake 1.0 + format 1.0. L'ensemble n'a pas été exécuté : OQ-2 reste nécessaire. |
| Le correctif du bug dbt-duckdb #617 est-il publié ? | **Non.** Il est fusionné sur `main` depuis le 14/11, mais la dernière version reste la 1.11.1 du 26/10. |
| openapi-typescript prend-il en charge TypeScript 7 ? | **Non, et rien n'indique qu'il le fera** : projet en mode maintenance. |
| Procrastinate gère-t-il priorité + `lock` + `queueing_lock` ? | **Oui**, confirmé dans la documentation et le SQL de la 3.12.0. Trois précisions sont à écrire dans AD-6 (F2). |
| `claude-opus-5-5` est-il valide ? | **Oui.** Actif, retrait « pas avant le 22/09/2027 ». |

## Méthode

Sources interrogées directement le 13/12/2026 : PyPI JSON, registre npm, API GitHub, postgresql.org, nodejs.org, python.org, documentation DuckDB, DuckLake et Anthropic, OpenAPI d'intervals.icu, Docker Hub, pages Hetzner et Tailscale. Les versions épinglées des paquets Python et npm, de Caddy et de restic ont aussi été passées dans la base de vulnérabilités OSV : **aucune n'y a d'avis connu**. OSV n'a pas été interrogé pour Python, Node.js, PostgreSQL et Tailscale, vérifiés sur les pages de leurs éditeurs.

Rien n'a été installé ni exécuté. « Compatible » signifie ici : déclaré par les métadonnées, la documentation ou le code source.

## 1. Table Stack

| Composant | Épinglé | Actuel au 13/12 | Action | Remarque |
| --- | --- | --- | --- | --- |
| **Python** | 3.14.10 | **3.14.11** (08/12) | **Changer (sécurité)** | Voir F3. La 3.15.3 existe ; rester en 3.14, testée par toute la chaîne. Image `3.14.11-slim` arm64 disponible. |
| FastAPI | 0.165.0 | 0.168.0 (11/12) | Changer | Ajouts et correctifs seulement, aucune rupture signalée. Exige Starlette ≥ 1.6.0, au-delà des versions touchées par les avis Starlette de 2026. |
| uvicorn | 0.54.0 | 0.56.0 (07/12) | Changer | Abandonne Python 3.10, sans effet ici. |
| pydantic | 2.14.4 | 2.14.4 | Garder | |
| pydantic-settings | 2.16.3 | 2.16.4 (03/12) | Changer | Durcit la lecture de `secrets_dir`. Effet faible : le spine lit des variables d'environnement. |
| SQLAlchemy | 2.1.9 | 2.1.10 (04/12) | Changer | Corrige des régressions de l'ORM. |
| Alembic | 1.20.1 | 1.20.1 | Garder | |
| psycopg | 3.3.9 | 3.3.10 (08/12) | Changer | Corrige l'envoi possible d'une valeur fausse pour un nombre hors limites (implémentation C). |
| Procrastinate | 3.12.0 | 3.12.0 | Garder | CI sur Python 3.14 + PostgreSQL 18, exactement le couple du spine. |
| anthropic | 2.14.0 | 2.20.0 (10/12) | Changer | Les notes lues ne signalent pas de rupture pour l'usage prévu (Messages, sortie structurée). |
| Modèle LLM | claude-opus-5-5 | claude-opus-5-5 | Garder | Voir §2, AD-7. |
| PostgreSQL | 18.7 | 18.7 (19.0 est la majeure courante) | Garder | Dernière mineure de la 18 ; fin de vie 14/11/2030. Image arm64 disponible. |
| DuckDB | 1.5.6 | 2.0.1 (1.5.6 = dernière 1.5) | Garder | Support de la 1.5 jusqu'en mars 2027. Wheel cp314 aarch64 publié. Voir F4. |
| DuckLake (format) | 1.0 | 1.1 (avec DuckDB 2.0) | Garder | Lié à la version de DuckDB. |
| dbt-core | 1.12.7 | 1.12.8 (02/12) | Changer | Correctifs de validation sans effet ici. Ne pas prendre 1.13.0rc1 ni 2.0.0rc15. |
| dbt-duckdb | 1.11.1 | 1.11.1 | Garder | Voir F4. |
| **Node.js** | 26.13.1 | **26.15.0** LTS (09/12) | **Changer (sécurité)** | Voir F3. |
| pnpm | 12.23.0 | 12.29.0 (10/12) | Changer | Plusieurs correctifs de sécurité. **Éviter 12.25.0 et 12.25.1** (GHSA-pr7v-3fmr-r8wp). Ne pas prendre 13.0.0-alpha. |
| TypeScript | 5.9.3 | 7.0.2 (6.0.3 ; 7.1.1-rc) | Garder | Imposé par openapi-typescript (`^5.x`). Voir F1. |
| React | 19.3.1 | 19.3.1 | Garder | |
| Vite | 8.3.8 | 8.4.2 (08/12) | Changer | Accepté par plugin-react (`^8`), vite-plugin-pwa (`^8`) et Vitest (`^8`). |
| @vitejs/plugin-react | 6.3.0 | 6.3.1 (02/12) | Changer | |
| vite-plugin-pwa | 2.0.0 | 2.0.0 | Garder | |
| openapi-typescript | 7.13.0 | 7.13.0 (11/02) | Garder, **sortie à prévoir** | Voir F1. |
| pytest | 9.2.0 | 9.2.0 | Garder | |
| Vitest | 5.1.2 | 5.1.2 | Garder | Accepte Node ≥ 26. |
| Playwright | 1.65.1 | 1.66.0 (10/12) | Changer | |
| Caddy | 2.11.9 | 2.11.9 | Garder | Contient les correctifs de sécurité de la 2.11.8 (04/11). Ne pas descendre en dessous. |
| restic | « au premier build » | 0.20.0 (19/11) | **Écrire 0.20.0** | Seule ligne sans numéro, alors qu'AD-25 exige une version épinglée. |
| Tailscale | offre Personal | Offre gratuite ; client 1.106.5 (11/12) | **Ajouter un minimum** | Voir F3. |
| VPS | type Hetzner CAX11 | 2 vCPU / 4 Go / 40 Go, 6,49 € HT/mois, **« not available »** | **Prévoir un repli** | Voir F5. |

La phrase « Versions vérifiées sur les registres le 25/11/2026 » est à redater au 13/12/2026.

## 2. Décisions

### AD-5 et OQ-1 — Publication intervals.icu

- **Confirmé.** L'OpenAPI dit toujours que `upsert` et la suppression par `external_id` sont réservés aux événements créés par la même application OAuth. OQ-1 reste justifiée.
- **À ajouter : un troisième repli, plus simple.** `POST /athlete/{id}/events/bulk` accepte aussi **`upsertOnUid`**, « Update events with matching uid instead of creating new ones ». Cette description ne mentionne **aucune** condition OAuth. L'UUID stable de la Séance pourrait donc servir d'`uid`. Le paramètre est ignoré si `upsert=true`.
- **Limite.** `bulk-delete` n'accepte que `id` ou `external_id`, pas `uid`. Il faudrait donc garder l'`id` renvoyé à la création pour supprimer.
- **Non vérifié** : le comportement réel avec une clé API. C'est l'objet du spike.

### AD-6 — Procrastinate

Confirmé, avec trois précisions. Voir F2.

### AD-7 — LLM

| Affirmation | État |
| --- | --- |
| `claude-opus-5-5` | Confirmé : modèle actif, sorti le 22/09/2026, 4 $ / 20 $ par MTok. L'identifiant sans date est un instantané figé. |
| `output_config.format` | Confirmé pour ce modèle. |
| Effort toujours explicite | Justifié : le défaut est `medium` sur Opus 5.5, `high` sur la plupart des autres modèles. |
| Refus compté comme une tentative | Cohérent. |

Un point à connaître pour l'adaptateur : depuis la version d'API `2026-10-21`, `temperature`, `top_p` et `top_k` renvoient une erreur 400. Le spine n'en parle pas, donc rien à corriger.

### AD-25 — Opérations

- **Tailscale** : confirmé. L'expiration de clé est désactivée par défaut pour un appareil tagué.
- **Sauvegarde** : confirmé. DuckLake recommande `pg_dump` / `pg_restore` pour un catalogue Postgres.
- **Maintenance DuckLake : incomplet.** « On compacte et on expire les instantanés » ne libère pas le disque. Selon la documentation, l'expiration **ne supprime pas tout de suite les fichiers** : il faut un nettoyage séparé. Sans lui, la règle ne tient pas sa promesse (« un lake qui grossit sans limite »). Voir F4.

### OQ-2, OQ-4, OQ-6 et Deferred

| Entrée | État |
| --- | --- |
| OQ-2 | À jour : « corrigé sur `main` mais pas encore publié » est toujours exact. Compléments en F4. |
| OQ-4 | Les champs `gap`, `gap_model`, `average_weather_temp` et `threshold_pace` existent toujours dans l'OpenAPI. Les valeurs réelles restent à vérifier par le spike. |
| OQ-5 | Aucun choix de version à vérifier. |
| OQ-6 | `Wellness.sleepSecs` existe toujours. Son remplissage par HealthFit reste à vérifier. |
| Deferred DuckDB 2.0 / DuckLake 1.1 | L'échéance de mars 2027 est confirmée. Aucune compatibilité complète n'est déclarée par une version publiée de dbt-duckdb. |
| Deferred TypeScript 7 | **Caduc** : la condition ne se réalisera probablement pas. Voir F1. |

## 3. Constats

### F1 — MAJEUR : openapi-typescript n'est plus maintenu (Stack, AD-18, Deferred)

- **Le fait.** Le README porte depuis le 29/11/2026 : « This project is in maintenance mode and is no longer receiving future updates. Published versions will continue to work indefinitely. » L'avis couvre aussi `openapi-fetch`, qui vit dans le même dépôt.
- **TypeScript 7.** La 7.13.0 exige `typescript ^5.x` et plante avec la 7.0.2 (ticket #2841, ouvert). Les PR #2867 et #2872, qui ajoutent ce support, sont ouvertes et non fusionnées. TypeScript 6 n'est pas pris en charge non plus.
- **Impact.** Aucun blocage aujourd'hui : l'outil ne tourne qu'au développement et en CI, sur un schéma produit par l'app. Le risque est un projet neuf figé sur TypeScript 5.9, sans correctif à venir.
- **Options.**
  - (a) Garder 7.13.0 et TypeScript 5.9.3 en v1, et remplacer la condition du Deferred par « changer de générateur ». C'est le moins coûteux.
  - (b) Choisir tout de suite un générateur maintenu, tant qu'aucun code n'en dépend. Candidats : `orval` 8.53.0 (11/12/2026, sans dépendance déclarée à `typescript`) et `@hey-api/openapi-ts` 0.99.0 (22/06/2026, `typescript >=5.5.3`). **Leur fonctionnement avec TypeScript 7 n'a pas été vérifié.**
- **Recommandation.** Le client n'existe pas encore : un court essai de (b) au début de l'epic front coûte moins cher qu'une migration plus tard. À défaut, (a).

### F2 — MOYEN : Procrastinate convient, mais AD-6 doit préciser trois points

**Confirmé dans la 3.12.0** (documentation et fonction SQL `procrastinate_fetch_job_v2`) :

- `priority`, `lock` et `queueing_lock` sont des paramètres indépendants, réglables **par tâche mise en file** avec `configure(...)` ;
- un nombre plus grand est prioritaire, le défaut est 0, les valeurs négatives sont permises ;
- à verrou égal, la tâche choisie est la plus prioritaire, puis la plus ancienne. Une synchro à 0 passe donc devant un lot d'import à −10, même créé avant ;
- une tâche en cours n'est **jamais interrompue**. La synchro attend donc la fin du lot courant : la durée bornée exigée par AD-6 est bien nécessaire.

**À préciser :**

1. **`queueing_lock` ne couvre que les tâches en attente.** L'index unique porte sur `status = 'todo'`. Si une synchro est **en cours**, un second `POST /sync` en crée une nouvelle. De plus, l'exception `AlreadyEnqueued` ne documente pas de `job_id`. La promesse « renvoie le `job_id` de la synchro en cours ou en attente » doit donc être codée dans l'app : chercher d'abord une synchro `doing` ou `todo`, puis gérer `AlreadyEnqueued` en cas de course.
2. **Une tâche tuée garde le verrou `lake`.** Après un arrêt brutal du worker, elle reste `doing` pour toujours et bloque synchro, import, sauvegarde et maintenance. La documentation fournit une tâche périodique `retry_stalled_jobs` à ajouter soi-même. Elle ne doit **pas** prendre le verrou `lake`. Sans elle, « une tâche interrompue repart de sa dernière étape » est faux.
3. **Une tâche planifiée dans le futur retient le verrou.** C'est le mode par défaut (`lock_mode="ordered"`). Une synchro relancée avec délai bloquerait donc les tâches moins prioritaires. Utiliser `lock_mode="mutex"`, disponible depuis la 3.12.0, pour toutes les tâches `lake`.

La concurrence se règle par worker, pas par file. Pour garantir « `interactive` ≥ 2 », il faut soit deux workers, soit un seul worker de concurrence ≥ 3, où le verrou limite `lake` à une place.

### F3 — MOYEN : correctifs de sécurité à prendre

- **Node.js 26.15.0** (09/12) : version de sécurité, dont 4 failles « high » (HTTP/2, TLS, crypto). L'exposition réelle est faible si Node ne sert qu'au build et aux tests, comme le décrit le spine.
- **Python 3.14.11** (08/12) : plusieurs correctifs de sécurité, dont une croissance mémoire sans limite des connexions TLS d'`asyncio`, des mises à jour de libexpat et un défaut de `hashlib` (`-fips`) propre à la 3.14.10.
- **Tailscale** : le spine ne fixe aucune version, alors que Serve est la seule entrée. Deux bulletins touchent Serve (TS-2026-016 et TS-2026-017) et deux Tailscale SSH, utilisé pour le déploiement (TS-2026-014 et TS-2026-015). Tous sont corrigés en 1.104.4. Écrire « client ≥ 1.104.4, mises à jour automatiques ».

### F4 — MOYEN : DuckDB, dbt-duckdb et DuckLake

**Compatibilité**

| Élément | Constat |
| --- | --- |
| DuckDB ↔ DuckLake | La matrice officielle associe l'extension 1.0 et le format 1.0 à DuckDB 1.5.2. La 1.5.6 est une mineure de la même série. DuckDB 2.0.0 va avec l'extension 2.0 et le format 1.1. |
| Extensions | `ducklake` et `postgres` sont publiées pour DuckDB 1.5.6, en `linux_arm64` et `osx_arm64`. |
| dbt-duckdb 1.11.1 ↔ DuckDB | Déclare seulement `duckdb>=1.0.0`, **sans borne haute** : sans l'épinglage explicite du spine, pip ou uv installerait la 2.0.1. Garder `duckdb==1.5.6`. |
| dbt-duckdb ↔ Python 3.14 | Déclaré. |
| dbt-duckdb ↔ DuckDB 2.0 | La 1.11.1 contient déjà deux correctifs pour la 2.0. `main` teste MotherDuck avec la 2.0.1 depuis le 08/12, sans version publiée. |

**Bug #617**

- Ticket fermé le 14/11 par la PR #908, complétée par la #910 (18/11, modèles Python exclus) et la #917 (04/12, reconstructions complètes des modèles incrémentaux).
- `main` a 93 commits d'avance sur la 1.11.1. Aucune date de publication n'a été trouvée.
- Le bug ne fausse pas les données : seul le chemin physique garde `__dbt_tmp`. Inutile d'épingler un commit de `main` pour cela.

**À ajouter à OQ-2**

1. Déclarer l'attach avec le préfixe `ducklake:` ou `is_ducklake: true`. Avec `type: ducklake`, la 1.11.1 ne reconnaît pas DuckLake et **la deuxième exécution d'un modèle table échoue** (corrigé sur `main`, PR #881).
2. Mesurer le temps de démarrage de `dbt build`. Sur un catalogue Postgres, le ticket #857 (ouvert) relève environ 11 s par schéma avec 818 tables. Le lake du projet sera bien plus petit, mais ce coût s'ajoute à chaque synchro et à chaque lot d'import.

**À ajouter à AD-25**

1. Après l'expiration, **nettoyer les fichiers** qui ne sont plus référencés (`ducklake_cleanup_old_files`). La documentation propose aussi `CHECKPOINT` pour enchaîner toutes les opérations.
2. Appeler `ducklake_flush_inlined_data` **avant** la réécriture des fichiers : sinon des lignes de suppression orphelines s'accumulent (ducklake #1996, ouvert).

**Risque à connaître.** Le ticket ducklake #1985 (ouvert) décrit une perte de fichiers Parquet quand la connexion à Postgres tombe pendant le `COMMIT`. Il est constaté sur la 2.0.1 ; la 1.5.6 n'est pas mentionnée. Le risque est faible avec Postgres sur la même machine, et la sauvegarde nocturne le couvre.

### F5 — MOYEN : le CAX11 n'est pas commandable aujourd'hui

La page Hetzner affiche l’étiquette « not available » pour le CAX11, comme pour **toutes** les gammes CX et CAX. Les gammes CPX et CCX ne portent pas cette étiquette. C'est un état du jour, lu sur la page publique et non dans la console ; il peut changer vite.

- **Impact.** Le choix ARM structure la CI (images arm64) et OQ-2.
- **Correctif.** Vérifier dans la console avant l'epic Déploiement. Construire des images **multi-architecture** (arm64 et amd64) pour pouvoir prendre un VPS x86. Les composants clés existent dans les deux architectures.

### F6 — MINEUR : dérive normale des versions

En 18 jours, 13 versions sur 27 ont bougé. Le spine dit déjà que « le lockfile fait foi » : inutile de le rouvrir à chaque correctif. Activer Dependabot ou Renovate au premier commit de code suffit.

## 4. Modifications proposées, par ordre

1. **Stack, sécurité** : Python 3.14.11, Node.js 26.15.0, Tailscale client ≥ 1.104.4.
2. **Stack, courant** : FastAPI 0.168.0, uvicorn 0.56.0, pydantic-settings 2.16.4, SQLAlchemy 2.1.10, psycopg 3.3.10, anthropic 2.20.0, dbt-core 1.12.8, pnpm 12.29.0, Vite 8.4.2, @vitejs/plugin-react 6.3.1, Playwright 1.66.0, restic 0.20.0. Redater la vérification.
3. **AD-6** : recherche de la synchro en cours, `retry_stalled_jobs`, `lock_mode="mutex"` (F2).
4. **AD-25** : nettoyage des fichiers après expiration (F4).
5. **Deferred « TypeScript 7 »** : remplacer par « changer de générateur de client », ou choisir dès maintenant (F1).
6. **OQ-1** : ajouter `upsertOnUid` comme repli.
7. **OQ-2** : ajouter la forme de l'attach et la mesure du démarrage de dbt (F4).
8. **Hébergement** : images multi-architecture et repli x86 (F5).

## 5. Non vérifié

- Le fonctionnement réel de l'ensemble DuckDB 1.5.6 + DuckLake + dbt-duckdb 1.11.1 sur arm64 et Python 3.14 (OQ-2).
- `upsertOnUid`, `upsert` et la suppression avec une simple clé API (OQ-1).
- Tout ce qui dépend d'un compte ou d'un appareil : OQ-4, OQ-5, OQ-6.
- La présence du ticket ducklake #1985 sur DuckDB 1.5.6.
- Le fonctionnement d'`orval` et de `@hey-api/openapi-ts` avec TypeScript 7.
- La disponibilité du CAX11 dans la console Hetzner.
- La date de la prochaine version de dbt-duckdb.
- Le caractère irréversible de la migration DuckLake 1.0 → 1.1, affirmé dans Deferred : la page de migration essayée répond 404.
- Les notes de version longues (anthropic, pnpm, FastAPI) ont été lues en partie seulement.

## Sources

**Registres**

- PyPI : [fastapi](https://pypi.org/pypi/fastapi/json), [uvicorn](https://pypi.org/pypi/uvicorn/json), [pydantic](https://pypi.org/pypi/pydantic/json), [pydantic-settings](https://pypi.org/pypi/pydantic-settings/json), [sqlalchemy](https://pypi.org/pypi/sqlalchemy/json), [alembic](https://pypi.org/pypi/alembic/json), [psycopg](https://pypi.org/pypi/psycopg/json), [procrastinate](https://pypi.org/pypi/procrastinate/json), [anthropic](https://pypi.org/pypi/anthropic/json), [duckdb](https://pypi.org/pypi/duckdb/json), [duckdb 1.5.6](https://pypi.org/pypi/duckdb/1.5.6/json), [dbt-core](https://pypi.org/pypi/dbt-core/json), [dbt-duckdb](https://pypi.org/pypi/dbt-duckdb/json), [pytest](https://pypi.org/pypi/pytest/json)
- npm : [pnpm](https://registry.npmjs.org/pnpm), [typescript](https://registry.npmjs.org/typescript), [react](https://registry.npmjs.org/react), [vite](https://registry.npmjs.org/vite), [@vitejs/plugin-react](https://registry.npmjs.org/@vitejs%2fplugin-react), [vite-plugin-pwa](https://registry.npmjs.org/vite-plugin-pwa), [openapi-typescript](https://registry.npmjs.org/openapi-typescript), [vitest](https://registry.npmjs.org/vitest), [@playwright/test](https://registry.npmjs.org/@playwright%2ftest), [orval](https://registry.npmjs.org/orval), [@hey-api/openapi-ts](https://registry.npmjs.org/@hey-api%2fopenapi-ts)
- [PostgreSQL versions.json](https://www.postgresql.org/versions.json), [PostgreSQL 18 : vulnérabilités](https://www.postgresql.org/support/security/18/)
- [Node.js dist index](https://nodejs.org/dist/index.json), [Node.js 26.15.0](https://nodejs.org/en/blog/release/v26.15.0), [Node.js : sécurité de décembre 2026](https://nodejs.org/en/blog/vulnerability/december-2026-security-releases)
- [Python 3.14.11](https://www.python.org/downloads/release/python-31411/), [journal des changements](https://docs.python.org/3.14/whatsnew/changelog.html), [endoflife.date Python](https://endoflife.date/api/python.json)
- [Caddy releases](https://github.com/caddyserver/caddy/releases), [Caddy : avis](https://github.com/caddyserver/caddy/security/advisories), [restic releases](https://github.com/restic/restic/releases), [pnpm : avis](https://github.com/pnpm/pnpm/security/advisories), [API OSV](https://api.osv.dev/v1/query)

**Notes de version**

- [FastAPI](https://github.com/fastapi/fastapi/releases), [uvicorn](https://github.com/Kludex/uvicorn/releases), [pydantic-settings 2.16.4](https://github.com/pydantic/pydantic-settings/releases/tag/v2.16.4), [SQLAlchemy 2.1](https://github.com/sqlalchemy/sqlalchemy/blob/main/doc/build/changelog/changelog_21.rst), [psycopg](https://github.com/psycopg/psycopg/blob/master/docs/news.rst), [anthropic-sdk-python](https://github.com/anthropics/anthropic-sdk-python/releases), [dbt-core 1.12.8](https://github.com/dbt-labs/dbt-core/releases/tag/v1.12.8), [Vite](https://github.com/vitejs/vite/blob/main/packages/vite/CHANGELOG.md), [pnpm](https://github.com/pnpm/pnpm/releases), [Playwright 1.66.0](https://github.com/microsoft/playwright/releases/tag/v1.66.0)

**DuckDB, DuckLake, dbt-duckdb**

- [Calendrier DuckDB](https://duckdb.org/release_calendar), [calendrier et matrice DuckLake](https://ducklake.select/release_calendar)
- [Choix du catalogue](https://ducklake.select/docs/stable/duckdb/usage/choosing_a_catalog_database), [expiration](https://ducklake.select/docs/stable/duckdb/maintenance/expire_snapshots), [maintenance recommandée](https://ducklake.select/docs/stable/duckdb/maintenance/recommended_maintenance), [sauvegarde](https://ducklake.select/docs/stable/duckdb/guides/backups_and_recovery)
- dbt-duckdb : [releases](https://github.com/duckdb/dbt-duckdb/releases), [1.11.1...main](https://github.com/duckdb/dbt-duckdb/compare/1.11.1...main), [#617](https://github.com/duckdb/dbt-duckdb/issues/617), [#857](https://github.com/duckdb/dbt-duckdb/issues/857), [#858](https://github.com/duckdb/dbt-duckdb/pull/858), [#881](https://github.com/duckdb/dbt-duckdb/pull/881), [#908](https://github.com/duckdb/dbt-duckdb/pull/908), [#910](https://github.com/duckdb/dbt-duckdb/pull/910), [#917](https://github.com/duckdb/dbt-duckdb/pull/917), [#985](https://github.com/duckdb/dbt-duckdb/pull/985)
- ducklake : [#1985](https://github.com/duckdb/ducklake/issues/1985), [#1996](https://github.com/duckdb/ducklake/issues/1996)

**openapi-typescript**

- [README (mode maintenance)](https://github.com/openapi-ts/openapi-typescript/blob/main/README.md), [#2888](https://github.com/openapi-ts/openapi-typescript/pull/2888), [#2841](https://github.com/openapi-ts/openapi-typescript/issues/2841), [#2867](https://github.com/openapi-ts/openapi-typescript/pull/2867), [#2872](https://github.com/openapi-ts/openapi-typescript/pull/2872)

**Procrastinate 3.12.0**

- [Priorités](https://github.com/procrastinate-org/procrastinate/blob/3.12.0/docs/howto/advanced/priorities.md), [verrous](https://github.com/procrastinate-org/procrastinate/blob/3.12.0/docs/howto/advanced/locks.md), [queueing locks](https://github.com/procrastinate-org/procrastinate/blob/3.12.0/docs/howto/advanced/queueing_locks.md), [tâches bloquées](https://github.com/procrastinate-org/procrastinate/blob/3.12.0/docs/howto/production/retry_stalled_jobs.md), [schema.sql](https://github.com/procrastinate-org/procrastinate/blob/3.12.0/procrastinate/sql/schema.sql), [worker.py](https://github.com/procrastinate-org/procrastinate/blob/3.12.0/procrastinate/worker.py), [notes de version](https://github.com/procrastinate-org/procrastinate/releases/tag/3.12.0)

**Anthropic**

- [Modèles](https://platform.claude.com/docs/en/about-claude/models/overview), [Claude Opus 5.5](https://platform.claude.com/docs/en/models/opus-5-5/overview), [retraits](https://platform.claude.com/docs/en/about-claude/model-deprecations), [sorties structurées](https://platform.claude.com/docs/en/build-with-claude/structured-outputs), [effort](https://platform.claude.com/docs/en/build-with-claude/effort), [versions d'API](https://platform.claude.com/docs/en/api/versioning)

**Services**

- [OpenAPI intervals.icu](https://intervals.icu/api/v1/docs)
- Tailscale : [tarifs](https://tailscale.com/pricing), [bulletins](https://tailscale.com/security-bulletins), [expiration des clés](https://tailscale.com/kb/1028/key-expiry), [releases](https://github.com/tailscale/tailscale/releases)
- Hetzner : [CX et CAX](https://www.hetzner.com/cloud/cost-optimized/), [CPX](https://www.hetzner.com/cloud/regular-performance/), [CCX](https://www.hetzner.com/cloud/general-purpose/)
