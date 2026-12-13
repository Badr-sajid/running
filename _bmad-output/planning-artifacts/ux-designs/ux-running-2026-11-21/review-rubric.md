# Spine Pair Review — running

## Overall verdict

La paire est solide et exploitable : tokens tous résolus, UJ-1 à UJ-4 couverts, règles du 25/11 (Malade, Blessé, volume, GAP, Seuil d'allure, surmenage) reportées fidèlement. Aucun défaut critique. Quatre points « high » sont à trancher avant les stories, car ils bloquent un parcours ou laissent deux lectures possibles : la frontière *à venir* / *en attente de la course*, la sheet Rattachement fermable, l'absence de sortie de l'écran Plan proposé, et l'absence d'accès à un nouvel Objectif quand un Plan est actif. Les autres manques concernent surtout les branches secondaires des nouvelles surfaces.

Abréviations : EXP = `EXPERIENCE.md`, DES = `DESIGN.md`, PRD = `prd.md`, ARCH = `ARCHITECTURE-SPINE.md`. Les deux suivis d'architecture déjà listés en « Questions ouvertes » ne sont pas repris.

## 1. Flow coverage — adequate

UJ-1 et UJ-2 → Flux 1 ; UJ-3 → Flux 2 ; UJ-4 → Flux 3. Les Flux 4, 5 et 6 couvrent FR-22, FR-7/FR-8 et FR-23. Tous ont un protagoniste, des étapes numérotées et un climax.

### Findings
- **[high]** FR-7 est inaccessible : créer un nouvel Objectif quand un Plan est *actif* ou *suspendu*. EXP:40 annonce un accès depuis « Plan actuel », mais la liste d'actions de Plan actuel (EXP:51), les Component Patterns et la maquette (`key-plan-actuel.html:200-212`) n'ont aucun bouton pour cela. La « Confirmation de remplacement » (EXP:45) n'a ni règle, ni moment, ni texte complet, alors que le PRD:147 annule l'ancien Plan à l'**acceptation** du nouveau, pas à la saisie. *Fix:* ajouter l'action « Nouvel objectif » dans Plan actuel (en bas, près d'« Arrêter le plan »), et une ligne de composant disant que la confirmation s'affiche au tap sur « Valider le plan » et que l'ancien Plan reste *actif* jusque-là.
- **[low]** Les Flux 4 et 5 n'ont pas de ligne « Échecs » (EXP:342-358), contrairement aux autres. *Fix:* Flux 4 : republication ratée → ⚠️ Synchro, modification conservée (PRD:264). Flux 5 : dernière Course pas encore reçue le lendemain.
- **[low]** « 2 taps depuis l'Accueil » (EXP:164) est faux : carte → « Empêchement » → type = 3 taps (Flux 3, EXP:333). Le PRD:227 compte les deux taps à partir d'« Empêchement ». *Fix:* écrire « 2 taps à partir du Détail de la Séance du jour ».

## 2. Token completeness — strong

Toutes les références `{…}` des deux fichiers se résolvent (vérifié par script). Les couleurs ont toutes un hex ; le mode clair seul est déclaré. Les ratios annoncés ont été recalculés : ils sont exacts.

### Findings
- **[low]** Le tableau de contraste (DES:520-531) omet les couples réellement utilisés par les badges, les liens et les erreurs. Valeurs calculées, toutes conformes AA : `success` sur `success-soft` 4,79 ; `warning` sur `warning-soft` 4,58 ; `warning` sur `background` 4,68 ; `primary-ink` sur `background` 4,78. *Fix:* ajouter ces lignes.

## 3. Component coverage — thin

Noms extraits des deux fichiers et croisés. Les composants de « Tes données », de la carte Séance, des formulaires et de la Sheet Proposition sont bien décrits des deux côtés.

### Findings
- **[medium]** Plusieurs éléments décrits dans EXPERIENCE n'ont pas de spec dans DES § Components : Sheet Rattachement (EXP:163), Sheet Empêchement (EXP:164), Sheet Consigne (EXP:168), carte « Bilan de ton plan » (EXP:31), cartes d'Accueil sans Plan, « Plan en pause » avec « Reprendre » et « Plan terminé » (EXP:230, 236, 354), barre de progression d'import (EXP:218), bannière hors ligne / Tailscale (EXP:221-222), confirmations d'arrêt et de remplacement (EXP:45, 182). Rattachement, « Plan en pause » et l'import n'ont pas non plus de maquette. *Fix:* une ligne par élément dans DES, en renvoyant aux composants existants (`sheet` + `list-row`, `card-repos` sans puce, etc.), et une vraie spec pour la barre de progression.
- **[medium]** L'entrée de « Modifier » est contradictoire. EXP:165 parle d'une action par Séance (« une Séance passée ou rattachée n'affiche pas “Modifier” ») ; EXP:344, DES:609 et `key-plan-actuel.html:201` montrent un bouton unique en tête d'écran. Le choix de la Séance n'est décrit que pour « Déplacer ». *Fix:* garder le bouton global, ajouter une étape « Quelle séance ? » commune à Déplacer et Modifier à la main, limitée aux Séances modifiables, et réécrire la phrase d'EXP:165.
- **[medium]** « Modifier à la main (distance, allure, type) » (EXP:165) ne dit pas quoi faire des Séances ciblées en FC. Depuis l'alignement sur FR-9 (EXP:157), un footing ou une sortie longue n'a pas de cible d'allure. De plus, une cible est une **référence** de zone, jamais une valeur libre (ARCH AD-8:217, AD-12:278). *Fix:* préciser le contrôle : sélecteur d'intensité (zones ou allures nommées, valeur résolue affichée), et champ masqué ou en FC pour les types ciblés en FC.
- **[medium]** Sheet Empêchement : les branches secondaires ne sont pas constructibles (EXP:164, EXP:111-117). « Malade › Non » donne « allégée **ou** annulée » sans dire qui tranche. « Dernière minute » n'indique pas quelle Séance est visée quand on vient de Plan actuel un jour de repos ou après la Course. « Malade › Non », « Blessé › Légère » et « Autre » n'ont ni titre de proposition ni pourquoi. *Fix:* fixer la règle (par exemple allégée par défaut, annuler en second choix), la Séance visée (prochaine Séance *à venir*, nommée dans la question), et ajouter les microcopies manquantes.
- **[low]** La variante reprise de la Sheet Proposition (« Voir la reprise », EXP:169) et le bouton « Ne pas reprendre maintenant » de la sheet Consigne (EXP:166) sont absents de DES:632 et des Microcopies. *Fix:* ajouter la variante et les libellés.
- **[low]** Fermer une proposition « pour décider plus tard » repose uniquement sur le glissement (EXP:169, `key-proposition.html:209`) : aucun bouton visible. *Fix:* ajouter un `button-text` « Plus tard ».

## 4. State coverage — thin

Les 25 surfaces de l'inventaire ont été parcourues. Hors ligne, Tailscale, action en erreur, Plan suspendu et avis indisponible sont traités. Les manques portent sur les frontières entre états et les erreurs d'amorçage.

### Findings
- **[high]** La frontière *à venir* / *en attente de la course* n'est pas définie, et les sources contredisent les maquettes. Selon PRD:177 et ARCH AD-20:397, la Séance du jour sans Course est « en attente de la course », état déduit de la **date** : elle l'est donc dès le matin. EXP:202-203 distingue les deux sans dire quand on passe de l'un à l'autre ; `key-accueil.html:219`, `key-empechement.html:191` et `key-plan-actuel.html:205` affichent la Séance du jour *à venir*. Conséquence : le raccourci « Empêchement », visible « uniquement tant qu'elle est *à venir* » (EXP:164), n'apparaîtrait jamais le jour même. *Fix:* définir la bascule et l'aligner avec l'architecture. Le plus simple : le jour J, l'état est *en attente de la course*, avec le but et les chiffres prévus conservés, et le raccourci visible tant que la Séance n'est pas *réalisée*. Sinon, demander un critère explicite au domaine.
- **[high]** La sheet Rattachement peut être fermée sans réponse : EXP:261-262 ne rend obligatoire que le Ressenti. Or le Ressenti ne s'ouvre qu'après le rattachement (EXP:163, ARCH AD-22:439). Fermer bloque donc la Course : ni Ressenti, ni chiffres, ni Feedback, sans état ni moyen de rouvrir, et le Ressenti se trouve reporté, ce que PRD:182 interdit. *Fix:* rendre la sheet non fermable comme la sheet Ressenti (deux réponses d'un tap), et la retirer du modèle à poignée (DES:622).
- **[high]** L'écran Plan proposé n'a pas de sortie pour un Plan neuf. Barre d'onglets masquée (EXP:150), seulement « Valider » ou « Refuser » avec Consigne obligatoire (EXP:166, 168) ; « Ne pas reprendre maintenant » ne vaut que pour une reprise. Avec un Plan encore *actif*, Badr ne peut ni revenir à sa Séance du jour ni renoncer au nouveau Plan. L'Accueil et le hub n'ont pas non plus d'état pour un Plan *proposé* en attente (EXP:234). *Fix:* ajouter « Décider plus tard » (retour à l'Accueil, ligne « Plan proposé à relire ») et dire si l'on peut abandonner un Plan *proposé* ; cette transition n'existe pas dans ARCH AD-21 et serait à y reporter.
- **[medium]** « Demander à l'IA » n'a pas d'état d'attente. C'est une tâche longue (ARCH AD-6:186) avec 3 tentatives, mais EXP:165 passe directement du champ à la proposition. *Fix:* ajouter l'état (« Je regarde ta semaine… »), le comportement si l'app est fermée, et l'erreur technique.
- **[medium]** Échec de génération : seul le cas « garde-fou violé » est prévu (EXP:44, 233). Une panne du LLM ou trois refus du modèle (ARCH AD-7:207) n'ont pas de garde-fou à nommer. Pour une reprise, « Modifier l'objectif » n'est pas la bonne issue. *Fix:* ajouter une variante technique (« Réessayer ») et une variante reprise (« Revenir au plan en pause »).
- **[medium]** L'import initial n'a pas d'état d'erreur (EXP:38, 218). Clé invalide, réseau coupé ou historique de moins de 12 mois : les erreurs s'affichent dans Synchro (EXP:285), onglet masqué pendant l'onboarding (EXP:150). *Fix:* afficher la cause et « Réessayer » sur l'écran d'import ; préciser que « Continuer » s'active aussi quand tout l'historique disponible est lu.
- **[medium]** « Erreur d'analyse » et « Avis indisponible » se recouvrent. EXP:208 mène directement à « avis indisponible » après 3 rejets ; ARCH AD-21:424-425 n'a qu'un état *en erreur* à la fin des 3 tentatives, et réserve « avis indisponible » à *arrêté*. EXP:208 oublie aussi la condition « Plan actif » de « Relancer » (présente en EXP:206, PRD:198) : une Course libre sans Plan n'a donc pas de relance. *Fix:* associer chaque affichage à un état backend (par exemple : rejets → avis indisponible, panne → erreur) et signaler le code de cause à l'architecture.
- **[medium]** Plan *suspendu* : les actions permises dans Plan actuel ne sont pas fixées (EXP:236). « Empêchement » et « Modifier » ne valent que pour un Plan *actif* (PRD:254), « Arrêter » reste possible (ARCH AD-21:415). *Fix:* lister les boutons visibles par état du Plan.

## 5. Visual reference coverage — adequate

Les 10 fichiers de `mockups/` sont liés et décrits ; aucun orphelin ; `imports/` est vide. « Ce document prime sur les maquettes » est énoncé dans les deux spines. Les chiffres des maquettes sont cohérents (92 % = 12 Blocs sur 13, 94 % du volume, 80 Séances, J-131, semaine allégée à 73 %).

### Findings
- **[medium]** Maquette Déplacer (`key-plan-actuel.html:268-273`) contraire à EXP:165 et 175. Les sept jours semblent tous sélectionnables, alors que les jours occupés par les autres Séances doivent être grisés. Un avertissement sur la **distance** (« Si tu passais à 24 km ») figure dans le mode Déplacer, où l'on ne change pas la distance. Les puces sont en `role="button"` au lieu du rôle radio. *Fix:* griser les jours occupés, sortir l'avertissement dans un écran « Modifier à la main », corriger le rôle.
- **[low]** Nouvel Objectif : lundi et vendredi sont absents des puces de sortie longue (`key-nouvel-objectif.html:225`, `:256`), alors que les jours non disponibles doivent être affichés grisés (EXP:175). *Fix:* ajouter les deux puces grisées.
- **[low]** Détail Séance après la Course (`key-seance-detail.html:218-231`) : ni le but ni les sensations attendues, que EXP:158 dit lisibles après la Course. *Fix:* les ajouter, ou préciser où ils se replient.
- **[low]** Sheet Proposition : la version Seuil d'allure montre 3 lignes puis « Voir les 14 autres » (`key-proposition.html:207`), contre 5 lignes visibles en DES:633. Son titre et son pourquoi diffèrent de la microcopie validée (EXP:118). *Fix:* aligner le nombre de lignes et le texte.
- **[low]** Libellés : badge « Manquée » avec majuscule (`key-plan-actuel.html:205`) contre « manquée » (EXP:75, 209) ; aide du Seuil d'allure « Estimé sur tes 16 dernières semaines… » (`key-seuil-allure.html:192`) différente d'EXP:107. *Fix:* aligner sur les spines, ou mettre à jour la microcopie si la version de la maquette est préférée.

## 6. Bloat & overspecification — adequate

La longueur est justifiée par le nombre de règles. Pas de persona recopié ni de récit décoratif dans EXPERIENCE.

### Findings
- **[low]** Certaines cellules sont des paragraphes de plus de 100 mots (Ligne de Bloc EXP:157, Sheet Empêchement EXP:164, Sheet Modifier EXP:165), et la règle volume / sécurité / préférences est répétée en EXP:165, 241-243 et 346-348. *Fix:* sortir Empêchement et Modifier en petits tableaux (réponse → effet → texte), et garder une seule formulation de la règle, citée ailleurs.

## 7. Inheritance discipline — adequate

Les `sources` se résolvent depuis la racine du dépôt. UJ et FR sont cités par identifiant. Les écarts ci-dessous restent après la resynchronisation.

### Findings
- **[medium]** La référence au dernier Bilan est placée dans le récit de l'IA, replié sous « En savoir plus » (EXP:166). Or SM-6 (PRD:331) l'exige dans la raison en une ligne, et ARCH AD-7:200-204 la range dans la partie **déterministe**. Le Flux 5 (EXP:358) dit lui-même que le pourquoi cite le Bilan. *Fix:* l'afficher dans la raison visible, avec une microcopie de gabarit, et la retirer du contenu replié.
- **[medium]** Le formulaire Objectif ne distingue pas une Épreuve d'une simple date cible (EXP:40, 173). PRD:113 admet les deux, et l'affûtage n'est imposé que si l'Objectif vise une Épreuve (PRD:126). La microcopie « jusqu'au jour de ta course » (EXP:95) et « Date de la course » (`key-nouvel-objectif.html:217`) emploient « course » pour l'Épreuve, confusion exclue par le glossaire (PRD:29). *Fix:* ajouter un choix « C'est une épreuve » / « Date cible », et adapter les libellés.
- **[medium]** Le périmètre de la Sheet Proposition varie. EXP:54 et 169 : surmenage, Seuil d'allure, reprise. EXP:262 y ajoute Imprévu et demande à l'IA ; DES:632 et `key-proposition.html:197` l'utilisent pour Malade. Rien ne dit ce que devient une proposition d'Imprévu ou d'IA fermée sans réponse : ni libellé dans « Proposition en attente » (EXP:120), ni expiration (EXP:169), alors qu'ARCH AD-4:158 et AD-18:368 les traitent comme les autres. *Fix:* étendre la sheet aux cinq types, ajouter les sujets « empêchement » et « ta demande », et dire qu'ils expirent en fin de jour.
- **[medium]** Correction des valeurs du Profil après l'onboarding. EXP:39, 57 et 176 laissent éditer le Seuil d'allure et les valeurs importées depuis Plan › Profil coureur. ARCH AD-21:427 et AD-27:503 n'admettent une origine `manual` qu'à la validation du Profil, la maquette (`key-seuil-allure.html:212-216`) n'a pas de bouton d'édition, et AD-2:110 ne prévoit aucun stockage pour un record ou une FC corrigés. *Fix:* décider si le seuil reste corrigible ; si oui, décrire l'action et la reporter en architecture. Faire de même pour les records (PRD:91), ou les passer en lecture seule.
- **[low]** « Ton plan ira de demain… » (EXP:95) contre « d'aujourd'hui à la date de l'Objectif » (PRD:114). *Fix:* aligner le PRD ou la microcopie.
- **[low]** PRD:182 dit « Empêchement » accessible juste après le Ressenti ; le raccourci est masqué dès que la Séance est *réalisée* (EXP:164, décision du memlog:46). Il reste Plan actuel, à plusieurs taps. *Fix:* noter l'écart assumé, ou afficher le raccourci juste après le Ressenti.
- **[low]** L'allure approximative « ≈ 5:40 /km » (EXP:157) n'a pas de règle de calcul, alors que tout chiffre affiché doit être recalculable (PRD:282). *Fix:* indiquer que le backend la fournit, et sa source.
- **[low]** « Course libre » et « Course non planifiée » coexistent (EXP:157, 192, 211). *Fix:* « Course libre » partout, avec l'équivalence au PRD dite une fois dans le glossaire (EXP:24).
- **[low]** DES:573 liste ce que l'Accueil peut montrer et omet « Proposition en attente », pourtant défini en DES:634. *Fix:* l'ajouter aux états conditionnels.
- **[low]** Le frontmatter de DESIGN (DES:7-9) ne cite ni l'addendum ni l'architecture, contrairement à EXPERIENCE. *Fix:* ajouter l'architecture, qui fonde les nouveaux composants.

## 8. Shape fit — strong

DESIGN suit l'ordre canonique complet. EXPERIENCE contient toutes les sections par défaut et « Inspiration & Anti-patterns ». « Responsive » est omis à raison (iPhone seul). « Synchronisation et données externes » est une section ajoutée utile.

### Findings
Aucun.

## Mechanical notes

- Références de tokens : aucune non résolue. `components.card` et `components.skeleton-line` sont définis sans ligne dédiée dans le tableau des composants ; sans conséquence.
- Liens vers les maquettes : tous valides. Pas de Mermaid dans les spines.
- Frontmatter complet dans les deux fichiers (`status: final`, `updated: 2026-12-13`).
- Mémoire de décisions : les entrées tardives du memlog sont bien reflétées (garde-fou de volume, Blessé, Malade, chrono 3 h 10 → 3 h 20).
