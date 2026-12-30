# Story 4.13 — Juger les avis sur mes Courses passées

But : avant le lancement, lire l'avis que l'app aurait écrit sur une dizaine de tes
vraies Courses structurées, et décider s'il est juste et utile (AR49, AR66).

L'outil `tools/replay_feedback.py` refait exactement le travail de l'app : même
Conformité, même cycle d'avis (3 essais, 90 s), même modèle. Il lit les Courses sur
intervals.icu sans rien écrire, et n'écrit rien dans l'app (aucun Ressenti, aucun
avis). Le plan et le rapport restent sur le VPS, hors du dépôt : l'outil refuse un
chemin dans le dépôt.

## 1. Choisir les Courses (≈ 10)

Des Courses structurées (fractionné, seuil, sortie longue avec blocs), sur plusieurs
semaines, avec au moins une Séance ratée. Note pour chacune l'id intervals.icu
(`i…`, dans l'URL de l'activité) et la date.

## 2. Écrire le plan, sur le VPS

`/opt/running/replay/plan.json` — le format est en tête de `tools/replay_feedback.py`.
Pour chaque Course : la Séance prévue retapée (blocs, allures en s/km, FC en bpm),
le Ressenti de mémoire (`easy`, `normal` ou `hard`), et en option son rôle dans
le plan (`role`).

## 3. Lancer le rejeu (≈ 1 min par Course, quelques centimes chacune)

```
dc run --rm -v /opt/running/replay:/replay \
  worker /app/.venv/bin/python tools/replay_feedback.py \
  --plan /replay/plan.json --out /replay/report.md
```

Le service `worker` reçoit les deux clés de `/opt/running/.env`. Le compte intervals.icu lu est celui de `INTERVALS_API_KEY` : pour tes vraies
Courses, le vrai compte (lecture seule, AD-19).

## 4. Noter chaque avis dans `report.md`

| Colonne | Question |
| --- | --- |
| Justesse (0-2) | Dit-il vrai sur ce qui s'est passé ? |
| Utilité (0-2) | M'apprend-il quelque chose pour la suite ? |
| Répétitif | Redit-il un avis précédent presque mot pour mot ? |
| Chiffres vérifiés | Chaque chiffre se retrouve-t-il dans « Faits transmis » ? |

## 5. Décider

- Un seul chiffre faux, ou moins de 8 avis sur 10 utiles et non répétitifs :
  corriger le prompt (`application/feedback.py`), puis rejouer.
- Sinon : l'avis est prêt pour le lancement. Garde le rapport sur le VPS, ou
  efface-le ; il ne va jamais sur GitHub.
