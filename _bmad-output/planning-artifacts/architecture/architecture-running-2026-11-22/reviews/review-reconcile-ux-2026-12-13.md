---
type: review
lens: reconcile-ux
target: ../ARCHITECTURE-SPINE.md
sources:
  - ../../../ux-designs/ux-running-2026-11-21/EXPERIENCE.md
  - ../../../prds/prd-running-2026-11-20/prd.md
  - ../.memlog.md
date: 2026-12-13
---

# Revue de réconciliation : spine d'architecture (13/12) et UX (13/12)

## Verdict

Le spine amendé absorbe les cinq points que l'UX lui renvoyait, mais il reste **deux trous à corriger dans le spine avant les epics** (Bilan figé avant l'arrivée de la dernière Course, révision en attente qui peut effacer un arrêt maladie ou blessure), et l'UX et le PRD décrivent encore l'ancienne « proposition de reprise ».

Méthode : lecture croisée des documents, sans exécution. Les décisions du `.memlog.md` à partir de « Update démarré 13/12 » sont tenues pour définitives. Les textes proposés sont des suggestions. Aucun document existant n'a été modifié. Les numéros de ligne (l.) sont ceux du 13/12.

**Sévérité.** Haute : un comportement promis est faux ou dangereux. Moyenne : divergence probable entre epics. Basse : une précision suffit.

## Les cinq points renvoyés par l'UX sont traités

| Point de l'UX (Questions ouvertes) | Réponse du spine |
|---|---|
| Import du plus récent au plus ancien, « Continuer » à 12 mois | AD-2 (`history_ready`), AD-6 (lots) |
| Proposition fermée qui ne se rouvre pas seule | AD-4 (`dismissed_at`), AD-18 (`auto_open`) |
| Cause d'erreur du Feedback | AD-21 (`failure_cause`) |
| Correction manuelle du Seuil d'allure | AD-21, AD-27 |
| Records et FC en lecture seule | aucune écriture prévue (AD-2) ; PRD FR-2 à amender |

## (a) Comportements UX contredits ou non couverts par l'architecture

| # | Sujet | Sévérité | À corriger dans |
|---|---|---|---|
| A-1 | Bilan figé avant la lecture de la dernière Course | Haute | Spine |
| A-2 | Révision en attente qui efface un Ajustement ou une modification plus récents | Haute | Spine, puis UX |
| A-3 | Proposition de reprise : échéance, refus, réouverture | Haute | UX (décision prise) |
| A-4 | « Valider le plan » peut être refusé | Moyenne | UX (décision prise) |
| A-5 | Nouvelle proposition de seuil possible avant la revue suivante | Moyenne | UX et PRD |
| A-6 | Proposition de surmenage qui expire sans avoir été vue | Moyenne | Spine |
| A-7 | Retrouver une tâche en cours ou échouée après fermeture de l'app | Moyenne | Spine |
| A-8 | Allure approximative : une valeur ou une plage | Basse | UX ou spine |
| A-9 | Publication immédiate après confirmation | Basse | Spine |
| A-10 | Disponibilités saisies dans Nouvel Objectif | Basse | Spine et UX |

### A-1 : Bilan figé avant la lecture de la dernière Course (Haute)

- **UX** : Flux 5, Échec (l.448) : « ouvrir HealthFit le soir de l'Épreuve l'évite ».
- **Spine** : AD-6 exécute `advance_calendar` à l'étape 1, l'ingestion à l'étape 2 et le rattachement à l'étape 4. AD-20 et AD-21 font passer le Plan à *terminé* dans `advance_calendar`, et AD-24 fige le Bilan dans la même transaction.
- **Conséquence** : le soir de l'Épreuve, Badr ouvre HealthFit mais pas l'app. À 03:00, la synchro marque la dernière Séance *manquée*, termine le Plan et fige le Bilan, **puis** lit la Course. Le rattachement tardif exige un Plan *actif* : l'Épreuve reste *manquée* pour toujours, et le Plan suivant part de ce Bilan faux. La phrase de AD-24 « toujours précédée d'une synchro (`advance_calendar` en tête de synchro) » ne donne pas la garantie annoncée.
- **Correction proposée** : sortir *actif* → *terminé* et le Bilan de `advance_calendar`, et les exécuter après l'étape 4 (rattachement). Si l'ingestion échoue, reporter la fin du Plan à la synchro suivante, avec une limite à fixer. Ajuster AD-6, AD-20, AD-21 et AD-24.
- **Reste à décider** : une Course de la veille en attente de confirmation de rattachement au moment de figer le Bilan.

### A-2 : Révision en attente qui efface un changement plus récent (Haute)

- **UX** : « le Plan ne change jamais en silence » (l.347) ; le « pourquoi » signale les modifications non conservées (l.328) ; « Reprendre » est le seul moyen de réactiver un Plan *suspendu* (l.201).
- **Spine** : une `plan_revision` n'expire plus. `acceptance_check` (AD-21) ne vérifie que trois choses : Séance passée, garde-fou `always`, constat des 14 jours. Il ne regarde pas ce qui a changé sur le Plan depuis la génération.
- **Scénario 1** : révision générée lundi et laissée en attente. Mardi, « Malade » annule 5 jours. Mercredi, la révision est validée : elle remplace les Séances à venir et efface l'arrêt, sans violer de garde-fou `always`.
- **Scénario 2** : même attente, puis « Blessé, forte » suspend le Plan. Accepter l'ancienne révision le réactive, sans que « Reprendre » ait été touché.
- **Scénario 3** : une Séance déplacée à la main après la génération est perdue sans être annoncée.
- **Ambiguïté** : la règle générale de AD-4 (« ne pas avoir été modifiée depuis `base_plan_version` ») pourrait couvrir une partie de ces cas, mais AD-4 renvoie ensuite les révisions à AD-21, avec un autre code d'erreur.
- **Correction proposée** : ajouter à `acceptance_check` une quatrième raison de péremption : un Imprévu, un Ajustement ou une modification de l'utilisateur confirmé depuis `base_plan_version`. Une suspension rend aussi la révision périmée. Appliquer la règle au Plan *proposé* quand l'ancien Plan subit un Imprévu. C'est une **extension** de la décision du 13/12 : à confirmer par Badr.

### A-3 : Proposition de reprise (Haute, décision prise)

L'UX décrit une proposition qui expire le soir, se « refuse », se ferme par « Décider plus tard » et reste en « Proposition en attente » (l.54, 110, 136, 233, 236, 323, 346). L'architecture la remplace par la révision recommandée (AD-30) : trois signaux, une seule réponse par épisode, fermeture définitive, génération au tap, et une révision qui n'expire plus. L'UX n'a ni bouton « Revoir le plan », ni texte pour les signaux « Séances manquées » et « Séances non respectées ». Corrections : B-1 à B-12.

### A-4 : « Valider le plan » peut être refusé (Moyenne, décision prise)

L'UX (l.225, 318) donne un seul effet : Plan *actif* et Publication. L'API peut répondre `409 PLAN_STALE`. Aucun état, texte ni bouton « Régénérer » n'existe pour ce cas, qui sera fréquent : un Plan dont la première Séance est aujourd'hui est périmé demain. Corrections : B-13 à B-15.

### A-5 : Nouvelle proposition de seuil avant la revue suivante (Moyenne)

L'UX (l.234, 458) et le PRD FR-23 promettent qu'après un refus rien n'est proposé avant la revue suivante. AD-27 déclenche aussi une estimation quand une Course améliore un meilleur effort de la fenêtre, même après un refus. La décision du 13/12 sur la correction manuelle suit cette logique. Le spine est cohérent : corriger les textes (B-18, C-8).

### A-6 : Proposition de surmenage qui expire sans avoir été vue (Moyenne)

- **UX** : la sheet s'ouvre « à l'ouverture » (l.329).
- **Spine** : `evaluate_overload` tourne aussi dans la synchro de 03:00. La proposition expire à la fin de ce jour (AD-4), et un épisode ouvert bloque toute nouvelle proposition (AD-29).
- **Conséquence** : si Badr n'ouvre pas l'app ce jour-là, la proposition disparaît et ne revient qu'avec un nouveau fait.
- **Correction proposée** : compter l'échéance à partir du premier affichage, ou recréer la proposition tant que l'épisode est ouvert et sans réponse. AD-29 doit aussi dire quand un épisode se ferme. Sans effet tant que le mode observation seule est actif.

### A-7 : Retrouver une tâche après fermeture de l'app (Moyenne)

- **UX** : l'écran de génération « reprend à la dernière étape faite » (l.316) ; la demande à l'IA est fermable, et une panne conserve la phrase (l.326).
- **Spine** : AD-6 n'offre que `GET /jobs/:job_id`. Rien ne dit comment le front retrouve un `job_id` après fermeture, ni comment il apprend un échec survenu entre-temps. Une demande à l'IA en panne ne crée pas de `proposal`, donc rien ne la signale.
- **Correction proposée** : AD-6 ou AD-18 expose les tâches en cours et les échecs non vus, par type (génération, révision, demande à l'IA, import), avec la saisie d'origine pour « Réessayer ».

### A-8 : Allure approximative (Basse)

L'UX et les maquettes affichent une valeur (« ≈ 5:40 /km », l.209). `approx_pace` (AD-8) renvoie une plage. Le front ne doit pas choisir une valeur lui-même (AD-18). Au choix : afficher la plage (« ≈ 5:30–5:50 /km »), ou faire renvoyer par l'API la valeur à afficher.

### A-9 : Publication immédiate (Basse)

L'UX publie dès la confirmation (l.225, 371). AD-6 ne place les publications qu'à l'étape 6 d'une synchro. Préciser qu'un cas d'usage qui écrit dans l'outbox met aussi en file une tâche de publication, prioritaire sur les lots d'import.

### A-10 : Disponibilités dans Nouvel Objectif (Basse)

Le formulaire (l.40, 189) préremplit des jours modifiables depuis le Profil. AD-2 ne les range que dans `runner_profile`, et AD-12 vérifie les « préférences du Profil ». Dire si le formulaire modifie le Profil ou ne vaut que pour ce Plan.

### Incohérence interne au spine, relevée au passage

AD-28 fait sortir du Mode Reprise par `advance_calendar` (étape 1) ; AD-6 et AD-20 placent cette sortie dans `post_sync_reviews` (étape 5). À aligner sur l'étape 5, sinon le seuil est réestimé sur les faits de la veille.

## (b) Amendements de EXPERIENCE.md

### Révision recommandée

| # | Endroit | Texte proposé |
|---|---|---|
| B-1 | Inventaire, nouvelle ligne « Sheet Révision recommandée » | Accès : « Ouverture de l'app, une fois par épisode ». Rôle : « Recommande de revoir le Plan après un arrêt ou quand les Séances ne suivent plus le Plan ; raison en une ligne ; "Revoir le plan" ou "Fermer" ». FR-18, FR-24 |
| B-2 | Inventaire, « Plan proposé » (l.42), accès | « Fin de génération ; "Reprendre" ; "Revoir le plan" ; ligne "Proposition en attente" pour une révision » |
| B-3 | Inventaire, « Plan actuel » (l.51) ; State Patterns › Plan, *actif* (l.319) | Ajouter « Revoir le plan » aux actions : « Empêchement, Modifier, Revoir le plan, Nouvel objectif, Arrêter » |
| B-4 | Inventaire, « Sheet Proposition » (l.54) | Retirer « reprise » : « Imprévu, surmenage, Seuil d'allure, demande à l'IA » |
| B-5 | Microcopies, « Proposition — reprise » (l.136), à remplacer par « Révision recommandée » | Titre « Revoir ton plan ? ». Arrêt : « 16 jours sans course. Je te conseille de revoir ton plan pour reprendre en douceur. » Manquées : « 4 séances manquées sur 7 en deux semaines. Je te conseille de revoir ton plan. » Non respectées : « Tes 3 dernières séances sont hors cible. Je te conseille de revoir ton plan. » Boutons « Revoir le plan » / « Fermer ». Rappel : « Si tu fermes, je ne te le redemanderai pas pour cette période. "Revoir le plan" reste dans Plan actuel. » |
| B-6 | Microcopies, « Accueil — proposition fermée » (l.110) | Remplacer le sujet « reprise » par « plan révisé » ; sans « · aujourd'hui », car il n'expire pas |
| B-7 | Component Patterns, nouvelle ligne « Sheet Révision recommandée » | « Deux réponses. "Revoir le plan" lance la génération ; le Plan courant continue. "Fermer", comme le glissement et le tap sur le voile, vaut réponse définitive pour cet épisode : pas de ligne "Proposition en attente". Quitter l'app sans répondre n'est pas une réponse. Un nouvel épisode peut la rouvrir. » |
| B-8 | Component Patterns, nouvelle ligne « Bouton "Revoir le plan" » | « Plan actuel, Plan *actif* seulement, avec ou sans recommandation. Génération puis relecture ; rien ne change avant "Valider le plan". » |
| B-9 | « Proposition : échéance et refus » (l.233, 236) | Ligne 1 : « Imprévu, surmenage, demande à l'IA ». Nouvelle ligne : « Plan révisé · Aucune échéance, revérifié à la validation · Plan inchangé ». Supprimer la phrase « Reprise : le bouton principal est "Voir la reprise"… » |
| B-10 | « Plan proposé : contenu et décision », « Refuser » (l.226) et microcopie « Reprise — refus » (l.108) | « Pour une reprise, elle propose aussi "Ne pas reprendre maintenant" ; pour une autre révision, "Garder mon plan actuel". Le Plan reste dans son état. » |
| B-11 | State Patterns › Plan, « 14 jours sans Course, Plan *actif* » (l.323) | Titre « Révision recommandée, Plan *actif* ». Texte : « Au moins 14 jours sans Course, ou au moins la moitié des Séances manquées sur 14 jours (3 prévues au minimum), ou 3 Séances non respectées d'affilée. Une fois par épisode ; le Plan ne change pas sans validation. Si l'arrêt atteint 14 jours, la révision démarre en Mode Reprise. » |
| B-12 | Interaction Primitives, ordre des sheets (l.346) | « …puis : Imprévu, révision recommandée, plan révisé, surmenage, Seuil d'allure, demande à l'IA. » |

### Plan proposé et révision laissés en attente

| # | Endroit | Texte proposé |
|---|---|---|
| B-13 | Tableau des boutons, « Valider le plan » (l.225) et « Décider plus tard » (l.227) | Valider : « Revérification, puis Plan *actif* + Publication → Accueil. Si le Plan n'est plus à jour : rien n'est activé, la raison s'affiche avec "Régénérer". » Plus tard : « Un Plan *proposé* affiche "Plan proposé à relire" ; un plan révisé passe en "Proposition en attente" et le Plan courant garde son état. » |
| B-14 | State Patterns › Plan, nouvelle ligne « Plan proposé ou révisé plus à jour » ; compléter *proposé* (l.318) | « Séance déjà passée, garde-fou de sécurité non respecté, ou Course courue qui change le constat d'arrêt : bannière en haut de l'écran dès l'ouverture, "Régénérer" remplace "Valider le plan". Les Consignes sont conservées. Jamais de régénération d'office. Une Course sans impact ne change rien. Un nouveau Seuil d'allure met les allures à jour sans régénérer. » |
| B-15 | Microcopies, nouvelles lignes | « Ce plan n'est plus à jour : sa première séance est passée. » · « Ce plan n'est plus à jour : ta course de mardi change le point de départ. » · « Ce plan n'est plus à jour : la sortie longue dépasserait ta limite de sécurité. » + « Régénérer » |
| B-16 | Échec de génération (l.317) | Remplacer « **Reprise** » par « **Révision ou reprise** » ; ajouter « La recommandation ne revient pas : relance depuis "Revoir le plan". » |

### Seuil d'allure

| # | Endroit | Texte proposé |
|---|---|---|
| B-17 | Formulaire Profil coureur (l.192), après la règle de correction | « La correction s'applique sans proposition et remplace celle qui serait en attente. L'app ne propose un autre seuil qu'après un nouveau meilleur effort ou à la revue périodique. En Mode Reprise, la valeur saisie est prise telle quelle. » Microcopie : « Tes séances changent à partir de demain. » |
| B-18 | Échéance et refus (l.234) ; Flux 6, Échec (l.458) | « Allures actuelles gardées. Nouvelle proposition seulement après un nouveau meilleur effort ou à la revue suivante. » |

### Chiffres masqués, notes, arrêt, import

| # | Endroit | Texte proposé |
|---|---|---|
| B-19 | « Tes données » (l.172) et Section de semaine (l.188) | « Dans une liste, une Course sans Ressenti apparaît sans chiffres ("Ressenti à donner"). Les records, volumes et tendances l'ignorent jusque-là. » |
| B-20 | Notes perso (l.177) | « Une note par Course, rattachée ou libre. » Pas de champ avant la Course |
| B-21 | « Arrêter le plan » (l.202) et microcopie « Arrêter — attente » (l.142) | « Si intervals.icu ne répond pas, l'arrêt a lieu quand même. » Microcopie : « intervals.icu ne répond pas. Ton plan est arrêté ; le bilan porte sur les courses déjà reçues. » Vaut aussi pour « Annuler le plan » dans Blessé |
| B-22 | Premier import (l.302) | « Pendant l'import, les records portent sur l'historique déjà reçu. » |
| B-23 | Information de synchro (l.307) et sa microcopie | « Zones FC modifiées : appliquées au prochain plan ou à la prochaine révision. » |
| B-24 | Bloc : cible et verdict (l.209) | Selon A-8 : « ≈ 5:30–5:50 /km » |
| B-25 | Flux 5, Échec (l.448) | Tant que A-1 n'est pas corrigé : « ouvrir HealthFit **puis l'app** le soir de l'Épreuve l'évite ». Après correction, la phrase actuelle redevient vraie |
| B-26 | Flux 3, étape 6 et Échecs (l.424, 426) | Ajouter : « S'il tarde à valider, l'app peut lui demander de régénérer. » |
| B-27 | Foundation, Glossaire (l.24) | Ajouter « Révision recommandée » |
| B-28 | Questions ouvertes (l.464-470) | Remplacer les cinq points par : « Traités en architecture le 13/12 (AD-2, AD-4, AD-18, AD-21, AD-27). Reste l'amendement du PRD. » |

**Documents liés.** `DESIGN.md` : composant Sheet Proposition (l.702) à décliner en « Révision recommandée » sans « Refuser » ni « Décider plus tard » ; Sheet Consigne (l.704), variante « Garder mon plan actuel ». Maquettes à compléter : `key-plan-actuel.html` (bouton « Revoir le plan »), `key-plan-propose.html` (état périmé), `key-proposition.html` (fenêtre de recommandation).

## (c) Clauses du PRD à amender

| # | Clause | Formulation proposée |
|---|---|---|
| C-1 | FR-1, 1re puce | « La première synchronisation va du plus récent au plus ancien et affiche sa progression. L'utilisateur peut continuer dès que les 12 derniers mois, ou tout l'historique s'il est plus court, sont importés ; le reste arrive en arrière-plan, parfois sur plusieurs jours, sans être considéré comme une erreur. » |
| C-2 | FR-2, phrase d'introduction | Remplacer « et corrige les valeurs importées » par : « Les valeurs importées (records, FC, sommeil) sont en lecture seule : elles se corrigent dans intervals.icu. Seul le Seuil d'allure est corrigible dans l'application. » |
| C-3 | FR-6, nouvelle puce | « Un Plan proposé peut rester en attente. À l'acceptation, l'application revérifie : si une Séance est passée, si un garde-fou de sécurité physique n'est plus respecté ou si le constat d'arrêt a changé, le Plan n'est pas activé et une régénération est proposée, jamais lancée d'office. La même règle vaut pour un Plan révisé. » |
| C-4 | FR-7, 1re puce | « Accepter un Plan, après la revérification de FR-6, le rend *actif* et le publie (FR-9). » |
| C-5 | FR-8, introduction | « À l'annulation, il porte sur les faits disponibles à cette date, même si intervals.icu est indisponible. » |
| C-6 | FR-10 | « …un statut ✅ / ⚠️ pour chacun des trois volets (publication, réception des Courses, sauvegarde)… » |
| C-7 | FR-12, 1re puce | « Le Feedback n'est affiché qu'une fois le Ressenti posé. D'ici là, les chiffres de la Course sont masqués partout, listes comprises, et les records, volumes et tendances affichés l'ignorent. » |
| C-8 | FR-23, 4e puce (fin) et nouvelle puce | Fin : « Après un refus, une nouvelle proposition n'est faite qu'après un nouveau meilleur effort ou à la revue suivante. » Nouvelle puce : « L'utilisateur peut corriger le Seuil d'allure à tout moment. La correction vaut confirmation, s'applique aux Séances à partir du lendemain et compte comme la dernière estimation. » Limiter « il produit un Ajustement proposé » aux changements venus de l'application |
| C-9 | FR-18, 2 puces et nouvelle puce | « Le Plan ne bouge pas de lui-même ; le Feedback suivant et le Bilan de fin de Plan en tiennent compte. » · « Seuls un Imprévu (FR-17), le Seuil de surmenage (FR-16), une modification de l'utilisateur (FR-22), un changement du Seuil d'allure (FR-23) ou une révision acceptée (FR-24) changent le Plan. » · « **Révision recommandée** : l'application recommande de revoir le Plan après 14 jours sans Course, ou si au moins la moitié des Séances prévues sur 14 jours sont manquées (3 prévues au minimum), ou si 3 Séances d'affilée ne sont pas respectées (paramètres). Fermer la recommandation est définitif pour l'épisode en cours. "Revoir le plan" reste disponible à tout moment sur un Plan actif. » |
| C-10 | FR-24, introduction | Remplacer la 2e phrase par : « Si un Plan resté actif compte 14 jours sans Course, l'application recommande de le revoir (FR-18) ; la régénération n'est lancée que si l'utilisateur la demande, et la version proposée est en Mode Reprise. » Garder « Une reprise est toujours régénérée puis relue… » et ajouter : « Elle n'expire pas ; elle est revérifiée à l'acceptation (FR-6). » |
| C-11 | FR-19, introduction et 2e puce | Ajouter : « L'utilisateur peut remettre sa décision à plus tard : la proposition ne se rouvre pas seule. Imprévu, surmenage et demande à l'IA expirent à la fin du jour ; Seuil d'allure et Plan révisé n'expirent pas. » 2e puce : « Reprendre après une blessure, revoir le Plan ou régénérer… » |
| C-12 | FR-22, Concurrence | « …est revérifiée contre le Plan courant au moment de sa confirmation ; si son contenu change, la nouvelle version est montrée avant d'être appliquée. Une demande à l'IA périmée est à refaire. » |
| C-13 | FR-14, 3e et 4e puces | Préciser : « avis indisponible » pour un texte rejeté 3 fois, « erreur d'analyse » pour une panne ; « Relancer » existe dans les deux cas, dans les mêmes limites |
| C-14 | FR-20 | Ajouter : « L'accueil signale une proposition en attente ou un Plan proposé à relire. » |
| C-15 | §2 Glossaire | Ajouter : « **Révision recommandée** : la recommandation de revoir un Plan actif après un arrêt ou quand les Séances ne suivent plus le Plan (FR-18). » |
| C-16 | §8, « Ce n'est pas un réajustement continu » | « …seulement sur Imprévu, au Seuil de surmenage, sur changement du Seuil d'allure confirmé, ou à la demande de l'utilisateur ; une révision recommandée ne change rien sans son accord. » |
| C-17 | NFR-4 et SM-C1 | NFR-4 : ajouter les révisions à la base de calcul (nombre à fixer). SM-C1 : dire si une révision acceptée compte comme Ajustement (**à trancher par Badr**) |
| C-18 | §12, introduction et Q5 | Q5 est close depuis la mise à jour UX du 13/12 ; retirer « Seule Q5 demande une mise à jour de l'UX » |
| C-19 | §13.19 et §16.6 | Marquer « précisé par §17 » et créer « §17 Arbitrages validés (13/12, après la mise à jour UX) » avec les décisions du jour |

## Ordre conseillé

1. Corriger A-1 et A-2 dans le spine (A-2 après accord de Badr), ainsi que l'étape de sortie du Mode Reprise.
2. Compléter A-6, A-7, A-9 et A-10.
3. Amender le PRD, puis EXPERIENCE.md, DESIGN.md et les maquettes.
