# Story 1.6 — Relire la Course de la Séance de test

`tools/inspect_run.py` ne fait que **lire**. Il n'écrit rien dans intervals.icu et ne garde rien sur le disque. Sur le VPS, il passe par le même service que la story 1.5 :

```bash
alias inspect='docker compose -f compose.yaml -f compose.prod.yaml --profile trial run --rm intervals-trial tools/inspect_run.py'
```

## Étapes

1. Cours la Séance de test publiée en story 1.5, puis laisse HealthFit l'envoyer à intervals.icu.
2. `inspect run --day AAAA-MM-JJ` affiche chaque lap face au Bloc prévu, avec l'allure, le GAP et la FC (FR11). Il affiche ensuite le rapport : fréquence de la FC, altitude, stream GAP (`ga_velocity`), `gap_model`, température et source de la charge.
3. `inspect inventory --since 2024-01-01` donne le nombre de zones de FC et le nombre de Courses passées dont les laps suivent les Blocs (AR72).
4. Recopie les résultats dans le tableau ci-dessous. **Ne colle aucune donnée réelle dans le dépôt** : seulement les constats.
5. Supprime la Séance de test : `trial delete --athlete i…` (story 1.5). Retire ensuite `INTERVALS_API_KEY` de `/opt/running/.env`.

| Constat | Valeur | Repli si absent |
| --- | --- | --- |
| Laps face aux Blocs | | laps décalés : appariement par durée plutôt que par rang |
| Fréquence de la FC | | |
| Altitude (enregistrée, corrigée) | | |
| Stream GAP et GAP par lap | | pas de GAP : allure brute seule, et le Feedback le dit |
| `gap_model` | | |
| Température | | |
| Source de la charge | | |
| Zones de FC | | moins de 5 : zones recalculées depuis la FC max |
| Courses structurées passées (AR72) | | trop peu : les séances de préparation au marathon complètent le rejeu (AR49) |

Le repli retenu pour chaque manque **se choisit avec Badr**. Il est ensuite noté dans l'architecture. L'outil termine avec le code 1 tant qu'un repli reste à choisir.

## Ce que l'essai synthétique a déjà montré (compte de test, 27/12/2026)

On a envoyé une Course TCX construite pour suivre la Séance de test, le jour même où cette Séance était prévue :

- intervals.icu associe tout seul la Course à la Séance (`paired_event_id`) ;
- il garde un intervalle par lap ;
- les 12 laps tombent sur les 12 Blocs ;
- le GAP est calculé côté intervals.icu : stream `ga_velocity` (le type `gap` est refusé, erreur 422), plus un champ `gap` par lap ;
- la charge vient de l'allure (`pace_load`, type RUN), parce que le fichier n'avait pas de puissance ;
- un TCX ne porte pas de température. Il faut voir si le FIT de HealthFit en porte une.
