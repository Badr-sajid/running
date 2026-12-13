---
title: running — EXPERIENCE
name: running
status: final
updated: 2026-12-14
sources:
  - _bmad-output/planning-artifacts/prds/prd-running-2026-11-20/prd.md
  - _bmad-output/planning-artifacts/prds/prd-running-2026-11-20/addendum.md
  - _bmad-output/planning-artifacts/architecture/architecture-running-2026-11-22/ARCHITECTURE-SPINE.md
  - _bmad-output/planning-artifacts/briefs/brief-running-2026-11-18/brief.md
---

# running — Experience Spine

**En cas de conflit, ce document prime sur les maquettes.** Maquettes promues dans [`mockups/`](mockups/) ; liens au fil des sections ci-dessous.

## Foundation

- **Forme** : PWA mobile-first sur iPhone (NFR-1), ajoutée à l'écran d'accueil, servie derrière Tailscale. Aucune app native, aucun écran Apple Watch (la montre affiche les Séances via HealthFit).
- **Utilisateur** : une seule personne, Badr. **Pas de login en v1** (NFR-6) ; l'onboarding demande seulement un prénom.
- **Notifications** : aucune en v1. Tout se passe à l'ouverture et sur rafraîchissement manuel (FR-11).
- **Thème** : mode clair uniquement en v1. **Unités** : km et min/km (allure en `m:ss /km`), FC en bpm, virgule décimale française.
- **Système UI** : aucun ; conventions iOS (barre d'onglets en bas, sheets qui montent du bas, retour en haut à gauche). `DESIGN.md` est la référence d'identité visuelle ; ce document décrit le comportement. Les tokens sont cités sous la forme `{colors.primary}`.
- **Glossaire** : celui du PRD § 2, repris tel quel (Profil coureur, Objectif, Plan, Séance, Bloc, Course, Ressenti, Conformité, Feedback, Imprévu, Ajustement, Bilan de fin de Plan, Consigne, Publication, Seuil d'allure, Mode Reprise, Seuil de surmenage, Ligne de base, Révision recommandée…). L'**Épreuve** est la compétition visée, jamais « ta course » ; dans le Plan, c'est une Séance « Épreuve » posée par l'app. L'**allure de course** est celle du chrono visé, ou du chrono réaliste s'il est jugé irréaliste. « **Course libre** » est le libellé affiché d'une Course non planifiée.
- **Textes produits par le backend** (AD-7, AD-12, AD-13) : garde-fous, raisons, chrono irréaliste et protocoles viennent de gabarits backend. Les microcopies de ce document en sont la spécification ; le front ne recalcule aucune règle. L'allure approximative d'un Bloc ciblé en FC est aussi fournie par le backend.

## Information Architecture

Barre de 4 onglets : **Accueil · Plan · Synchro · Profil**. Une seule sheet à la fois ; pile de navigation de 2 niveaux maximum sous un onglet.

**Onglet Plan = hub** de trois entrées : **Plan actuel** · **Historique** · **Profil coureur**. Le **Bilan de fin de Plan** est une sous-page de l'onglet (**Plan › Bilan**), atteinte depuis une carte « Bilan de ton plan » en haut du hub (affichée tant qu'aucun Plan n'est *proposé*, *actif* ou *suspendu*), et depuis chaque ligne d'Historique. *(v1.2, plus tard : « Plans à venir » — enchaînement de saisons. Non construit en v1.)*

### Inventaire des surfaces

| Surface | Accès | Contenu / rôle | FR / NFR |
|---|---|---|---|
| Bienvenue — prénom | 1re ouverture | Saisie du prénom, rien d'autre | NFR-6 |
| Import de l'historique | Onboarding | « Importer ton historique » depuis intervals.icu, progression visible ; « Continuer » dès que les 12 derniers mois, ou tout l'historique s'il est plus court, sont là ; le reste arrive en arrière-plan ; en cas d'erreur, cause et « Réessayer » sur place | FR-1 |
| Profil coureur — complément — [maquette](mockups/key-seuil-allure.html) | Onboarding, puis Plan › Profil coureur | Valeurs importées en lecture seule, **Seuil d'allure à confirmer ou corriger**, blessures actuelles et passées, disponibilités par jour, jour de la sortie longue, périodes d'indisponibilité ; « Valider mon profil » | FR-2, FR-3, FR-23 |
| Nouvel Objectif — [maquette](mockups/key-nouvel-objectif.html) | Onboarding, Accueil sans Plan, Plan actuel, Bilan | Saisie de l'Objectif : distance, chrono, Épreuve ou date cible, date (obligatoire), nombre de Séances par semaine au maximum, disponibilités (celles du Profil), Objectifs secondaires (texte libre) ; « Créer mon plan » | FR-4, FR-7 |
| Génération en cours — [maquette](mockups/key-plan-propose.html) | Après Objectif ou Consigne | Plein écran, étapes cochées, attente visible < 2 min | FR-5, NFR-9 |
| Plan proposé — [maquette](mockups/key-plan-propose.html) | Fin de génération ; « Reprendre » ; « Revoir le plan » ; ligne « Proposition en attente » pour un plan révisé | Plan (ou reprise du même Plan) à valider ou refuser avant toute Publication | FR-5, FR-6, FR-24 |
| Sheet Consigne — [maquette](mockups/key-plan-propose.html) | « Refuser » | Consigne obligatoire puis régénération | FR-6 |
| Échec de génération | Après 3 tentatives, ou panne | Cause (garde-fou violé ou erreur technique) et issue adaptée (voir State Patterns › Plan) ; rien n'est publié | FR-5 |
| Confirmation de remplacement | Tap sur « Valider le plan » quand un autre Plan est *actif* ou *suspendu* | L'ancien Plan reste en place jusqu'à cette confirmation, puis passe *annulé* | FR-7 |
| **Accueil** — [maquette](mockups/key-accueil.html) | Onglet | Salutation, carte « Séance du jour », ligne « Dernier feedback », progression de la semaine, compte à rebours de l'Objectif, bouton calendrier ; ligne « Proposition en attente » si besoin | FR-20 |
| **Détail Séance** — maquettes [avant la Course](mockups/key-empechement.html), [après](mockups/key-seance-detail.html) | Carte Séance du jour, ligne de Séance du Plan, ligne « Dernier feedback » | But en une ligne, sensations attendues, liste des Blocs ; après la Course : « Mon avis (IA) », « Tes données », Conformité Bloc par Bloc, graphes, « Mes notes » | FR-13, FR-14, FR-15, FR-21 |
| **Détail d'une Course libre** | Ligne « Course libre » de la semaine (Plan actuel) ; « Dernier feedback » (Accueil), seul accès sans Plan actif | Détail Séance sans but, sensations ni Blocs prévus : avis global, « Tes données », graphe, « Mes notes » | FR-12, FR-13, FR-14 |
| Sheet Ressenti — [maquette](mockups/key-seance-detail.html) | Toute Course reçue après la validation du Profil, rattachée ou libre, avec ou sans Plan actif | 😌 facile · 😐 normal · 🥵 dur | FR-12 |
| Sheet Rattachement | Course la veille ou le lendemain d'une Séance non réalisée, ou Course du jour de moins de la moitié de la distance prévue | « C'est ta séance de … ? » — confirmer d'un tap | FR-11 |
| **Plan › Plan actuel** — [maquette](mockups/key-plan-actuel.html) | Hub Plan, bouton calendrier | Le Plan en cours semaine par semaine, avec ses actions selon l'état (Empêchement, Modifier, Revoir le plan, Reprendre, Nouvel objectif, Arrêter) | FR-5, FR-7, FR-17, FR-19 |
| Sheet Empêchement — [maquette](mockups/key-empechement.html) | Plan actuel ; Détail de la Séance du jour (raccourci) | Dernière minute / Malade / Blessé, une question au plus, signaux d'alarme si besoin, proposition + confirmation | FR-17, FR-19 |
| Sheet Modifier — [maquette](mockups/key-plan-actuel.html) | Plan actuel | 3 modes : Déplacer · Modifier à la main · Demander à l'IA | FR-22, FR-19 |
| Sheet Proposition — [maquette](mockups/key-proposition.html) | Ouverture de l'app ; ligne « Proposition en attente » (Accueil) | Imprévu, plafond dépassé, surmenage, Seuil d'allure, demande à l'IA : pourquoi, Séances touchées ; confirmer / refuser, ou fermer pour décider plus tard | FR-16, FR-18, FR-19, FR-23 |
| Sheet Révision recommandée | Ouverture de l'app, une fois par épisode | Recommande de revoir le Plan après un arrêt, ou quand les Séances ne suivent plus le Plan ; raison en une ligne ; « Revoir le plan » ou « Fermer » | FR-18, FR-24 |
| **Plan › Historique** — [maquette](mockups/key-bilan.html) | Hub Plan, Bilan | Anciens Plans (*terminé*, *annulé*), du plus récent au plus ancien ; chaque ligne ouvre son Bilan | FR-8 |
| **Plan › Bilan** (Bilan de fin de Plan) — [maquette](mockups/key-bilan.html) | Carte « Bilan de ton plan » (hub Plan), ligne d'Historique, « Voir ton bilan » (Accueil) | Résumé chiffré du Plan, sans IA (voir Blocs du Bilan) ; « Définir un nouvel objectif » | FR-8 |
| **Plan › Profil coureur** | Hub Plan | Infos, blessures, disponibilités ; performances : records, CTL (indicative), FC au repos, durée de sommeil et leurs tendances ; Seuil d'allure ; suivi du surmenage ; édition | FR-2, FR-3, FR-16 |
| **Profil coureur › Seuil d'allure** — [maquette](mockups/key-seuil-allure.html) | Ligne « Seuil d'allure » | Valeur en vigueur et date, puis historique des changements : date, valeur, raison en une ligne ; « Corriger » | FR-3, FR-23 |
| **Synchro** | Onglet | État de la synchro : publication, réception des Courses, sauvegarde, messages d'information (pas d'historique ni de journal) ; « Resynchroniser » (voir State Patterns › Synchronisation) | FR-10, FR-1, NFR-7 |
| **Profil** | Onglet | Prénom, suivi du coût IA du mois | NFR-4 |
| Feedbacks récents | Plan actuel (Séances *réalisées* de la semaine), ligne « Dernier feedback » sous la carte Séance du jour (Accueil) | Tap → Détail Séance | FR-20 |

## Voice and Tone

Français, **tutoiement**, coach chaleureux et bref : motivant et réaliste, jamais flatteur ; chaque affirmation cite un chiffre mesuré ou un Ressenti (PRD § 7). L'app parle à la première personne dans « Mon avis (IA) » uniquement.

| Faire | Ne pas faire |
|---|---|
| « Salut Badr » | « Bon retour parmi nous, champion ! 🎉 » |
| « Pourquoi cette séance — des répétitions courtes à 4:05 /km pour gagner en vitesse avant les séances à allure marathon. » | « Séance générée par notre algorithme intelligent. » |
| « Comment tu l'as sentie ? » (Ressenti) | « Veuillez évaluer votre séance. » |
| « Analyse en cours… Je regarde tes 800 m un par un. » | « Chargement… » |
| « Point fort : 5 répétitions sur 6 dans la cible (4:04 de moyenne). » | « Super séance, bravo ! » (compliment sans chiffre) |
| « Avis indisponible pour cette séance. Tes données restent justes. » | « L'IA a planté. » |
| « manquée » | « Tu as raté ta séance ! » |
| « Plan impossible : la sortie longue dépasserait de plus de 10 % ta plus longue sortie des 30 derniers jours. » | « Impossible de générer le plan. » |
| Une ligne de raison par décision (NFR-5). | Paragraphes d'explication, jargon non expliqué. |
| « Sortie longue à 24 km : +20 % au lieu de 10 % max. » | « Action non autorisée. » |
| « Allégé car 🥵 ×3 et FC au repos au-dessus de ta normale depuis 7 jours. » (l'écart mesuré) | « Tu es en surmenage. » (un seuil présenté comme un fait) |
| « Consulte un professionnel de santé avant de reprendre. » (orienter) | « C'est sûrement une fracture de fatigue. » (diagnostiquer) |
| Une décision se justifie par une allure, une FC, un Ressenti, un volume. | Citer la CTL ou une tendance indicative comme raison d'une décision (NFR-10). |

### Microcopies validées

Dans l'ordre du parcours.

| Où | Texte |
|---|---|
| Import de l'historique | « Je récupère d'abord tes 12 derniers mois. Le reste arrive ensuite, parfois sur plusieurs jours : tu peux continuer. » |
| Import — panne | « L'import s'est arrêté : clé intervals.icu refusée. » + « Réessayer » |
| Profil — Seuil d'allure | Libellé « Seuil d'allure (min/km) » ; aide « Estimé sur tes 16 dernières semaines. L'allure que tu peux tenir longtemps en restant régulier. Confirme-la ou corrige-la : toutes tes allures en dépendent. » ; si 16 semaines ne suffisent pas : « Estimé sur tes 12 derniers mois. … » |
| Profil — seuil hors bornes | « Cette allure paraît impossible. Vérifie les minutes et les secondes. » |
| Profil — zones FC inutilisables | « Tes zones FC d'intervals.icu ne conviennent pas : il m'en faut au moins cinq. Corrige-les dans intervals.icu, puis rafraîchis. » |
| Profil — modifié pendant un Plan | « Pris en compte à la prochaine révision. » |
| Profil — estimation impossible | « Pas assez de courses récentes pour l'estimer. Saisis ton seuil pour continuer. » |
| Profil — bouton désactivé | « Saisis ton Seuil d'allure pour continuer. » |
| Profil — blessures | « Pris en compte pour construire ton plan. Une douleur aujourd'hui ? Passe par Empêchement › Blessé. » |
| Nouvel Objectif — sous-titre | « Ton plan ira jusqu'à la date de ton objectif. » |
| Nouvel Objectif — aides | « Soit 4:57 /km de moyenne. » · « 20 semaines de préparation. » · « Repris de ton Profil coureur : changer ici le change aussi là-bas. » · « 4 séances par semaine au maximum. » · « Pris en compte pour construire ton plan. » |
| Nouvel Objectif — chrono irréaliste (exemple : 3 h 10 visé) | « ⚠️ Chrono jugé réaliste : 3 h 20 — d'après ton semi en 1 h 44 (septembre 2026). Ces équivalences sont souvent optimistes et leur base scientifique est faible. » + « Garder mon chrono » |
| Nouvel Objectif — date refusée | « Trop proche : il faut au moins 4 semaines de plan. Choisis une date à partir du 13 décembre. » |
| Nouvel Objectif — bouton désactivé | « Corrige la date pour continuer. » |
| Nouvel Objectif — type de date | « C'est une épreuve » (« Ton plan finira par un affûtage. ») · « Date cible » |
| Nouvel Objectif — après une blessure sérieuse | « Consulte un professionnel de santé avant de reprendre. » (rappel, non bloquant) |
| Génération — attente | « Tu peux fermer l'app. » |
| Génération — panne | « Je n'ai pas pu préparer ton plan. » + « Réessayer » |
| Plan proposé — titre | « Ton plan est prêt » |
| Plan proposé — Méthode | « Daniels : la majorité de ton temps en endurance facile. Les études montrent peu d'écart entre les méthodes. » |
| Plan proposé — dernier Bilan | « Ton dernier plan : 94 % du volume tenu, 86 % de conformité. Celui-ci part de là. » |
| Plan proposé — sortie | « Décider plus tard » ; Accueil : « Plan proposé à relire » |
| Plan proposé — allure de course | « Allure de course : 4:44 /km, celle de ton chrono réaliste (3 h 20). » |
| Plan proposé — modifications perdues | « Ton déplacement du 4 déc. n'est pas conservé. » |
| Plan proposé — abandon | « Abandonner ce plan » |
| Plan proposé — plus à jour | « Ce plan n'est plus à jour : sa première séance est passée. » · « … : ta course de mardi change le point de départ. » · « … : la sortie longue dépasserait ta limite de sécurité. » · « … : ton plan a changé depuis. » + « Régénérer » |
| Plan proposé — Mode Reprise | « Ton plan démarre en Mode Reprise : 16 jours sans course. Allures réduites, première semaine à moitié volume au plus. » |
| Sheet Consigne — titre | « Qu'est-ce qui ne va pas ? » |
| Reprise ou révision — date trop proche | « Ta date est trop proche pour reprendre. » + « 16 jours sans course et moins de 4 semaines avant le 4 avril. » → « Nouvel objectif » / « Arrêter le plan » |
| Plan suspendu — date dépassée | « La date de ton objectif est passée. Ton plan est arrêté. » + « Voir ton bilan » / « Définir un objectif » |
| Attente de l'Épreuve | « J'attends ta dernière course » + « Ouvre HealthFit pour l'envoyer, puis rafraîchis. Je fais ton bilan ensuite, au plus tard le 8 avril. » |
| Reprise — refus | « Ne pas reprendre maintenant » ; autre révision : « Garder mon plan actuel » |
| Confirmation de remplacement | « Remplacer ton plan actuel ? » + « Il sera annulé et ses séances à venir retirées de ta montre. » → « Remplacer » / « Garder mon plan actuel » |
| Accueil — proposition fermée | « Proposition en attente » + son sujet (« allures », « allègement », « séances trop longues », « plan révisé », « empêchement », « ta demande ») + « · aujourd'hui » si elle expire le soir |
| Séance *en attente de la course* | « Pas encore de course. Ouvre HealthFit pour l'envoyer, puis rafraîchis. » + « Rafraîchir » |
| Sheet Rattachement | « C'est ta séance de jeudi ? » · Course trop courte : « C'est ta séance d'aujourd'hui ? » + « Ta course est bien plus courte que prévu. » (sans chiffre) |
| Sheet Ressenti — titre | « Comment tu l'as sentie ? » |
| Sheet Ressenti — sous-titre | « Ta course est arrivée. Ton ressenti d'abord, les chiffres ensuite. » |
| Sheet Ressenti — rappel | « Un seul choix, il ne pourra plus être modifié. » |
| Sheet Ressenti — envoi impossible | « Ton ressenti n'a pas pu être envoyé. » + « Réessayer » / « Plus tard » |
| Mon avis (IA) — erreur d'analyse | « Je n'ai pas pu analyser ta course. Tes données restent justes. » + « Relancer » / « Arrêter l'analyse » |
| Contexte de la Course | « 24 °C pendant la course » · « Température non disponible » · « Jugé sur l'allure brute : pas d'allure ajustée à la pente. » |
| Sortie longue — dérive | « Ta FC monte sur le dernier tiers : c'est normal, ça ne compte pas dans le verdict. » |
| Bloc FC de moins de 5 min | « non jugé : trop court pour ta FC » |
| Mes notes — rappel | « Pour toi seul, jamais envoyé à l'IA. » |
| Mes notes hors ligne | « Disponible une fois reconnecté. » |
| Sheet Modifier — sous-titre | « Chaque changement est revérifié, puis republié sur ta montre. » |
| Volume hebdomadaire dépassé | « Volume de la semaine 5 : +14 % par rapport à la semaine 3, dernière semaine non allégée. » |
| Demande à l'IA périmée | « Ton plan a changé entre-temps. Refais ta demande. » |
| Demande à l'IA — attente / panne | « Je regarde ta semaine… » · « Je n'ai pas pu répondre. Ton plan n'a pas changé. » + « Réessayer » |
| Demande à l'IA — plusieurs semaines | « Je ne peux modifier qu'une semaine à la fois. Dis-moi laquelle. » |
| Demande à l'IA — ajout ou suppression | « Je ne peux ni ajouter ni supprimer une séance. Pour en annuler une, passe par Empêchement. » |
| Demande à l'IA — changement d'Objectif | « Pour changer d'objectif, passe par Plan actuel › Nouvel objectif. » |
| Demande à l'IA — pas compris | « Je n'ai pas compris. Précise la séance ou la semaine, et ce que tu veux changer. » |
| Plafond dépassé — proposition | Titre « Raccourcir tes prochaines sorties ? » + « Sans ta sortie longue de dimanche, celle du 24 dépasserait de 20 % ta plus longue sortie des 30 derniers jours. » |
| Plafond dépassé — après refus | « ⚠️ +20 % au lieu de 10 % max. » |
| Empêchement — titre | « Qu'est-ce qui t'empêche ? » |
| Dernière minute — question | « Footing 8 km d'aujourd'hui : annuler ou déplacer ? » |
| Malade — question | « Fièvre ou symptômes sous le cou ? » + « Toux grasse ou poitrine encombrée, courbatures généralisées, troubles digestifs. » → « Oui » / « Non » |
| Malade — titre de la proposition | « 5 jours sans course, puis reprise progressive » |
| Malade — signaux d'alarme | « Douleur dans la poitrine, palpitations, essoufflement anormal : arrête tout effort et consulte un médecin. Si c'est intense ou si ça dure, appelle le 15 ou le 112. » |
| Malade, « Non » — proposition | « Séance allégée aujourd'hui » + « Symptômes au-dessus du cou seulement : footing raccourci d'un tiers, puis endurance. Reprise normale le 19 janvier. » ; action secondaire « Annuler plutôt la séance » |
| Blessé — question | « Comment est la douleur ? » → « **Forte ou gênante** — un seul signe suffit : osseuse, présente à la marche, qui modifie ma foulée, ou au-dessus de 5/10 » / « **Légère** : 5/10 au plus, sans changer ma foulée » / « **Autre** : choisir, suspendre ou annuler le plan » |
| Blessé — douleur sérieuse | « Ton plan passe en pause. Consulte un professionnel de santé avant de reprendre. » |
| Blessé léger — proposition | « Plan allégé » + « Douleur légère : 30 % de moins, sans intensité, jusqu'au 21 janvier. Si la douleur dure, redis-le-moi. » |
| Blessé, « Autre » | « Suspendre ou annuler le plan ? » → « Suspendre le plan » / « Annuler le plan » |
| Proposition — Seuil d'allure | Titre « Tes allures deviennent plus rapides » + « 4 s/km de mieux à partir de demain : nouveau meilleur 5 km (22:10). » (à la baisse : « Tes allures deviennent plus lentes ») |
| Révision recommandée | Titre « Revoir ton plan ? ». « 16 jours sans course. Je te conseille de revoir ton plan pour reprendre en douceur. » · « 4 séances manquées sur 7 en deux semaines. Je te conseille de revoir ton plan. » · « Tes 3 dernières séances sont hors cible. Je te conseille de revoir ton plan. » + « Revoir le plan » / « Fermer » |
| Révision recommandée — rappel | « Si tu fermes, je ne te le redemanderai pas pour cette période. « Revoir le plan » reste dans Plan actuel. » |
| Seuil d'allure — corriger | « Tes séances changent à partir de demain. » |
| Course sans Ressenti, dans une liste | « Ressenti à donner » |
| Proposition — fermer | « Décider plus tard » |
| Proposition — échéance | « À décider aujourd'hui » · trop tard : « Cette proposition a expiré. Ton plan n'a pas changé. » |
| Proposition recalculée | « Ton plan a changé entre-temps. Voici la proposition à jour. » |
| Surmenage — proposition | « Semaine allégée » + « 20 % de moins, tout en endurance, jusqu'au 19 déc. » (deux signaux : « 40 % de moins ») |
| Surmenage observé | « Signes de fatigue le 12 déc. : 🥵 ×3 et FC au repos au-dessus de ta normale. Observé seulement, ton plan ne change pas. » |
| Ligne de base incomplète | « Ligne de base en construction : 12 jours sur 28. Pas encore utilisée. » |
| Arrêter — attente / panne | « Je récupère tes dernières courses avant de faire ton bilan… » · « intervals.icu ne répond pas. Ton plan est arrêté ; le bilan porte sur les courses déjà reçues. » |
| Bilan — titre / pied | « Bilan de ton plan » · « Ton prochain plan partira de ce bilan. » |
| Bilan — chrono | « Visé 3 h 29 · réalisé 3 h 27 à ta montre » · date cible sans effort : « pas de chrono » |
| Historique — sous-titre | « Touche un plan pour revoir son bilan. » |
| Réussite | « Plan mis à jour. » |
| Action impossible (erreur) | « Rien n'a été enregistré. Réessaie. » |
| Serveur injoignable | « Serveur injoignable — vérifie Tailscale. Données de 18 h 12. » |

### Libellés de la Matrice (FR-15)

Repris du PRD, affichés en une ligne « État du jour — … » sous l'en-tête du Détail Séance. Formulation **provisoire, ajustable à l'usage**.

| | 😌 | 😐 | 🥵 |
|---|---|---|---|
| **Respectée** | marge, en progrès | dans le Plan | à la limite, à surveiller |
| **Non respectée** | Séance mal calibrée ou trop prudente | exécution à revoir | fatigue probable |

**Ressenti seul** : sans Conformité évaluable (Course libre, ou tours ≠ Blocs), il n'y a pas de case de Matrice. La ligne devient « État du jour — 🥵 dur · non comparé au plan ».

## Component Patterns

Comportement uniquement ; le visuel est décrit dans `DESIGN.md` § Components.

| Composant | Où | Règles de comportement |
|---|---|---|
| Barre d'onglets | Partout sauf onboarding, Génération en cours, Plan proposé et sheets | 4 onglets ; nouveau tap sur l'onglet actif = retour en haut de sa pile. Point d'alerte sur Synchro en cas d'erreur de synchro, annoncé « Synchro, erreur de synchro ». |
| Carte Séance du jour | Accueil | Unique (FR-20). Tap n'importe où ou « Voir le détail » → Détail Séance (un seul arrêt VoiceOver : « Voir le détail, Fractionné 6×800 m »). Contenu selon l'état (voir State Patterns). Jour sans Séance : carte « Repos » + prochaine Séance ; « Voir le détail » ouvre cette prochaine Séance. |
| Bouton icône calendrier | Accueil | → Plan › Plan actuel, semaine courante dépliée. |
| Progression de la semaine | Accueil | Lecture seule ; un segment par Séance, allumé quand elle est *réalisée*. |
| Ligne « pourquoi » | Carte Séance, Plan proposé, propositions d'Ajustement | Toujours une ligne (NFR-5). Jamais tronquée sans moyen de la lire en entier. |
| Carte « Mon avis (IA) » | Détail Séance | Apparaît seulement après le Ressenti (FR-12). Exactement 3 parties : Point fort · À améliorer · Pour la suite (FR-14). Si la Séance est non respectée, l'avis dit aussi ce qui a manqué et comment faire mieux. Épreuve : chrono visé et chrono réalisé, sans note. Course libre ou sans Plan actif : avis global, sans le rôle dans le Plan ni l'Objectif. |
| « Tes données » | Détail Séance | 1 chiffre principal + 2 secondaires (FR-14), visuellement séparés de l'avis ; masqués tant que le Ressenti n'est pas posé, **comme sur tous les autres écrans** (Plan actuel, Profil coureur, Accueil, Bilan ; AD-23) : dans une liste, la Course apparaît sans chiffres (« Ressenti à donner »), et records, volumes et tendances l'ignorent jusque-là. Une tendance (FC à allure comparable, découplage) porte la mention « tendance » : elle n'entre jamais dans un verdict. Lien « Voir dans intervals.icu ». |
| Ligne de Bloc | Détail Séance | Avant la Course : Bloc, durée ou distance, cible (FR-21). Après : réalisé + verdict, en mot et icône (FR-13). Cible affichée et calcul du verdict : voir « Bloc : cible et verdict ». |
| Sensations attendues | Détail Séance, sous le but | Une ligne par Séance, avant la Course (« Tu dois pouvoir parler en phrases complètes. ») ; après la Course, but et sensations sont rappelés en tête de « Bloc par Bloc ». Absente de la carte d'Accueil et des Courses libres (FR-21). |
| Contexte de la Course | Détail Séance, au-dessus de « Bloc par Bloc » | Température, ou « Température non disponible » ; signale l'allure brute si l'allure ajustée manque. Informatif, ne change pas le verdict (FR-13). |
| Carte graphe | Détail Séance, sous « Tes données » | Lecture seule, pas d'interaction en v1 ; texte alternatif résumant la série. Sortie longue : **deux graphes empilés**, FC puis allure, chacun avec son titre. |
| Notes perso | Bas du Détail Séance | Texte libre « Mes notes », jamais envoyé à l'IA. Une note par Course, planifiée ou libre ; pas de champ avant la Course (la maquette « avant la Course » est à corriger). Enregistrement automatique à la sortie du champ. **Hors ligne : champ désactivé**, texte existant lisible, aucun brouillon local. |
| Sheet Ressenti | Détail Séance, Détail d'une Course libre | 3 options, un tap = choix + fermeture → « Analyse en cours… ». Non fermable sans réponse (pas de poignée, ni glisser ni tap sur le voile) ; Ressenti non modifiable ensuite. **Seule exception** : si l'envoi échoue (réseau, serveur), « Réessayer » ou « Plus tard » ; la sheet revient à la reconnexion et les chiffres restent masqués d'ici là. Le rappel « Un seul choix… » est lu avec la question, avant les options ; les taps des 500 premières millisecondes sont ignorés. Plusieurs Courses en attente : une sheet par Course, de la plus ancienne à la plus récente. |
| Sheet Rattachement | Détail Séance / Accueil | « Oui, c'est elle » / « Non, course libre » ; un tap (FR-11). **Non fermable sans réponse**, comme la sheet Ressenti : sans elle, la Course resterait sans Ressenti ni Feedback. Le rattachement se tranche **avant** le Ressenti de cette Course, qui s'ouvre juste après. |
| Sheet Empêchement | Plan actuel ; Détail de la Séance du jour (raccourci) | Raccourci visible sur la **Séance du jour** tant qu'elle n'est pas *réalisée*, sur aucune autre Séance. Après la Course, l'accès reste Plan actuel (écart assumé à FR-12). Deux taps suffisent : le raccourci, puis le type. Ensuite, une question au plus, avec « ‹ Retour ». Réponses et effets : voir « Empêchement : réponses et effets ». |
| Sheet Modifier | Plan actuel (bouton unique en tête d'écran) | Choix du mode, puis « Quelle séance ? » pour Déplacer et Modifier à la main : seules les Séances à venir sans Course rattachée sont proposées (FR-22), jamais l'Épreuve. Modes et vérifications : voir « Modifier : modes et vérifications ». |
| Plan proposé | Après génération, reprise | Plan à lire avant de décider, barre d'action **fixe à l'écran** pendant le défilement. Contenu et effet des boutons : voir « Plan proposé : contenu et décision ». |
| Étapes de génération | Génération en cours | Trois étapes (Profil lu · Méthode choisie · Garde-fous vérifiés) : faite ✓, en cours (pastille pulsante), pas commencée (point gris). VoiceOver annonce « fait » / « en cours » ; seule l'étape qui change est annoncée. Tentatives invisibles. |
| Sheet Consigne | Plan proposé | Champ obligatoire : « Régénérer » désactivé tant qu'il est vide (FR-6). Pour un Plan *proposé*, « Abandonner ce plan » le supprime sans Consigne et ramène à l'état d'avant. |
| Sheet Proposition | Ouverture, Accueil, sheets Empêchement et Modifier (IA) | Pourquoi en une ligne + Séances touchées ; « Confirmer » / « Refuser » / **« Décider plus tard »**. Elle ne se rouvre pas seule : la ligne « Proposition en attente » la rouvre. « Voir les 12 autres » étend la zone défilante et garde le focus sur la première ligne révélée. Échéances et refus : voir « Proposition : échéance et refus ». |
| Sheet Révision recommandée | Ouverture de l'app, Plan *actif* | Deux réponses. « Revoir le plan » lance la génération ; le Plan courant continue. « Fermer », comme le glissement et le tap sur le voile, vaut **réponse définitive pour cet épisode** : pas de ligne « Proposition en attente ». Quitter l'app sans répondre n'est pas une réponse. Seul un nouvel épisode peut la rouvrir (AD-30). |
| Bouton « Revoir le plan » | Plan actuel, Plan *actif* seulement | Disponible avec ou sans recommandation. Génération puis relecture ; rien ne change avant « Valider le plan ». Si une révision attend déjà, il la rouvre sans nouvelle génération ; « Reprendre » aussi. Placé sous la paire « Empêchement » / « Modifier ». |
| Ligne « Proposition en attente » | Accueil, sous « Dernier feedback » | Une seule ligne, pour la proposition la plus prioritaire ; tap → Sheet Proposition. Disparaît une fois tranchée ou expirée. |
| Suivi du surmenage | Plan › Profil coureur | Une ligne : dernier épisode observé, Ligne de base en construction, ou « Rien à signaler ». Lecture seule, jamais reprise sur l'Accueil. Le calibrage (épisodes passés à dater) se fait en ligne de commande : aucun écran en v1. |
| Section de semaine | Plan actuel, Plan proposé | Semaine courante dépliée par défaut ; les autres repliées ; tap = déplier/replier. Tap sur une Séance → Détail Séance. Semaines du lundi au dimanche. Repères : « cette semaine », « allégée », « affûtage », « reprise ». Les **Courses libres** de la semaine s'y ajoutent à leur date, avec le badge « Course libre » ; elles ne comptent pas dans la progression de la semaine. |
| Formulaire Objectif | Nouvel Objectif | Choix « C'est une épreuve » (par défaut) / « Date cible » : seule une Épreuve impose l'affûtage (FR-5). Date à moins de 4 semaines refusée dès la saisie, sous le champ, texte d'erreur qui propose la première date possible (FR-4) ; **« Créer mon plan » désactivé tant que la date est refusée** (la date seule bloque). Chrono irréaliste : bannière d'avertissement « Chrono jugé réaliste : … » + raison chiffrée et limite de la méthode, puis « Garder mon chrono » (non bloquant) ; **la bannière disparaît après « Garder mon chrono »**. Jours disponibles et **jour de la sortie longue préremplis depuis le Profil coureur** ; les modifier ici modifie le Profil. Le nombre de Séances par semaine, lui, appartient à l'Objectif : c'est un maximum. |
| Sélecteur natif | Nouvel Objectif (distance, chrono, date, jours de course par semaine) | Tap sur le champ → sélecteur natif iOS ; la valeur choisie s'affiche dans le champ, avec son aide dessous (allure moyenne, nombre de semaines). |
| Puces à choix unique | Jour de la sortie longue (Nouvel Objectif), nouveau jour (sheet Déplacer) | Un seul jour actif ; tap sur un autre jour = déplacement de la sélection. Dans « Déplacer », deux flèches mènent à la semaine précédente ou suivante ; l'API fournit les jours possibles. Pour la sortie longue, seuls les jours disponibles sont sélectionnables ; les autres sont grisés. Rôle radio pour VoiceOver. Les puces bascule (jours disponibles) restent à choix multiple. |
| Formulaire Profil coureur | Onboarding, Plan › Profil coureur | Records, FC au repos et durée de sommeil en **lecture seule** (ils viennent d'intervals.icu). **Seuil d'allure corrigible à tout moment** : à l'onboarding dans le formulaire, ensuite par « Corriger » dans Profil coureur › Seuil d'allure ; la correction suit les règles d'un changement de seuil (Séances à partir du lendemain, historique avec la raison « Corrigé par toi »). Elle s'applique sans proposition et remplace celle qui serait en attente ; l'app peut encore proposer mieux, après un nouveau meilleur effort ou à la revue périodique. « Valider mon profil » requis une fois avant tout Plan (FR-2), **désactivé tant que le Seuil d'allure est vide** ou hors bornes. Tendances : une ligne de mots, sans graphe (« 48 bpm · 50 il y a 4 semaines »). Seuil estimé sur 16 semaines, sinon sur 12 mois, sinon saisie obligatoire. |
| Ligne de liste | Hub Plan, Synchro, Profil | Tap → écran ou détail ; chevron si navigation. |
| Ligne d'Historique | Plan › Historique | 2e ligne : dates + durée, ou « arrêté en semaine 3 » pour un Plan *annulé*. Tap → **son Bilan** (Plan › Bilan). |
| Blocs du Bilan | Plan › Bilan | Lecture seule, calculés sans IA : **Chrono** (visé / réalisé) · Volume (réalisé vs prévu jusqu'à l'arrêt du Plan ; Séances réalisées sur le total, manquées, annulées avec leur raison ; Courses libres sur une ligne à part) · Conformité moyenne (Séances respectées et non respectées ; hors Courses non évaluables, dont le nombre est affiché) · Forme et records (CTL début → fin, mention « indicatif », chiffres seuls ; pas de graphe CTL en v1, peut-être plus tard) · Ressentis (répartition 😌 / 😐 / 🥵). Ligne « Historique » → Plan › Historique. Bouton principal unique « Définir un nouvel objectif ». |
| Bouton « Resynchroniser » | Synchro › Publication | Republie le Plan (FR-10) ; état « Publication… » puis ✅ / ⚠️. Désactivé, avec la raison, quand la publication est désactivée (voir State Patterns › Synchronisation). |
| Bouton « Rafraîchir » | Détail Séance *en attente de la course* ; Synchro › Réception des Courses | Équivalent visible du tirer pour rafraîchir : cherche les nouvelles Courses (FR-11). |
| Action « Nouvel objectif » | Plan actuel, en bas, au-dessus d'« Arrêter le plan » | → Nouvel Objectif (FR-7). Le Plan en cours ne change pas avant la confirmation de remplacement. |
| Bouton désactivé | Partout | Une ligne juste au-dessus dit pourquoi ; le bouton reste atteignable au VoiceOver et un tap mène au champ fautif. |
| Carte « Bilan de ton plan » | Hub Plan | Tap → Plan › Bilan. Visible tant qu'aucun Plan n'est *proposé*, *actif* ou *suspendu*. |
| Bouton « Reprendre » | Plan actuel, Accueil (Plan *suspendu*) | Seul moyen de réactiver un Plan *suspendu* (FR-17) ; passe par la génération (FR-19) et la relecture ; **refuser laisse le Plan *suspendu***. Après 14 jours sans Course : Mode Reprise. |
| « Arrêter le plan » | Plan actuel, **en bas de la liste** (loin des actions courantes) | Confirmation → synchro préalable (état d'attente, voir Microcopies) → Plan *annulé*, Séances à venir retirées d'intervals.icu, Bilan calculé (FR-8). Si intervals.icu ne répond pas, l'arrêt a lieu quand même. |

### Bloc : cible et verdict

| Type de Bloc | Cible affichée | Verdict |
|---|---|---|
| Fractionné, tempo, seuil, allure de course | Allure | Sur l'allure ajustée à la pente, avec une tolérance de ±5 s/km autour de la plage affichée : 4:12 pour une cible 4:00–4:10 est « respecté » |
| Tout le reste : footing, sortie longue, échauffement, récupération, retour au calme | FC, avec l'allure approximative en indication (« ≈ 5:40 /km »), dans le Détail Séance seulement | Sur le % de temps dans la zone, affiché après la Course. **Bloc de moins de 5 min : affiché, « non jugé », hors de la note.** Bloc de plus de 60 min : sur ses deux premiers tiers ; la dérive de fin est affichée à titre indicatif |
| Épreuve | Allure de course | Aucun : chrono visé / chrono réalisé |

Si les tours ne correspondent pas aux Blocs : pas de verdict par Bloc, mais la bannière « Analyse globale : les tours de ta montre ne correspondent pas aux blocs prévus ». Course libre : pas de verdict par Bloc non plus.

### Plan proposé : contenu et décision

De haut en bas :

1. **Mode Reprise**, s'il s'applique : sa raison en une ligne.
2. **Méthode** et sa raison en une ligne, puis, si besoin, l'allure de course tirée du chrono réaliste et les modifications non conservées.
3. **Référence au dernier Bilan**, en une ligne toujours visible (SM-6).
4. **« En savoir plus »**, replié par défaut : déplie le récit de l'IA (Objectifs secondaires, blessures).
5. **Semaines dépliables**, lisibles avant acceptation (FR-5), avec les repères « allégée », « affûtage », « reprise ».

| Bouton | Effet |
|---|---|
| « Valider le plan » | Revérification, puis Plan *actif* + Publication → Accueil. Si le Plan n'est plus à jour : rien n'est activé, la raison s'affiche avec « Régénérer » |
| « Refuser » | Sheet Consigne. Pour une reprise, elle propose aussi « Ne pas reprendre maintenant » ; pour une autre révision, « Garder mon plan actuel » ; pour un nouveau Plan, « Abandonner ce plan ». Le Plan existant reste dans son état (*suspendu* ou *actif*) |
| « Décider plus tard » | Accueil ; le Plan reste *proposé*. L'Accueil et le hub Plan affichent « Plan proposé à relire » ; un plan révisé passe en « Proposition en attente » ; un Plan *actif* continue normalement |

### Proposition : échéance et refus

| Proposition | Échéance | « Refuser » |
|---|---|---|
| Imprévu, demande à l'IA | **Fin du jour**, affichée dans la sheet ; confirmer trop tard montre le message d'expiration | Plan inchangé |
| Seuil d'allure | Aucune | Allures actuelles gardées. Nouvelle proposition seulement après un nouveau meilleur effort ou à la revue suivante (FR-23) |
| Plafond dépassé | Aucune | Définitif : Séances inchangées, ⚠️ gardé sur chacune, sans relance |
| Surmenage | Aucune ; disparaît si les signaux retombent | Plan inchangé |
| Plan révisé | Aucune ; revérifié à la validation | Plan inchangé |

Un plan révisé s'ouvre dans l'écran Plan proposé.

### Empêchement : réponses et effets

Séance visée : la Séance du jour si elle n'est pas *réalisée*, sinon la prochaine ; elle est nommée dans la question. Chaque effet passe par la Sheet Proposition, avec la liste des Séances touchées. « Refuser » laisse le Plan inchangé (FR-19). Redéclarer le même type remplace le protocole en cours. Le jour de la déclaration est J0, et la sheet affiche toujours la date de fin. Si l'effet rend une Séance suivante trop longue, sa réduction est dans la même proposition. L'Épreuve ne se déplace pas : « Dernière minute » n'y propose rien ; seuls Malade et Blessé peuvent l'annuler.

| Type | Réponse | Effet proposé |
|---|---|---|
| Dernière minute | Annuler | Séance *annulée* |
| Dernière minute | Déplacer | Sélecteur de jour de « Déplacer » |
| Malade | Oui | Séances annulées de J0 à J4, reprise à J5 par paliers d'au moins 48 h, entraînement normal à J10 (déclaré le 14 : reprise le 19, normal le 24) ; signaux d'alarme |
| Malade | Non | Séance du jour **raccourcie d'un tiers, en footing**, ou annulée au choix ; endurance seulement, puis reprise normale à J5 ; signaux d'alarme |
| Blessé | Forte ou gênante (un seul critère suffit) | Plan *suspendu* + conseil de consulter |
| Blessé | Légère | Plan adapté : −30 %, sans intensité, 7 jours ; reste *actif* |
| Blessé | Autre | « Suspendre le plan » ou « Annuler le plan » |

### Modifier : modes et vérifications

| Mode | Saisie |
|---|---|
| Déplacer | Jour cible : futur, libre, avant l'Objectif, dans n'importe quelle semaine ; les autres jours sont grisés |
| Modifier à la main | Type, distance, **intensité** : choix dans une liste nommée (« Endurance », « Seuil », « Intervalles »…), avec la cible qui en résulte (« 4:38–4:46 /km » ou « 135–150 bpm »). Jamais de valeur libre |
| Demander à l'IA | Une phrase, une semaine au plus → attente → Sheet Proposition |

Toute modification enregistrée est republiée (FR-9). Vérification des garde-fous (FR-22) :

| Écart | Résultat |
|---|---|
| Sécurité physique | Refusé : bannière d'avertissement nommant le garde-fou (« Sortie longue à 24 km : +20 % au lieu de 10 % max »), « Enregistrer » désactivé ; Badr choisit une autre valeur ou « Annuler ». Seules les hausses de risque sont refusées, jamais une réduction de charge. Après un allègement pour surmenage : « Séance allégée il y a 3 jours (surmenage) : pas de hausse avant le 12 déc. » |
| Volume hebdomadaire > +10 % | Enregistré : bannière d'avertissement d'une ligne qui nomme l'écart et la semaine de référence (« Volume de la semaine 5 : +14 %… »), « Enregistrer » actif. Vaut aussi pour une demande à l'IA |
| Préférences du Profil | Enregistré : ligne d'information « Hors de tes jours habituels · ton profil ne change pas », « Enregistrer » actif. Vaut aussi pour une demande à l'IA et pour « Déplacer » dans Empêchement |

### « Tes données » par type de Séance

| Type | Principal | Secondaires | Graphe |
|---|---|---|---|
| Fractionné | Allure moyenne des Blocs rapides vs cible | Distance totale · FC moyenne des Blocs rapides | Allure par répétition + zone cible |
| Tempo / seuil / allure de course | Allure moyenne des Blocs à allure vs cible | Distance totale · FC moyenne de ces Blocs | Allure au fil de la Course + zone cible |
| Footing / récupération | % du temps dans la zone FC cible | Distance · **FC à allure comparable** (tendance) | FC au fil de la Course + zone |
| Sortie longue | Distance | % du temps en zone FC (deux premiers tiers si > 60 min) · **découplage allure / FC** (tendance) | FC au fil de la Course + zone, puis allure (deux graphes) |
| Course libre | Distance | Allure moyenne · FC moyenne | Allure au fil de la Course |

Une tendance absente (historique insuffisant, données manquantes) est remplacée par l'**allure moyenne**. Les allures comparées à une cible sont ajustées à la pente.

## State Patterns

### Séance (carte et détail)

| État | Traitement |
|---|---|
| *à venir* (jours futurs) | But, chiffres prévus, pourquoi, « Voir le détail ». |
| *en attente de la course* (le jour J, dès minuit, jusqu'à la Course) | Même contenu qu'*à venir*, avec le badge neutre « en attente de la course » (FR-11). Détail Séance : raccourci « Empêchement », rappel HealthFit et « Rafraîchir ». |
| Course détectée, Ressenti non posé | Sheet Ressenti ouverte automatiquement **une fois la Course synchronisée et son rattachement tranché** (FR-12), donc en fin de synchro. Aucun chiffre affiché avant, sur aucun écran. |
| Analyse en cours… | Carte « Mon avis (IA) » : pastille pulsante + « Analyse en cours… » + skeleton. « Tes données » et Conformité visibles dessous (chiffres déterministes). Cible < 30 s, échec explicite à 90 s (NFR-9). Fermer puis rouvrir l'app retrouve l'analyse là où elle en est. Pas de message d'attente prolongée. |
| Erreur d'analyse (panne : réseau, LLM) | « Je n'ai pas pu analyser ta course. Tes données restent justes. » + « Relancer » / « Arrêter l'analyse ». 2 relances au plus par Feedback, et seulement tant que le Plan est *actif* ; sinon « Relancer » n'apparaît pas (FR-14). « Arrêter l'analyse » mène à « Avis indisponible ». |
| *réalisée* · Feedback prêt | Avis, données, Blocs, graphes, notes. Badge « respectée » / « non respectée » + note de Conformité %. Raccourci « Empêchement » masqué. |
| Avis indisponible (3 rejets, ou analyse arrêtée) | La carte affiche « avis indisponible » ; « Tes données » et Conformité restent visibles. « Relancer » aux mêmes conditions que ci-dessus. |
| *manquée* | Badge neutre « manquée », le lendemain (FR-18). Aucune alerte, aucun Ajustement de son seul fait ; si une Séance des 7 prochains jours dépasse alors le plafond, voir « Plafond dépassé ». Une Course rattachée plus tard la fait passer à *réalisée*, tant que le Plan est *actif* ; un Imprévu déclaré après coup ne la change pas. |
| *annulée* | Badge neutre « annulée » + raison en une ligne. |
| Épreuve | Badge « Épreuve ». Ni « respectée », ni note, ni « Déplacer », ni « Modifier ». Après la Course : chrono visé / réalisé « à ta montre ». Sans Course : *en attente de la course* 3 jours au plus, puis *manquée*. |
| Séance au-dessus du plafond | Après un refus de réduction : ⚠️ et l'écart en une ligne. La Séance reste publiée. |
| Course libre | Ressenti, puis analyse globale sans verdict par Bloc ; badge « Course libre » ; « Ressenti seul » (voir Matrice). |

### Synchronisation

| État | Où | Traitement |
|---|---|---|
| Synchro en cours (ouverture / tirer pour rafraîchir) | Accueil, Détail Séance | Indicateur discret « Synchro… » en haut ; contenu en cache affiché. |
| Premier import | Onboarding import | Barre de progression + texte d'attente (Microcopies). « Continuer » s'active quand les 12 derniers mois, ou tout l'historique disponible, sont là. Erreur : cause et « Réessayer » sur cet écran, car l'onglet Synchro est masqué ; l'import reprend où il s'était arrêté. Les records portent sur l'historique déjà reçu, avec sa date de début. Ensuite, « Import de l'historique : 60 % » dans Synchro, sans ⚠️ (FR-1). |
| Synchro ✅ | Synchro | Dernière Séance publiée, dernière Course reçue, horodatées. |
| Synchro ⚠️ | Synchro (+ point sur l'onglet) | Volet en cause (publication, réception des Courses ou sauvegarde) et cause en clair (quota intervals.icu, clé, réseau) ; « Ton plan est conservé. » ; « Resynchroniser » (FR-10, NFR-7). |
| Publication désactivée (avant le lancement) | Synchro › Publication | Ligne neutre, sans ⚠️ ni point d'alerte : « Publication désactivée : tes séances ne partent pas encore vers ta montre. » « Resynchroniser » désactivé. Après une acceptation ou une modification, pas de bannière « Ouvre HealthFit pour envoyer les séances » : rien n'est parti. |
| Hors ligne | Global | Dernière version en cache, en **lecture seule**, bannière « Hors ligne — données de … ». Boutons d'action désactivés, « Mes notes » désactivé, aucune sheet ouverte automatiquement ; rien n'est mis en attente d'envoi. |
| Serveur injoignable | Global | Même comportement que hors ligne, avec une bannière distincte qui renvoie à Tailscale. |
| Information de synchro | Synchro | Ligne neutre, sans point d'alerte : « Zones FC modifiées : appliquées au prochain plan ou à la prochaine révision. » |
| Action en erreur | Écran ou sheet en cours | « Rien n'a été enregistré. Réessaie. » ; la saisie est conservée à l'écran. |

### Accueil et hub Plan : une seule carte

L'API fournit l'état (AD-18). La première ligne vraie l'emporte :

| Situation | Carte | Bouton |
|---|---|---|
| Plan *actif* | Séance du jour, ou « Repos » | « Voir le détail » |
| Plan *actif*, Épreuve passée sans Course (3 jours au plus) | « J'attends ta dernière course » | « Rafraîchir » ; « Définir un objectif » |
| Plan *suspendu* | « Plan en pause » + raison | « Reprendre » |
| Plan *proposé* seul | « Plan proposé à relire » | « Relire » |
| Plan *terminé* ou *annulé*, jusqu'au prochain Objectif | « Plan terminé » ou « Plan arrêté » ; si la date est passée pendant une pause, le texte le dit | « Voir ton bilan » ; « Définir un objectif » |
| Aucun Plan | « Pas de plan en cours » | « Définir un objectif » |

Un Plan *proposé* à côté d'un Plan *actif* ou *suspendu* n'est qu'une ligne « Plan proposé à relire » sous la carte.

### Plan

| État | Traitement |
|---|---|
| Aucun Plan (premier usage) | Accueil : « Pas de plan en cours » + « Définir un objectif » (FR-20, FR-7). |
| Profil non validé | « Définir un objectif » mène d'abord au Profil coureur (FR-2). |
| Génération en cours | Plein écran « Je prépare ton plan… » + Étapes de génération (voir Component Patterns) ; < 2 min, échec explicite à 5 min (NFR-9). « Tu peux fermer l'app. » : l'écran reprend à la dernière étape faite. |
| Échec de génération | **Garde-fou** : « Plan impossible » + garde-fou nommé + « Modifier l'objectif ». **Panne** : message + « Réessayer ». **Révision ou reprise** : même cause affichée, + « Revenir au plan », qui garde son état ; une recommandation sans réponse reste ouverte. Rien n'est publié (FR-5). |
| *proposé* | Écran Plan proposé ; rien n'est publié tant qu'il n'est pas validé. Fermé par « Décider plus tard » : ligne « Plan proposé à relire » sur l'Accueil et en haut du hub Plan. Un nouvel Objectif le remplace. |
| Plan proposé ou révisé plus à jour | Séance passée, garde-fou de sécurité non respecté, constat d'arrêt changé, ou Plan modifié depuis : bannière dès l'ouverture, « Régénérer » remplace « Valider le plan ». Les Consignes sont conservées ; jamais de régénération d'office. Une Course sans impact ne change rien ; un nouveau Seuil d'allure met les allures à jour sans régénérer (AD-21). |
| Date trop proche pour reprendre | Au moins 14 jours sans Course et moins de 4 semaines avant l'Objectif : « Reprendre », « Revoir le plan » et la révision recommandée mènent au message « Ta date est trop proche pour reprendre », sans génération (FR-24). |
| Plafond dépassé | Une Séance des 7 prochains jours dépasse le plafond : une seule Sheet Proposition, qui raccourcit toutes les Séances concernées, jamais l'Épreuve. Refus définitif, ⚠️ conservé (FR-18). Tranche 1 : ⚠️ seul. |
| *actif* | Plan actuel : Empêchement, Modifier, Revoir le plan, Nouvel objectif, Arrêter. Après Publication : bannière d'information « Ouvre HealthFit pour envoyer les séances sur ta montre. » |
| *suspendu* | Accueil et Plan actuel : « Plan en pause » + raison + « Reprendre » (FR-17). Plan actuel n'offre que Reprendre, Nouvel objectif et Arrêter. Aucune Séance du jour. Refuser la reprise ramène à cet état. |
| Plan adapté (Malade, Blessé léger) | Plan *actif* ; Séances touchées en badge « allégée » ou *annulée* + raison en une ligne. |
| Mode Reprise | Plan *actif* : badge « reprise » sur les semaines concernées et sous-titre « Mode Reprise » du Plan actuel, pendant au moins 14 jours. Disparaît sans message (FR-24). |
| Révision recommandée, Plan *actif* | Au moins 14 jours sans Course, ou au moins la moitié des Séances manquées sur 14 jours (3 prévues au minimum), ou 3 Séances non respectées d'affilée. Une fois par épisode ; le Plan ne change pas sans validation. Si l'arrêt atteint 14 jours, la révision démarre en Mode Reprise (FR-18, FR-24). |
| Attente de la Course de l'Épreuve | Le Plan reste *actif* 3 jours au plus : carte « J'attends ta dernière course », rappel HealthFit, « Rafraîchir » et « Définir un objectif ». Ni *manquée*, ni révision recommandée pendant ce temps. Un nouveau Plan validé *termine* l'ancien. |
| *terminé* | Le lendemain de la dernière Séance, ou à l'arrivée de la Course de l'Épreuve. Le Bilan paraît une fois tous les Ressentis donnés : Bilan en Plan › Bilan ; Accueil propose « Voir ton bilan » et un nouvel Objectif (FR-7, FR-8). |
| Modification refusée, avertissement de volume, écart aux préférences du Profil | Voir « Modifier : modes et vérifications » (FR-22). |
| Demande à l'IA en cours | « Je regarde ta semaine… » dans la sheet, fermable ; la réponse arrive alors en « Proposition en attente ». Panne : message + « Réessayer », la phrase est conservée. |
| Demande à l'IA hors périmètre | Plus d'une semaine, ajout ou suppression de Séance, changement d'Objectif ou demande ambiguë : un texte par cas, qui dit où aller (voir Microcopies) ; rien ne change et ce n'est pas un échec (FR-22). Après 3 échecs : garde-fou nommé + « Modifier à la main ». |
| Régénération après modifications | Le « pourquoi » signale les modifications non conservées (« ton déplacement du 4 déc. n'est pas conservé ») (FR-19). |
| Seuil de surmenage atteint | 3 Courses 🥵 d'affilée, libres comprises, **et** FC au repos ou durée de sommeil hors de la normale sur 7 jours. Sheet Proposition à l'ouverture ; allègement plus marqué si les deux signaux concordent (FR-16). |
| Surmenage en observation seule (réglage par défaut) | Aucune sheet, rien sur l'Accueil : l'épisode apparaît dans Profil coureur › Suivi du surmenage. |
| Proposition périmée | À la confirmation, la sheet affiche la version recalculée à confirmer ; pour une demande à l'IA, elle invite à la refaire. |

### Autres

| Surface | État | Traitement |
|---|---|---|
| Historique | Vide | « Ton premier bilan arrivera à la fin de ce plan. » |
| Profil › coût IA | Mois en cours | Montant du mois vs budget 10 € (NFR-4) ; avertissement si > 80 %. |

## Interaction Primitives

- Tap pour agir ; un bouton principal par écran.
- **Tirer pour rafraîchir** sur Accueil, Détail Séance et Synchro : relance la détection des Courses (FR-11). Toujours doublé d'un bouton « Rafraîchir » ou d'une réouverture de l'app.
- Sheets montant du bas pour les choix courts (Ressenti, Empêchement, Modifier, Rattachement, Consigne, confirmations) ; glisser vers le bas pour fermer, sauf pendant une action en cours et sauf les sheets Ressenti et Rattachement (réponse obligatoire). **Toute sheet fermable a un bouton visible qui la ferme** (« Annuler », « ‹ Retour » ou « Décider plus tard ») ; le glissement, le tap sur le voile et le geste de retour VoiceOver sont des raccourcis.
- **Sheet longue** : titre et boutons restent fixes, le contenu défile ; le glissement ne ferme que si le contenu est en haut.
- **Ordre des sheets automatiques** (AD-18), une seule à la fois : Ressentis par ordre chronologique ; rattachements à confirmer, chacun suivi du Ressenti de sa Course ; puis Imprévu, plafond dépassé, révision recommandée, plan révisé, surmenage, Seuil d'allure, demande à l'IA. Ressenti et rattachement sont obligatoires ; fermer une proposition met fin à l'enchaînement. Aucune sheet ne s'ouvre seule pendant une saisie ou par-dessus une autre : elle attend la sortie du champ.
- Toute modification du Plan passe par une confirmation explicite ; le Plan ne change jamais en silence.
- Dépliage des semaines par tap.
- **Interdits** : carrousels, animations d'ouverture, balayage destructif ; voir aussi Inspiration & Anti-patterns.

## Accessibility Floor

Comportement ; le contraste est décrit dans `DESIGN.md` § Colors.

- Cibles tactiles ≥ 44 × 44 px (`{spacing.tap-min}`).
- VoiceOver : chaque contrôle a un rôle et un libellé ; les emojis de Ressenti sont annoncés « facile », « normal », « dur » ; les verdicts annoncent « Bloc 3, respecté » ; « Analyse en cours » est annoncé une fois, puis l'arrivée de l'avis l'est aussi.
- Graphes : texte alternatif qui résume la série. Répétitions : « 6 répétitions, de 4:01 à 4:17, cible 4:00–4:10, la 6e hors cible ». Courbes : « FC : de 138 à 156 bpm, 82 % du temps dans la zone 135–150, en hausse sur le dernier tiers ».
- **Lecture vocale** : une seule fonction de formatage produit le texte affiché et le texte lu. « 4:05 → 4:01 /km » se lit « de 4 minutes 5 à 4 minutes 1 par kilomètre » ; « ≈ » se lit « environ » ; « 🥵 ×3 », « dur, 3 fois » ; « ⚠️ », « Attention » ; « J-131 », « dans 131 jours ». Les Séances touchées forment une vraie liste.
- **Annonces** : `status` pour synchro, hors ligne, avertissement de volume, information et réussite ; `alert` pour une action en erreur et un garde-fou refusé. Proposition recalculée : focus renvoyé au titre.
- **Champs** : vrai libellé, `aria-invalid` en erreur, aide et erreur reliées au champ, message lu commençant par « Erreur ».
- Jamais la couleur seule : chaque état a un mot.
- **Taille de texte iOS** : `html { font: -apple-system-body }`, puis famille et graisses redéfinies ; tailles en `rem` sur une base de 17 px (`rem = px / 17`). `rem` seul ne suit pas le réglage iOS. Zoom jamais bloqué. En grand texte, stats, tuiles et options de Ressenti passent en une colonne, badges et puces sous le nom ; hauteurs fixes = hauteurs minimales. À vérifier à 200 %.
- Les signaux d'alarme santé sont lus avant les boutons ; « En savoir plus », semaines et « Voir les 12 autres » annoncent leur état déplié ou replié ; un champ désactivé hors ligne annonce pourquoi.
- Réduire les animations : pulsation et skeleton deviennent statiques ; les sheets apparaissent en fondu.
- Ordre de lecture = ordre visuel ; focus envoyé au titre de la sheet à son ouverture et rendu au déclencheur à sa fermeture. Sheet ouverte par l'app : après le Ressenti, focus sur « Mon avis (IA) » ; entre deux sheets, sur le titre de la suivante ; ensuite sur le titre de l'écran, ou sur « Proposition en attente » si elle a été fermée. L'arrière-plan est inerte.

## Synchronisation et données externes

- **Chaîne** : app → intervals.icu (Publication) → HealthFit → Apple Watch ; Course : Apple Watch → HealthFit → intervals.icu → app (FR-1, NFR-7). Strava absent.
- **HealthFit doit être ouvert** pour que la montre reçoive les Séances et que les Courses remontent. L'app le rappelle à trois endroits : après une Publication, dans l'état « en attente de la course », dans l'onglet Synchro (« Ouvre HealthFit pour envoyer tes séances et remonter tes courses »).
- Lectures à chaque ouverture et sur rafraîchissement ; Publications seulement à l'acceptation d'un Plan, à la confirmation d'un Ajustement ou d'une modification, et sur « Resynchroniser ».
- Les erreurs tierces (quota, clé, indisponibilité) s'affichent avec leur cause dans Synchro (pendant l'onboarding : sur l'écran d'import), sans jamais perdre le Plan.
- Le détail complet d'une Course reste dans intervals.icu ; l'app n'est pas un tableau de bord (PRD § 8).

## Inspiration & Anti-patterns

- **Registre : Runna** — clarté de l'accueil, présentation d'une Séance (nom, but, chiffres clés, pourquoi), ton des commentaires. Pris comme niveau d'exigence, pas copié.
- **Rejeté — tableau de bord d'analyse** : 1 + 2 chiffres et des graphes simples ; le reste dans intervals.icu.
- **Rejeté — gamification** (séries, badges, confettis) et **flatterie** (« Bravo ! » sans chiffre).
- **Rejeté — notifications** en v1.
- **Rejeté — calendrier mensuel** : vue semaine par semaine.
- Directions visuelles et mode sombre : voir `DESIGN.md` § Brand & Style.

## Key Flows

### Flux 1 — Premier lancement : Profil coureur, Objectif, Plan (Badr, un dimanche soir, marathon d'avril en tête) — UJ-1, UJ-2

1. Badr ouvre la PWA. « Bienvenue » : il saisit son prénom.
2. « Importer ton historique » : l'app lit intervals.icu ; la progression s'affiche ; dès que les 12 derniers mois sont là, il touche « Continuer » (FR-1).
3. Profil coureur prérempli (records, charge, CTL, FC au repos, sommeil). Il confirme le Seuil d'allure estimé, ajoute une ancienne blessure, ses disponibilités, le dimanche pour la sortie longue, une période d'indisponibilité. « Valider mon profil » (FR-2).
4. Nouvel Objectif ([maquette](mockups/key-nouvel-objectif.html)) : marathon, 3 h 29, 4 avril 2027 via les sélecteurs natifs ; secondaire « ne pas se blesser » ; 4 séances par semaine au maximum, jours disponibles et sortie longue préremplis.
5. 3 h 29 est réaliste au vu de son semi en 1 h 44 : aucun avertissement. (S'il avait visé 3 h 10 : bannière + chrono réaliste ; « Garder mon chrono » la fait disparaître.)
6. « Je prépare ton plan… » (< 2 min).
7. Plan proposé ([maquette](mockups/key-plan-propose.html)) : Méthode Daniels + raison en une ligne ; il ouvre « En savoir plus », déplie les semaines jusqu'à l'affûtage ; la barre « Valider le plan » / « Refuser » / « Décider plus tard » reste à l'écran.
8. Il touche « Refuser » ; Consigne obligatoire : « moins de volume en semaine 3 » ; « Régénérer ».
9. Nouveau Plan proposé ; « Valider le plan » → *actif* + Publication.
10. Retour à l'Accueil, bannière « Ouvre HealthFit pour envoyer les séances sur ta montre ».
11. **Climax** : la première Séance du jour est là, sur l'app et sur la montre — il n'a rien saisi dans intervals.icu.

Échecs : 3 générations ratées → « Plan impossible » qui nomme le garde-fou + « Modifier l'objectif ». Date à moins de 4 semaines → refusée dans le formulaire. Publication ratée → ⚠️ dans Synchro, le Plan est conservé.

### Flux 2 — Le fractionné après le travail (Badr, mardi 18 h) — UJ-3

1. 17 h 30, Badr ouvre l'app ([Accueil](mockups/key-accueil.html)) : carte « Séance du jour » — Fractionné 6×800 m, 4:05 /km, pourquoi en une ligne.
2. « Voir le détail » : il relit les sensations attendues, les Blocs et les cibles (FR-21).
3. Il s'échauffe, court avec la montre seule, s'étire.
4. Il ouvre HealthFit, puis l'app. « Synchro… » en haut.
5. Si la Course n'est pas encore arrivée : « en attente de la course » + rappel HealthFit ; il touche « Rafraîchir ».
6. Course détectée et rattachée → sheet Ressenti ([maquette](mockups/key-seance-detail.html)), aucun chiffre visible. Il touche 🥵 dur.
7. Détail Séance : « Analyse en cours… » (< 30 s).
8. **Climax** : il lit « Mon avis (IA) » — point fort, à améliorer, pour la suite, chacun avec son chiffre, et l'état du jour (« à la limite, à surveiller »).
9. Il fait défiler : « Tes données » (4:06 /km sur les 800 · 9,2 km · 168 bpm), verdict par Bloc, graphe d'allure par répétition.
10. En bas, « Mes notes » : « mollet gauche un peu dur ». Il ferme l'app.

Échecs : avis rejeté 3 fois → « avis indisponible », données et Conformité seules. Tours ≠ Blocs → analyse globale annoncée. Course la veille d'une Séance non réalisée → sheet Rattachement. Troisième 🥵 d'affilée + FC au repos au-dessus de sa normale → Sheet Proposition ; en observation seule, simple ligne dans Profil coureur.

### Flux 3 — Empêchement puis « Reprendre » (Badr, jeudi matin, fiévreux) — UJ-4

1. Depuis l'Accueil, Badr ouvre la Séance du jour (*en attente de la course*), touche le raccourci « Empêchement » (aussi accessible en haut de Plan › Plan actuel), puis « Malade ».
2. Une question : « Fièvre ou symptômes sous le cou… ? » → « Oui ». Les signaux d'alarme s'affichent au-dessus de la proposition.
3. Proposition : 5 jours sans course, puis reprise par paliers. La liste montre les Séances touchées : jeudi, samedi et dimanche annulées, footings courts la semaine suivante, entraînement normal à J10, avec la date.
4. **Climax** : un tap « Confirmer » — le Plan est republié, la Séance du jour passe *annulée*. Il peut se soigner sans rien recalculer.
5. Variante « Blessé », plus tard dans le Plan : douleur à la marche → Plan *suspendu*, « Consulte un professionnel de santé avant de reprendre. » ; l'Accueil affiche « Plan en pause ».
6. Rétabli après 16 jours, il touche « Reprendre » ; nouvelle génération (< 2 min), Plan proposé avec « Ton plan démarre en Mode Reprise… » ; il valide, le même Plan redevient *actif*.

Échecs : « Refuser » l'Ajustement → Plan inchangé. Refuser la reprise, ou 3 générations ratées → le Plan reste *suspendu*. Douleur légère → Plan adapté, sans pause.

### Flux 4 — Modifier le Plan (Badr, dimanche, un mariage samedi prochain)

1. Plan › Plan actuel ([maquette](mockups/key-plan-actuel.html)) › « Modifier » (en haut de l'écran).
2. Mode **Déplacer** : il déplace la sortie longue du dimanche au vendredi via le sélecteur de jour.
3. L'app vérifie les garde-fous (FR-22) : aucune règle de sécurité franchie ; vendredi n'est pas son jour de sortie longue → ligne d'information « Hors de tes jours habituels · ton profil ne change pas ».
4. **Climax** : « Enregistrer » → Plan republié, la semaine reste lisible et cohérente.
5. Variante **Modifier à la main** : il passe la sortie longue de 20 à 24 km → refusée, « Sortie longue à 24 km : +20 % au lieu de 10 % max » ; « Enregistrer » désactivé, il revient à 22 km. Si le total de la semaine dépasse alors +10 %, un avertissement s'affiche mais « Enregistrer » reste actif.
6. Variante **Demander à l'IA** : « réduis la semaine 6, je suis en déplacement » → proposition + pourquoi, conforme aux garde-fous de sécurité → « Confirmer ».

Échecs : republication ratée → ⚠️ dans Synchro, modification conservée. Réponse de l'IA en panne → « Réessayer », Plan inchangé.

### Flux 5 — Fin de Plan (Badr, le soir et le lendemain du marathon)

1. Le dimanche, la Séance du jour est l'Épreuve : 42,2 km, allure de course. Le soir, il ouvre HealthFit, puis l'app : Ressenti 🥵, puis « Visé 3 h 29 · réalisé 3 h 27 à ta montre ». Le lendemain, le Plan passe à l'état *terminé* (FR-7).
2. Accueil : « Plan terminé » + « Voir ton bilan » + « Définir un objectif ».
3. « Voir ton bilan » ou le hub Plan ouvre **Plan › Bilan** ([maquette](mockups/key-bilan.html)) (FR-8).
4. **Climax** : il voit tout son chapitre résumé en un écran, sans rien calculer.
5. Le Plan rejoint l'Historique avec son Bilan ; plus tard, sa ligne d'Historique rouvre ce Bilan.
6. Nouvel Objectif → le pourquoi du nouveau Plan cite le Bilan précédent (SM-6).

Échec : la Course n'est pas encore reçue → « J'attends ta dernière course », 3 jours au plus ; ensuite, le Bilan se fait sans elle, avec « pas de chrono ».

### Flux 6 — Une course libre qui fait bouger les allures (Badr, un mercredi, 5 km avec des amis)

1. Badr court un 5 km non prévu, la veille de son footing du jeudi, ouvre HealthFit puis l'app. Sheet Rattachement : « C'est ta séance de jeudi ? » → « Non, course libre ». La sheet Ressenti s'ouvre ; il touche 😐.
2. Détail de la Course libre : avis global, « Tes données », « non comparé au plan ».
3. Une Sheet Proposition ([maquette](mockups/key-proposition.html)) suit : « Tes allures deviennent plus rapides », 4 s/km de mieux à partir de demain. Il la ferme pour y réfléchir.
4. Le soir, il la rouvre depuis « Proposition en attente » sur l'Accueil.
5. **Climax** : « Confirmer » — les Séances à partir de demain sont republiées aux nouvelles allures, et le changement figure dans Profil coureur › Seuil d'allure avec sa raison.

Échec : « Refuser » → allures inchangées, nouvelle proposition seulement après un nouveau meilleur effort ou à la revue suivante.

## Questions ouvertes

Questions closes : voir `.memlog.md`.

Les points à reporter ont été traités le 13/12 dans l'architecture (AD-2, AD-4, AD-18, AD-21, AD-27, AD-30) et dans le PRD (§17). Reste à compléter en maquette : bouton « Revoir le plan » (`key-plan-actuel`), plan plus à jour (`key-plan-propose`), sheet Révision recommandée (`key-proposition`).

**Maquettes à reprendre, chacune avant ses stories.** D'ici là, les textes priment :

- Détail Séance avant la Course : retirer « Mes notes ».
- Badges, dates et plages FC à aligner sur ce document ; dans `key-proposition`, « 23 janvier » devient « 24 janvier ».
- Exemples de fractionnés trop volumineux au regard de la bande de la Méthode.
- À ajouter : Séance « Épreuve », carte « J'attends ta dernière course », proposition « plafond dépassé », flèches de semaine dans « Déplacer ».

**Textes à valider par Badr** `[ASSUMPTION]` : ceux ajoutés le 13/12 après sa dernière validation (révision recommandée, plan plus à jour, arrêt du Plan, « Ressenti à donner ») et ceux de la table ronde dans Microcopies.
