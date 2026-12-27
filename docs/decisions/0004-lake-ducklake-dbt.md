# 0004 — Lake : DuckLake et dbt-duckdb sur DuckDB 1.5.6 (OQ-2)

- Statut : accepté, mesuré sur le Mac et sur le VPS ARM (AR71)
- Date : 2026-12-27, mesures du VPS le 2026-12-28

## Contexte

Les faits lus dans intervals.icu vivent dans un lake DuckLake. Le catalogue est dans la base Postgres `lake`, les données sont en Parquet. L'ingestion écrit `bronze`, et dbt construit `silver` et `gold` (AD-2).

OQ-2 demandait de vérifier :
- DuckDB 1.5.6 et dbt-duckdb sur Python 3.14 ;
- l'attach `ducklake:postgres:` ;
- l'installation des extensions pendant le build de l'image ;
- un `dbt build` avec `threads: 1` ;
- le chemin des fichiers d'un modèle `table` après deux builds. dbt-duckdb 1.11.1 avait le bug `__dbt_tmp` (#617) ;
- la durée de démarrage de dbt, ajoutée à chaque synchro.

Elle prévoyait deux replis : un catalogue en SQLite, ou DuckDB 2.0.x.

## Essai

Il a eu lieu sur le Mac (Intel, amd64), avec DuckDB 1.5.6, dbt-core 1.12.8 et Python 3.14 :
- d'abord dans un projet jetable ;
- puis dans l'image du backend, avec l'outil [`backend/tools/trial_sync.py`](../../backend/tools/trial_sync.py) et des Courses synthétiques.

| Point | Résultat |
| --- | --- |
| Attach `ducklake:postgres:` | Le catalogue crée ses tables dans la base `lake`, et les données vont en Parquet |
| `dbt build` deux fois, avec dbt-duckdb **1.11.1** | Réussit, mais les fichiers vont dans `silver/silver_activity__dbt_tmp/`. **L'erreur est silencieuse** |
| `dbt build` deux fois, avec dbt-duckdb **1.12.0** (14/12/2026, correctif #908) | Réussit, et les fichiers sont sous `silver/silver_activity/` |
| `DATA_PATH` | Il est enregistré dans le catalogue à la première écriture. Un autre chemin est ensuite refusé, sauf avec `OVERRIDE_DATA_PATH`. Un lecteur peut s'attacher sans `DATA_PATH` |
| Extensions `ducklake` et `postgres` | Installées pendant le build, puis chargées dans un conteneur sans réseau |
| Image arm64 (QEMU) | Elle se construit, et DuckLake s'y charge |
| `gold` lu depuis Python, en `READ_ONLY` | 2 000 Courses à partir de 4 000 lignes `bronze` : le dédoublonnage fonctionne |
| dbt écrit dans `app` | Refusé par l'attache en lecture seule, et par Postgres lui-même (`permission denied` pour `dbt_ro_app`) |
| Écriture `bronze` de 4 000 lignes | 43 s avec une validation par ligne, car chaque validation est un instantané DuckLake ; **6 s en une seule transaction** |

Mesures sur le Mac, dbt lancé dans le processus de l'outil (`dbtRunner`), 2 000 Courses d'historique, 2 essais :

| Mesure | Valeur |
| --- | --- |
| Import de dbt (une fois par processus) | 1,7 à 3,2 s |
| Premier `dbt build` | 4,2 à 4,7 s, dont 3,6 à 4,1 s de démarrage |
| Synchro d'une nouvelle Course : écriture `bronze` et `dbt build` | **1,3 à 1,6 s**, dont 0,7 à 0,9 s de démarrage de dbt |
| Mémoire maximale du processus | 273 à 288 Mio |

Sur le même Mac, lancer `dbt build` dans un nouveau processus coûte environ 5 s par synchro, dont 2,8 s de chargement de Python et de dbt.

Mesures sur le VPS (Hetzner CAX11 : ARM Ampere, 2 vCPU, 4 Go), image `running-api:0.2.0`, même outil et mêmes paramètres (2 000 Courses, 5 synchros), le 2026-12-28 :

| Mesure | Valeur |
| --- | --- |
| Import de dbt (une fois par processus) | 2,0 s |
| Écriture `bronze` de 4 000 lignes | 7,1 s |
| Premier `dbt build` | 7,3 s, dont 4,2 s de démarrage |
| Synchro d'une nouvelle Course : écriture `bronze` et `dbt build` | **4,1 à 4,5 s**, dont 1,0 à 1,3 s de démarrage de dbt |
| Mémoire maximale du processus | 285 Mio |
| Mémoire de toute la stack pendant l'essai | ≈ 540 Mio sur 3,7 Gio (essai 182 Mio, worker 169, Postgres 98, API 78, front 10) |
| Critères | gold lu depuis Python (2 000 puis 2 005 Courses), second build et chemins corrects, écriture dans `app` refusée deux fois |

Une synchro d'une Course reste à moins d'un sixième des 30 s de NFR9, et sous le seuil de 20 s qui imposait un repli. Le CAX11 est environ 3 fois plus lent que le Mac sur la synchro ; c'est surtout le travail de dbt et de DuckDB, sur un seul thread (`threads: 1`, CPU à 107 %).

## Décision

1. **DuckDB 1.5.6 (version exacte) et dbt-duckdb ≥ 1.12.0.** Aucun repli n'est retenu : le bug `__dbt_tmp` est corrigé dans la version publiée, et le VPS tient NFR9 avec une large marge.
2. **Un seul chemin de données**, `/data/lake/`, dans le volume `lakedata`. Tout ce qui écrit dans le lake tourne dans un conteneur, sur le Mac comme sur le VPS. Les lecteurs s'attachent sans `DATA_PATH`.
3. **Extensions installées pendant le build** de l'image du backend.
4. **dbt est lancé dans le processus du worker** (`dbtRunner`), et non par une commande : l'import n'est alors payé qu'au démarrage du worker.
5. **L'ingestion écrit chaque lot en une transaction.**

## Conséquences

- AR71 est rempli : les mesures du VPS sont ci-dessus. On relance l'essai après chaque montée de DuckDB ou de dbt-duckdb, depuis `/opt/running` :
  ```bash
  dc --profile trial run --rm lake-trial /app/.venv/bin/python tools/trial_sync.py
  ```
  `dc` est le raccourci de la [procédure du VPS](../procedures/mise-en-place-du-vps.md). Si une synchro d'une Course y dépasse 20 s, on teste un repli d'OQ-2.
- La maintenance hebdomadaire est indispensable : chaque build laisse les fichiers des instantanés précédents, et les petites écritures restent dans le catalogue (`ducklake_flush_inlined_data`).
- Le passage à DuckDB 2.0 reste prévu avant fin février 2027 (fin du support de la 1.5 en mars). dbt-duckdb 1.12.0 prend déjà en charge les dépôts d'extensions de DuckDB 2.0.
