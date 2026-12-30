# Story 4.15 — Vérifier que tout est prêt pour le lancement

La porte s'ouvre quand **tout** est vert : temps de réponse mesurés sur le VPS,
sauvegarde récente, restauration réussie, CI verte, décision DuckDB 2.0 notée.
L'outil ne fait que lire ; il nomme ce qui bloque.

## 1. Faire les mesures (sur le VPS, avec l'app réelle)

Les temps sont pris dans les tâches que l'app a réellement attendues, sur 30 jours,
de la demande à la fin. Il en faut au moins 3 de chaque. Un Plan ou un avis que l'IA
n'a pas pu rendre est compté à part, comme échec, jamais comme mesure :

| Mesure | Cible (90 % des cas) | Comment la produire |
| --- | --- | --- |
| Feedback | 30 s | Donner un Ressenti sur une Course (crédit Anthropic rechargé). |
| Plan | 2 min | Générer un Plan (en essai : puis l'effacer, story 4.1). |
| Question du Ressenti | 30 s | Ouvrir l'app après une Course : la synchro la fait apparaître. |

Les échecs s'affichent à 90 s (avis) et 5 min (Plan) : l'outil vérifie que ces
limites n'ont pas bougé.

## 2. Les preuves à fournir

- **Restauration** : la date de l'essai réussi sur instance vierge
  (`docs/procedures/sauvegarde-et-restauration.md`, section 2), de moins de 30 jours.
- **CI verte** : la version déployée (`cat /opt/running/DEPLOYED_VERSION`), dont le
  workflow est vert sur GitHub.
- **DuckDB 2.0** (AR68), au plus tard fin février 2027 : soit la migration est faite
  (après une sauvegarde vérifiée, `tools/backup_now.py`) et l'outil le voit tout seul,
  soit le report est noté `report:AAAA-MM-JJ:raison`, avec une date à venir.

## 3. Lancer la vérification

```
dc exec worker /app/.venv/bin/python tools/launch_check.py \
  --restored-on 2027-01-12 --ci-green v0.9.0 \
  --duckdb "report:2027-04-30:dbt-duckdb pas encore compatible"
```

Chaque ligne commence par ✅ ou ⛔. La dernière dit « Lancement autorisé. » ou
« Lancement en attente : … » avec ce qui bloque : corrige-le, puis relance.
