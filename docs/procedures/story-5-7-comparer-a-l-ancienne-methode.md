# Story 5.7 — Comparer l'application à mon ancienne méthode

But : savoir honnêtement si le Plan de l'app vaut ton ancienne routine, sur ton
plan de marathon d'avril 2027 (SM-5).

L'outil `tools/compare_plan.py` refait le Plan comme au jour de départ de l'ancien
plan : ce jour devient « aujourd'hui », les Courses suivantes sont ignorées, et le
même code de génération tourne (méthode, garde-fous, affûtage, cycle de 3 essais).
Il lit tes Courses sur intervals.icu sans rien écrire, et n'écrit rien dans l'app.
Tous les fichiers restent sur le VPS, hors du dépôt : l'outil refuse un chemin dans
le dépôt.

## 1. Écrire la grille d'abord, avant de relire les deux plans

`/opt/running/compare/grille.md` : l'outil refuse de tourner sans elle, et recopie
sa date et son empreinte en tête du rapport. Une base, à adapter avant de lire :

1. Le volume de pointe est-il crédible pour moi ?
2. La progression semaine après semaine est-elle raisonnable ?
3. La sortie longue la plus longue est-elle adaptée au marathon ?
4. Les séances de qualité ont-elles un but clair et des allures justes ?
5. L'affûtage arrive-t-il au bon moment, avec la bonne baisse ?
6. Les semaines allégées tombent-elles bien ?
7. Le plan respecte-t-il mes jours, mes indisponibilités et mes blessures ?
8. Le suivrais-je tel quel ? Sinon, qu'est-ce que je changerais ?

Note chaque critère de 0 à 2 pour chaque plan.

## 2. Mettre l'ancien plan et la spec sur le VPS

- `/opt/running/compare/ancien.md` : l'ancien plan, recopié tel quel.
- `/opt/running/compare/spec.json` : le même Objectif et la date de départ de
  l'ancien plan, tes jours, ton Seuil d'allure et tes zones FC de ce moment-là. Le
  format est en tête de `tools/compare_plan.py`.

## 3. Lancer la comparaison (≈ 3 min, quelques dizaines de centimes)

```
dc --profile trial run --rm \
  -e ANTHROPIC_API_KEY -v /opt/running/compare:/compare \
  intervals-trial tools/compare_plan.py --spec /compare/spec.json \
  --grid /compare/grille.md --old /compare/ancien.md --out /compare/rapport.md
```

Le compte intervals.icu lu est celui de `INTERVALS_API_KEY` : pour ton historique
réel, le vrai compte (lecture seule, AD-19).

## 4. Noter côte à côte

Dans `rapport.md`, remplis le tableau « Notes » : une ligne par critère, une note
par plan, et le défaut à corriger quand le Plan de l'app est moins crédible.

## 5. Corriger, puis refaire

- Chaque défaut devient une correction de la génération (prompt, paramètre ou
  garde-fou), avec son test. Puis relance la comparaison avec la même grille.
- Quand le Plan de l'app est au moins aussi crédible : archive le rapport daté sur
  le VPS. Il ne va jamais sur GitHub (aucune donnée réelle dans le dépôt).
