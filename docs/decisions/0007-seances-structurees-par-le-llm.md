# 0007 — Le LLM structure les Séances, le code les traduit (révision d'AD-9 et AR34)

- Statut : accepté
- Date : 2026-12-31
- Décideur : Badr

## Contexte

Jusqu'ici, le LLM donnait pour chaque Séance un type, un volume et une référence d'intensité. Un constructeur fixe en tirait les Blocs :
- 15 min d'échauffement et 10 min de retour au calme ;
- des fractions de 1000 m en I et de 400 m en R ;
- 2 min ou 90 s de récupération.

Deux fractionnés avaient donc toujours la même forme. Badr veut que l'IA choisisse le type de séance et structure elle-même chaque séance selon son rôle : durée de l'échauffement, du retour au calme, fractions, récupérations, répétitions. Le code ne fait plus que la traduction vers intervals.icu.

## Décision

1. **Le LLM écrit les Blocs.** Pour chaque Séance, il donne une liste de blocs. Chaque bloc a un nombre de répétitions et des étapes. Chaque étape a :
   - un rôle (`warmup`, `active`, `recovery`, `cooldown`) ;
   - une référence d'intensité (Z1 à Z5, E, M, T, I, R, GOAL) ;
   - une durée ou une distance.

   C'est le même format pour la génération et pour « Demander à l'IA ».
2. **Le LLM ne donne jamais une allure ni une fréquence cardiaque.** Le code résout chaque référence en plage, à partir du seuil épinglé, des zones FC et de l'allure de course (AD-8, inchangé) :
   - le travail d'une séance rapide vise une allure ;
   - tout le reste vise une FC, de la zone 1 jusqu'à la sienne hors du travail.

   Si le seuil change, les plages sont recalculées et la structure ne bouge pas.
3. **Le code refuse une structure risquée ou sans sens.** La réponse est refusée et la tentative suivante en reçoit la raison dans les cas suivants :
   - aucun bloc ;
   - une répétition hors de 1 à 30 fois ;
   - plus de 40 étapes ;
   - une étape hors de 10 s à 6 h, ou de 50 m à 60 km ;
   - un échauffement ou un retour au calme de plus de 30 min ou de 6 km ;
   - une récupération plus rapide que Z1, Z2 ou E ;
   - un travail qui n'est pas de la référence de son type (le travail peut aussi avoir des parties en Z1, Z2 ou E) ;
   - un type sans aucun travail à sa référence.

   Tous les garde-fous existants jugent ensuite la séance telle qu'elle est structurée : sortie, volume, intensité, affûtage, semaines allégées.
4. **Le code ne structure plus que ce qu'il fait seul**, et seulement avec une structure simple, celle de l'ancien constructeur :
   - l'Épreuve ;
   - un type changé à la main sans l'IA ;
   - un Ajustement en footing.
5. **Modifier sans l'IA garde la structure de l'IA.** À la main ou par un Ajustement « raccourcir », seul le travail change :
   - un fractionné perd ou gagne des répétitions ;
   - un bloc de travail raccourcit ou s'allonge ;
   - une autre intensité du même type remplace la référence du travail.

   L'échauffement, les récupérations et le retour au calme restent. Dans « Modifier à la main », Badr choisit entre « Enregistrer sans l'IA » et « Faire avec l'IA ». Ce second choix envoie la même demande, en une phrase, à « Demander à l'IA », qui restructure la séance.

## Conséquences

- AR34 est révisée : le LLM ne produit plus un squelette, mais des Séances structurées en références. La traduction unique vers intervals.icu, avec son test aller-retour, ne change pas.
- La réponse du LLM est plus longue. L'essai d'ADR 0006 (temps et coût par Plan) est à refaire si la génération dépasse 2 minutes.
- Les réponses enregistrées de l'essai (`tests/fixtures/llm/plan_replies.json`) ont été converties dans le nouveau format, avec la structure de l'ancien constructeur.
- Une proposition « Demander à l'IA » faite avant ce changement reste lisible jusqu'à minuit : elle est relue avec l'ancienne structure.
- À venir, si besoin : un Ajustement « raccourcir » refait par l'IA plutôt que par le code.
