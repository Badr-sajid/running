# Story 5.8 — Faire le point après mon premier Plan

But : dire ce que l'usage t'a appris, pour que la suite réponde à tes vrais besoins
(AR52, AR62, AR67).

Note : à ta demande, les epics 6 à 8 ont été développés avant cette pause. La revue
décide donc pour chaque story déjà faite : la garder, la changer ou la retirer.

## Pendant le premier Plan : le journal des recours (AR67)

Sur le VPS, hors du dépôt : `/opt/running/pause/recours.md`. À chaque fois que tu
demandes à une IA externe ou que tu ouvres Strava pour ton entraînement, une ligne :

| Date | IA externe ou Strava | Pour quoi | Ce que l'app ne donnait pas |
| --- | --- | --- | --- |

## 1. Vérifier la condition (AR62)

Tu suis le premier Plan depuis environ 3 semaines (jalon 1 du PRD §10, vers le
24 janvier 2027). Le Plan continue pendant la pause. S'il s'arrête avant 2 semaines
courues, lance d'abord un autre Plan : la pause attend.

## 2. Répondre aux trois questions, par écrit

`/opt/running/pause/point.md`, en t'aidant de la grille de suivi du jalon 1
(le Bilan n'arrive qu'après le semi-marathon) :

1. Qu'est-ce qui m'a servi ?
2. Qu'est-ce qui m'a agacé ?
3. Qu'est-ce qui m'a manqué ?

## 3. Relire le journal des recours

Pour chaque ligne : l'app aurait-elle dû le faire ? Si oui, c'est un besoin pour la
revue des epics, ou une nouvelle story.

## 4. Revoir les epics 6 à 8

Une décision par story, avec la raison tirée de tes réponses.

| Story | Garder / changer / retirer | Pourquoi |
| --- | --- | --- |
| 6.1 Déplacer une Séance | | |
| 6.2 Modifier une Séance à la main | | |
| 6.3 Gérer un empêchement de dernière minute | | |
| 6.4 Décider plus tard d'une proposition | | |
| 6.5 Adapter mon Plan quand je suis malade | | |
| 6.6 Raccourcir une sortie devenue trop longue | | |
| 6.7 Demander un changement à l'IA | | |
| 7.1 Déclarer une blessure | | |
| 7.2 Vivre avec un Plan en pause | | |
| 7.3 Demander et relire une nouvelle version de mon Plan | | |
| 7.4 Appliquer une révision de mon Plan | | |
| 7.5 Reprendre un Plan en pause | | |
| 7.6 Repartir en douceur après un long arrêt | | |
| 7.7 Être prévenu quand ma date est trop proche | | |
| 7.8 Sortir du Mode Reprise | | |
| 7.9 Recevoir un conseil quand le Plan ne me correspond plus | | |
| 8.1 Connaître mes valeurs habituelles | | |
| 8.2 Observer mes signes de fatigue | | |
| 8.3 Calibrer la détection sur mon passé | | |
| 8.4 Alléger mon Plan quand la fatigue s'installe | | |
| 8.5 Recevoir des allures à jour | | |

## 5. Écrire la décision

Une ligne datée en fin de `point.md` : « Pause close le AAAA-MM-JJ : … ». Les
changements de stories passent par `bmad-correct-course` ; les retraits se
désactivent ou se suppriment avant le déploiement. Tes réponses restent sur le VPS :
elles ne vont pas sur GitHub.
