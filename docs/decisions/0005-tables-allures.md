# 0005 — Tables des zones d'allure et des allures Daniels (H10, AR11)

- Statut : **accepté** par Badr le 2026-12-28 (H10, AR11), à affiner sur les Feedbacks
- Date : 2026-12-28

## Contexte

Toutes les allures d'un Plan se déduisent du Seuil d'allure en vigueur, la vitesse critique estimée par l'app (AD-27), avec une seule table de pourcentages (AD-11). Ces pourcentages sont des **paramètres** : une correction crée une nouvelle version de `parameter_set`, sans redéploiement.

Deux familles de références (AD-8) :
- **5 zones d'allure**, Z1 à Z5, aux bornes finies. Elles servent à classer l'intensité (bandes de Méthode) et à l'allure approximative d'un Bloc ciblé en FC (`approx_pace` : zone FC n → zone d'allure n) ;
- **5 allures Daniels**, E, M, T, I et R. Ce sont les cibles des Blocs d'allure (fractionné, tempo, seuil, allure de course).

## Règle de calcul

Un pourcentage s'applique à la **vitesse** du seuil, pas à l'allure : `allure = seuil ÷ pourcentage`. 105 % de la vitesse correspond donc à une allure plus rapide. Chaque référence est une plage, arrondie à la seconde.

## Pourcentages proposés (en % de la vitesse du seuil)

| Référence | Bas | Haut | Usage |
| --- | --- | --- | --- |
| Z1 | 65 % | 78 % | Récupération, retour au calme |
| Z2 | 78 % | 88 % | Footing, endurance, sortie longue |
| Z3 | 88 % | 95 % | Tempo, allure marathon |
| Z4 | 95 % | 101 % | Seuil |
| Z5 | 101 % | 115 % | VO2max, répétitions |
| **E** (endurance) | 74 % | 81 % | La majorité du volume |
| **M** (marathon) | 92 % | 95 % | Allure marathon |
| **T** (seuil) | 98 % | 102 % | Tempo, seuil, au plus 10 % du temps de la semaine |
| **I** (intervalles) | 106 % | 109 % | Fractions de 3 à 5 min, au plus 8 % |
| **R** (répétitions) | 114 % | 118 % | Fractions courtes et rapides, au plus 5 % |

Les zones se suivent sans trou ni chevauchement. Les allures Daniels se rangent ainsi dans les zones : E en Z1-Z2, M en Z3, T en Z4, I et R en Z5. Ce rangement sert aux bandes de la Méthode (story 3.3).

## Exemples en min/km

### Ton seuil actuel : 4:25 /km (265 s/km)

| Référence | Plage | En s/km |
| --- | --- | --- |
| Z1 | 6:48 – 5:40 | 340 – 408 |
| Z2 | 5:40 – 5:01 | 301 – 340 |
| Z3 | 5:01 – 4:39 | 279 – 301 |
| Z4 | 4:39 – 4:22 | 262 – 279 |
| Z5 | 4:22 – 3:50 | 230 – 262 |
| **E** | **5:58 – 5:27** | 327 – 358 |
| **M** | **4:48 – 4:39** | 279 – 288 |
| **T** | **4:30 – 4:20** | 260 – 270 |
| **I** | **4:10 – 4:03** | 243 – 250 |
| **R** | **3:52 – 3:45** | 225 – 232 |

Pour comparaison, la table VDOT publiée par Daniels pour un T de 4:26 (VDOT ≈ 46) donne : E 6:03 – 5:29, M 4:44, I 4:06 et R 3:49. Les plages proposées les encadrent.

### Seuil de 5:00 /km (300 s/km)

| Référence | Plage |
| --- | --- |
| Z1 · Z2 · Z3 · Z4 · Z5 | 7:42 – 6:25 · 6:25 – 5:41 · 5:41 – 5:16 · 5:16 – 4:57 · 4:57 – 4:21 |
| E · M · T · I · R | 6:45 – 6:10 · 5:26 – 5:16 · 5:06 – 4:54 · 4:43 – 4:35 · 4:23 – 4:14 |

### Seuil de 6:00 /km (360 s/km)

| Référence | Plage |
| --- | --- |
| Z1 · Z2 · Z3 · Z4 · Z5 | 9:14 – 7:42 · 7:42 – 6:49 · 6:49 – 6:19 · 6:19 – 5:56 · 5:56 – 5:13 |
| E · M · T · I · R | 8:06 – 7:24 · 6:31 – 6:19 · 6:07 – 5:53 · 5:40 – 5:30 · 5:16 – 5:05 |

## Autres valeurs qui en dépendent

| Paramètre | Proposé | Rôle |
| --- | --- | --- |
| Largeur de la plage `GOAL` | ± 3 s/km autour de chrono ÷ distance | Allure de course (AR35) |
| Tolérance de Conformité en allure | ± 5 s/km | Déjà fixée par le PRD (§18) |

## Points à trancher

1. **T vaut-il le seuil ?** Le Seuil d'allure est la vitesse critique, tenable environ 30 à 40 min. L'allure T de Daniels se tient environ 60 min, et elle est donc un peu plus lente. La plage proposée (98 à 102 %) est centrée sur le seuil. Pour une T légèrement plus lente, il faudrait passer à 96 – 100 %.
2. **E assez lente ?** E finit à 81 %, soit 5:27 /km pour un seuil de 4:25. Si tes footings réels sont plus rapides et faciles, on peut monter la borne haute.
3. **Z5 jusqu'à 115 %**, soit 3:50 /km pour un seuil de 4:25. Ça couvre R ; au-delà, ce sont des sprints, qui ne sont pas planifiés.

## Décision

Le 2026-12-28, Badr valide les pourcentages proposés tels quels :
- T reste centrée sur le seuil (98 à 102 %) ;
- E finit à 81 % ;
- Z5 va jusqu'à 115 %.

Ce sont les valeurs par défaut de `Parameters`. Elles seront affinées avec les Feedbacks (epic 4) et le Bilan du premier Plan. Chaque correction crée une nouvelle version de `parameter_set`, sans redéploiement. Un Plan actif garde la version qu'il a épinglée (AD-8, AD-11).

## Validation sur un ancien plan (story 3.3, AR11) — 2026-12-31

Badr n'a qu'un ancien plan, qu'il juge parfait pour lui : un plan de semi de
9 semaines, commencé sans plan avant. Il a été passé dans les garde-fous de l'app,
avec un seuil estimé à partir de l'allure visée, puis avec deux seuils plus lents,
pour une forme moins bonne au départ. Le plan, le script et les chiffres détaillés
restent hors du dépôt (AR30).

- **Bandes Daniels confirmées.** Hors affûtage, le plan reste sous les limites. Le
  seul dépassement de T est en semaine 1, avec le seuil le plus lent. Les « tempos »
  du plan tombent en Z3, comme l'app les classerait.
- **Semaines allégées confirmées.** La semaine allégée et l'affûtage passent la
  règle des 75 % et le rythme de 3 à 4 semaines.
- **Hausse du volume confirmée à 10 %.** Le seul écart, en semaine 2, vient de
  l'historique absent avant le plan.
- **Plafond de sortie : 110 % → 115 %.** Les sorties longues du plan montaient de
  11 à 13 % d'une fois sur l'autre, et Badr les a bien supportées. `run_cap_pct`
  passe à 115 dans le code et dans une nouvelle version de paramètres
  (`tools/run_cap.py`). L'écart plus grand de la première sortie longue vient lui
  aussi de l'historique absent.
