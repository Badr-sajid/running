# 0008 — Des Séances variées : formats, côtes, lignes droites et test

- Statut : accepté
- Date : 2027-01-01
- Décideur : Badr

## Contexte

Depuis l'ADR 0007, le LLM structure chaque Séance, mais il ne pouvait choisir qu'entre 7 types. Dans les Plans générés, les séances de qualité se limitaient donc au fractionné, au seuil et à l'allure de course. Badr veut des séances variées et a retenu, après une recherche, toutes les séances structurées courantes en course à pied : VMA courte et longue, seuil fractionné, pyramide, côtes, fartlek, lignes droites, sortie progressive, sortie longue avec fin rapide, sortie longue avec blocs à allure course, répétitions et séance test.

## Décision

1. **Les types restent des familles d'intensité, et le LLM donne un format.** Chaque Séance a maintenant un « format » : `short_intervals`, `long_intervals`, `repetitions`, `cruise_intervals`, `pyramid`, `fartlek`, `progression`, `fast_finish`, `long_race_pace`, ou `classic` quand aucun ne convient.
   - Un format ne va qu'avec certains types. Par exemple, une pyramide est un fractionné ou un seuil, et une fin rapide est une sortie longue. Un format qui ne va pas avec le type coûte une tentative.
   - Le format donne son nom à la Séance : « Pyramide 3 km », « VMA longue 5 × 1 km ».
   - La structure reste celle du LLM. Le code ne contrôle que l'intensité, comme avant.
2. **Trois séances deviennent des types à part, avec leurs propres règles :**
   - `hills` (côtes) : travail en Z4 ou Z5, guidé au cardio, car l'allure n'a pas de sens en montée ; chaque côte dure de 10 à 180 s et se mesure en secondes.
   - `strides` (footing avec lignes droites) : un footing en Z2 ou E, plus au plus 12 lignes droites en R, de 30 s ou 200 m au plus chacune. Les lignes droites comptent comme du temps facile dans la répartition de l'intensité : elles ne consomment pas le budget d'une séance de qualité.
   - `test` : un seul effort à fond, de 5 à 30 min ou de 1 à 5 km, en T ou en I. Il ne compte pas dans la répartition de l'intensité. Le garde-fou `test` impose au plus un test tous les 28 jours, et aucun dans les 14 jours avant l'Épreuve (`test_min_gap_days`, `test_race_gap_days`). L'app ne lit pas le résultat : Badr recale son seuil à la main (AD-27 inchangé).
3. **Du travail secondaire est permis dans certains types.** Une sortie longue peut contenir des blocs en M, Z3 ou GOAL. Un seuil peut contenir des paliers en M ou Z3. Un fractionné peut contenir des blocs en T, Z4, M ou Z3. La cible d'une étape dépend désormais de sa référence :
   - une allure pour M, T, I, R et GOAL ;
   - la FC pour les références faciles et pour les zones des types guidés au cardio.
4. **Le format est rangé dans le `snapshot` de la Séance**, sans migration. Une Séance d'avant vaut `classic`.
   - Une modification à la main qui garde le type garde aussi le format. Un type changé à la main revient à `classic`, avec la structure simple du code.
   - « Demander à l'IA » reçoit et renvoie le format, comme la génération.

## Conséquences

- Le prompt décrit les types, les formats et leurs règles dans un seul texte (`KINDS_TEXT`), commun à la génération et à « Demander à l'IA ». Il demande aussi de varier les séances de qualité selon la période du Plan.
- Les nouveaux types ne publient que des formes d'étapes déjà enregistrées avec intervals.icu (FC seule, répétition en allure avec récupération en FC). Le test de contrat les exclut en attendant un nouvel enregistrement sur le compte de test.
- Une côte courte a une cible FC que le cœur n'atteint qu'en fin d'effort. La sensation affichée le dit (« Dur en montée, le cardio monte »).
