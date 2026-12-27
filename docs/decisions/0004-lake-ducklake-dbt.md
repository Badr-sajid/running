# 0004 — Lake : DuckLake et dbt-duckdb sur DuckDB 1.5.6 (OQ-2)

- Statut : accepté sur le Mac ; **mesures sur le VPS ARM à faire** (AR71)
- Date : 2026-12-27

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

## Décision

1. **DuckDB 1.5.6 (version exacte) et dbt-duckdb ≥ 1.12.0.** Aucun repli n'est retenu : le bug `__dbt_tmp` est corrigé dans la version publiée.
2. **Un seul chemin de données**, `/data/lake/`, dans le volume `lakedata`. Tout ce qui écrit dans le lake tourne dans un conteneur, sur le Mac comme sur le VPS. Les lecteurs s'attachent sans `DATA_PATH`.
3. **Extensions installées pendant le build** de l'image du backend.
4. **dbt est lancé dans le processus du worker** (`dbtRunner`), et non par une commande : l'import n'est alors payé qu'au démarrage du worker.
5. **L'ingestion écrit chaque lot en une transaction.**

## Conséquences

- AR71 n'est pas encore rempli. Les mesures sur le VPS ARM 2 vCPU / 4 Go se font avec le même outil :
  ```bash
  docker compose -f compose.yaml -f compose.prod.yaml --profile trial run --rm lake-trial
  ```
  Si une synchro d'une Course y dépasse 20 s, on teste le repli d'OQ-2, puis on complète cette décision.
- La maintenance hebdomadaire est indispensable : chaque build laisse les fichiers des instantanés précédents, et les petites écritures restent dans le catalogue (`ducklake_flush_inlined_data`).
- Le passage à DuckDB 2.0 reste prévu avant fin février 2027 (fin du support de la 1.5 en mars). dbt-duckdb 1.12.0 prend déjà en charge les dépôts d'extensions de DuckDB 2.0.
