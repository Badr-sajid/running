---
title: Delta amont → UX (mise à jour 26/11)
base: commit 70c5609 (UX validée 22/11) → HEAD
sources:
  - prds/prd-running-2026-11-20/prd.md (25/11, §15, §16, FR-23, FR-24, NFR-10)
  - prds/prd-running-2026-11-20/addendum.md (25/11)
  - architecture/architecture-running-2026-11-22/ARCHITECTURE-SPINE.md (créé après 70c5609, mis à jour 25/11)
---

# Delta amont → UX — 26/11

Références : `EXP` = EXPERIENCE.md, `DES` = DESIGN.md, `mem` = .memlog.md (numéros de ligne). PRD cité par FR/§ (numéros de ligne de prd.md HEAD entre parenthèses quand utile). Spine cité par AD-x.

## 1. Conflits (UX actuelle ≠ amont actuel)

**C-1 — Question « Malade »**
- UX : « Symptômes au-dessus ou en dessous du cou ? » (EXP l.121, Flux 3 l.275) ; proposition « repos aujourd'hui, suite décalée » (Flux 3 l.276).
- Amont : FR-17 (l.226+) / UJ-4 : « fièvre ou symptômes sous le cou (poitrine, courbatures généralisées, troubles digestifs) ? » Oui → Séances annulées ≥ 5 j, reprise par paliers ≥ 48 h, pas de normal avant ~J10 ; Non → Séance du jour allégée ou annulée. Pas de « décalage ».
- Surfaces : sheet Empêchement, proposition d'Ajustement, Flux 3.

**C-2 — Question « Blessé »**
- UX : « Suspendre ou annuler le plan ? » (EXP l.121, Flux 3 l.278).
- Amont : FR-17 — une question à 3 réponses : douleur osseuse / à la marche / modifie la foulée / > 5/10 → suspension + conseil de consulter ; douleur légère ≤ 5/10 → Plan adapté (charge réduite, AD-21 *actif → actif*) ; « Autre » → choix suspendre / annuler.
- Surfaces : sheet Empêchement, nouvel état « Plan adapté », Flux 3.

**C-3 — Méthode 80/20**
- UX : « Méthode 80/20 + raison en une ligne » (EXP Flux 1 l.249) ; exemple `meta` « … · Méthode 80/20 » (DES l.523) ; maquettes key-plan-propose (l.199) et key-plan-actuel (l.198, 221, 252).
- Amont : FR-5 + §15.9 + AD-12 — liste v1 = Daniels (défaut) / polarisé ; 80/20 retiré ; raison déterministe qui dit honnêtement le faible écart entre Méthodes.
- Surfaces : Plan proposé, en-tête Plan actuel, maquettes.

**C-4 — Règle du volume hebdo +10 % plus « sécurité physique »**
- UX : mem l.59 range « volume +10 %/sem » et « blessures » parmi les garde-fous infranchissables ; EXP l.122/l.187 : tout garde-fou de sécurité franchi → « Enregistrer » désactivé.
- Amont : FR-5/FR-22 + §15.1 + AD-12 — le +10 %/sem devient **secondaire** (référence = dernière semaine non allégée) : la modification est **enregistrée avec avertissement** (« volume de la semaine 5 : +14 % par rapport à la semaine 3, dernière semaine non allégée ») ; blessures = plus un garde-fou déterministe en v1 (transmises au LLM).
- Surfaces : sheet Modifier (3 modes), états Plan « Modification refusée » / nouvel état « Enregistrée avec avertissement ».

**C-5 — Exemple de « pourquoi » fondé sur la CTL**
- UX : « Pourquoi cette séance — ta base est solide (CTL 42), on ajoute de l'intensité courte. » (EXP l.65, maquette key-accueil l.205).
- Amont : NFR-10 + AD-26 — la CTL est descriptive et ne fonde jamais une décision ; un « pourquoi » qui la cite comme raison contredit la règle.
- Surfaces : Voice & Tone, carte Séance du jour (maquette).

**C-6 — Microcopie du chrono irréaliste**
- UX : « ⚠️ Chrono jugé réaliste : 3 h 41 — d'après ton semi en 1 h 44 (mars 2026)… » (EXP l.89, validée).
- Amont : FR-4 — l'avertissement doit dire que les équivalences tendent à être optimistes [111] et que la source VDOT est faible [38] ; AD-13 : texte produit par un **gabarit backend**, chrono « réaliste » = borne VDOT actuelle + min(semaines ÷ 5 ; 4), VDOT max toutes distances.
- Surfaces : Nouvel Objectif (bannière + maquette key-nouvel-objectif).

**C-7 — Exemple et règle du surmenage**
- UX : « allégé car 🥵 ×3 et FC au repos +6 » (EXP l.191, Flux 2 l.270 « FC au repos +6 »).
- Amont : FR-16 (l.212+) — 3 🥵 + au moins un signal objectif (FC au repos **ou** durée de sommeil, moyenne 7 j vs Ligne de base ≥ 28 j) ; la raison cite l'écart mesuré, jamais un seuil présenté comme fait (« … FC au repos au-dessus de ta normale depuis 7 jours ») ; 2 signaux = proposition plus ferme.
- Surfaces : sheet Proposition de surmenage, Flux 2.

**C-8 — Durée de l'import initial**
- UX : « Ça peut prendre quelques minutes, ce n'est pas une erreur. » (EXP l.170, Flux 1 l.244).
- Amont : AD-2 — l'import peut **s'étaler sur plusieurs jours** (quotas), progression visible, pas de ⚠️.
- Surfaces : Import de l'historique (onboarding) ; question : l'app est-elle utilisable pendant l'import ?

**C-9 — Ressenti limité aux Courses « rattachées »**
- UX : sheet Ressenti accessible « Course détectée et rattachée » (EXP l.45, l.156) ; Détail Séance comme seul conteneur.
- Amont : FR-12 + §16.8 + AD-15/AD-23 — Ressenti pour **toute** Course postérieure à la validation du Profil, planifiée ou non, avec ou sans Plan actif ; Feedback global sans niveaux Plan/Objectif ; ordre chronologique si plusieurs.
- Surfaces : sheet Ressenti, Détail d'une Course libre (voir N-9).

**C-10 — Tes données, sortie longue et verdict d'allure**
- UX : sortie longue = « % du temps en zone FC » sur toute la Course (EXP l.145) ; allure brute implicite (l.142-143).
- Amont : FR-13 — Bloc FC > 60 min jugé sur les 2 premiers tiers, dérive affichée « à titre indicatif » ; allure jugée en **GAP** (intervals.icu), allure brute signalée si absente.
- Surfaces : table « Tes données », Ligne de Bloc, graphes.

**C-11 — Reprendre / refus d'une reprise**
- UX : Flux 3 l.279 « Reprendre ; nouvelle génération, Plan proposé, il valide » ; échecs : seul « 3 tentatives ratées → reste suspendu » (l.281).
- Amont : FR-17/FR-24 + AD-21 — la reprise est une `plan_revision` du **même** Plan, relue comme FR-6 ; **refuser la laisse suspendue** ; ≥ 14 j sans Course → Mode Reprise. Le flux ne dit pas le refus ni la Consigne.
- Surfaces : Plan proposé (variante révision), état *suspendu*.

## 2. Nouveaux besoins sans surface

**N-1 — Seuil d'allure dans la validation du Profil (FR-2, AD-27)** — l.93. Afficher le seuil estimé à confirmer/corriger ; repli 12 mois, sinon **saisie manuelle obligatoire** ; génération refusée tant qu'aucun seuil n'est confirmé. Manque : champ, aide, état « historique insuffisant », blocage de « Définir un objectif ».

**N-2 — Seuil d'allure visible dans Profil coureur (FR-3, FR-23)** — l.98, l.106. Valeur + date de mise à jour + historique des changements avec raison en une ligne. Manque : ligne/sous-page « Seuil d'allure » dans Plan › Profil coureur (EXP l.53).

**N-3 — Proposition de changement de seuil (FR-23, AD-4/AD-21/AD-27)** — Ajustement confirmé (« allures de la semaine prochaine plus rapides de 4 s/km : nouveau meilleur 5 km ») ; appliqué dès demain ; refus = seuil précédent, pas reproposée avant la revue suivante ; **sans expiration** ; confirmable sans Plan actif. Manque : sheet + microcopies + place dans l'ordre des sheets (N-20).

**N-4 — Mode Reprise (FR-24, AD-28)** — (a) proposition spontanée « 14 jours sans course → régénérer en Mode Reprise » sur Plan actif (`plan_revision`) ; (b) raison en une ligne « ton plan démarre en Mode Reprise parce que… » dans Plan proposé ; (c) indicateur de Mode Reprise actif sur Plan actuel/Accueil (durée ≥ 14 j). Manque : sheet, ligne de raison, badge/état.

**N-5 — Protocole Malade multi-jours (FR-17)** — la proposition doit montrer plusieurs Séances touchées (5 j annulés, paliers 48 h, ~J10) ; un nouvel Imprévu du même type remplace le protocole (AD-21). Manque : rendu « liste des Séances touchées » dans la sheet de proposition.

**N-6 — Signaux d'alarme et orientation (FR-17, §8)** — toujours affichés pour Malade (douleur thoracique, palpitations, essoufflement anormal → arrêt + avis médical) ; Blessé sérieux → « consulte un professionnel de santé » ; messages non diagnostiques. Manque : composant (bannière d'alerte santé ? ton ?) et microcopies.

**N-7 — Sensations attendues (FR-21, AD-9)** — l.275 : « tu dois pouvoir parler en phrases complètes ». Table fixe du code par `intensity_ref`. Manque : ligne dans Détail Séance (avant la Course), peut-être sur la carte Séance du jour. Fait partie de Q5.

**N-8 — Tes données : nouveaux chiffres éligibles (FR-14, AD-26)** — l.196 : FC à allure comparable et découplage allure/FC (sorties longues), dans le plafond 1 + 2, **descriptifs** (jamais verdict). Manque : révision de la table EXP l.141-146 (Q5) et libellé qui les distingue des chiffres de Conformité.

**N-9 — Détail d'une Course libre / sans Plan (FR-12, AD-22/23)** — une Course non planifiée a Ressenti + Feedback global, mais aucune surface ne la liste (pas de ligne dans le Plan, Accueil centré Séance du jour). Manque : point d'entrée (ligne « Course libre » dans la semaine ? Accueil ?) et état sans Plan actif.

**N-10 — Contexte du verdict (FR-13, OQ-4)** — température de la Course affichée comme contexte ; si absente, « l'app le dit » ; allure brute signalée quand la GAP manque ; dérive cardiaque indicative sur sortie longue. Manque : emplacement (sous l'en-tête du Détail Séance ? près de la Conformité ?) et microcopies.

**N-11 — Matrice « Ressenti seul » (AD-22)** — Conformité `not_evaluable` (tours ≠ Blocs, Course libre) : pas de case de Matrice. Manque : libellé de l'« État du jour » dans ce cas (EXP l.96-101).

**N-12 — Surmenage : observation seule et Lignes de base (FR-16, AD-29)** — défaut `overload_observation_only = true` : épisode « enregistré et **affiché** » sans proposition ; signal sans 28 j de Ligne de base ignoré « et l'application le dit ». Manque : où et comment afficher un épisode observé et l'état « Ligne de base en construction » (Profil coureur ? Synchro ?).

**N-13 — Durée de sommeil dans le Profil (FR-1, FR-3)** — l.98 : consultable avec tendances, comme la FC au repos. Manque : ligne dans Profil coureur › performances (mem l.37).

**N-14 — Garde-fou secondaire non bloquant (FR-22)** — état « Enregistrer actif + avertissement en une ligne » (bannière warning ? info ?) distinct du refus ; vaut aussi pour la demande à l'IA. Voir C-4.

**N-15 — Affûtage, semaine allégée, Reprise dans la vue semaine (FR-5, AD-12)** — Plan se termine par 2-3 semaines d'affûtage quand l'Objectif vise une Épreuve. Manque (optionnel) : repère dans `week-section` (« affûtage », « allégée », « reprise ») pour rendre la progression lisible (FR-5 « lisible avant l'acceptation »).

**N-16 — Raison du Plan en deux parties (AD-7, NFR-5)** — partie déterministe (Méthode + phrase honnête, Mode Reprise, renvoi au dernier Bilan) + partie LLM (Objectifs secondaires, récit). Manque : décider si on garde « une ligne » ou une ligne + un récit repliable dans Plan proposé.

**N-17 — Bilan (FR-8, AD-22/AD-24)** — à l'annulation : faits disponibles à cette date ; CTL étiquetée descriptive ; Conformité moyenne **hors** Courses non évaluables, avec leur nombre affiché ; « Arrêter » est précédé d'une synchro → état d'attente avant le Bilan. Manque : mention dans Blocs du Bilan (EXP l.133) et état d'attente.

**N-18 — Zones FC modifiées / activité sans GAP (AD-8, AD-18)** — messages informatifs non bloquants dans `sync_status` (« zones FC modifiées — appliqué au prochain Plan »). Manque : ligne dans l'onglet Synchro.

**N-19 — Rattachement tardif (AD-21)** — *manquée* → *réalisée* si une Course est rattachée plus tard (Plan actif) ; une *manquée* reste *manquée* après un Imprévu déclaré ensuite. Manque : transition d'état dans State Patterns (l.161).

**N-20 — Ordre des sheets bloquantes (AD-18 `GET /pending-actions`)** — Ressentis (chronologique) → rattachements → propositions `disruption` > `plan_revision` > `overload` > `pace_threshold` > `ai_edit`, une seule sheet à la fois. Manque : règle d'enchaînement dans Interaction Primitives / Component Patterns.

**N-21 — Proposition périmée ou expirée (AD-4)** — `409 PROPOSAL_STALE` à la confirmation ; expiration en fin de jour local (sauf seuil). Manque : message (« Le plan a changé depuis, voici la proposition mise à jour » ?) et disparition silencieuse.

**N-22 — Blessures dans le Profil (FR-5, AD-12)** — plus un garde-fou vérifié en v1 : le LLM justifie chaque Séance concernée. Manque (léger) : aide sous le champ blessures + renvoi « douleur sérieuse → Empêchement › Blessé ».

Vérifiés sans nouveau besoin UX : FR-6 (inchangé), FR-9 fractionné court en allure (déjà le cas), FR-14 relances/Arrêter (déjà couvert), NFR-4 coût IA (déjà couvert).

## 3. Questions ouvertes adressées à l'UX

- **PRD §12 (l.355)** : « Seule Q5 demande une mise à jour de l'UX. »
- **PRD §12 Q5 (l.360)** : « **Table type de Séance → chiffres de « Tes données »** : résolue en UX (`ux-designs/ux-running-2026-11-21/EXPERIENCE.md`), mais à mettre à jour pour intégrer la FC à allure comparable et le découplage (FR-14, 25/11), ainsi que les sensations attendues (FR-21). Libellés de la Matrice provisoires, ajustables à l'usage. »
- **PRD .memlog (finalize 25/11)** : « prochaine étape: bmad-architecture en Update, puis EXPERIENCE.md pour Q5 ».
- Aucun `[NOTE FOR UX]` dans prd.md, addendum.md ni le spine.
- **Héritées de review-reconcile-ux.md (archi, 1re passe) et pas tranchées côté UX** : R-9 « le brouillon d'une note est gardé localement […] Ou bien le champ est désactivé hors ligne. Il faut trancher entre les deux. » ; R-12 : la carte Bilan reste « tant qu'aucun Plan n'est *actif* ou *proposé* » (UX dit « tant qu'aucun nouveau Plan n'est lancé »).
- **Implicite** : saisie des épisodes de calibrage (AD-29, `calibration_episode` « écrits par un cas d'usage », Badr « date les épisodes connus ») — surface UI ou outil CLI seulement ?

## 4. Contraintes d'architecture touchant l'UX (absentes des spines)

- **A-1 Hors ligne en lecture seule (AD-18)** : dernière réponse GET en cache **avec sa date**, aucune mutation mise en file, **aucune sheet bloquante ouverte depuis le cache**. À refléter : actions désactivées hors ligne, sheet Ressenti différée, « Mes notes » (auto-enregistrement EXP l.118) hors ligne.
- **A-2 Pas de push (AD-6)** : tout est sondé (`GET /jobs/:id`), étapes à progression monotone ; une tâche interrompue reprend à sa dernière étape. Cohérent avec l'UX, mais « Analyse en cours » et « Je prépare ton plan » doivent survivre à une fermeture et réouverture de l'app.
- **A-3 Synchro idempotente (AD-6)** : tirer pour rafraîchir pendant une synchro rattache au même job ; chaîne ingestion → dbt → rattachement → revues → publications : la sheet Ressenti n'apparaît qu'en fin de chaîne (latence > lecture simple).
- **A-4 Synchro nocturne 03:00 (AD-20)** : *manquée*, *terminé* et expirations arrivent sans ouverture ; les propositions (seuil, reprise, surmenage) peuvent être prêtes dès l'ouverture du matin.
- **A-5 `sync_status` à deux volets + sauvegarde (AD-5, AD-18, AD-25)** : publication et ingestion, chacun avec un code de cause ; un échec de **sauvegarde** nocturne est visible dans `sync_status` ; messages informatifs. L'onglet Synchro (FR-10 seul, mem l.36) doit les accueillir.
- **A-6 Messages produits par le backend (AD-7, AD-12, AD-13, conventions)** : garde-fous, raisons, chrono irréaliste et protocoles viennent de gabarits backend ; les microcopies UX deviennent la spec de ces gabarits. `dry_run` fournit jours grisés et « Enregistrer » désactivé.
- **A-7 Erreurs typées (RFC 9457)** : `GUARDRAIL_VIOLATION`, `FEELING_REQUIRED`, `PROPOSAL_STALE`, `FEELING_ALREADY_SET` (idempotence du Ressenti) ; prévoir un rendu générique d'erreur réseau/serveur pour les mutations (pas encore spécifié côté UX).
- **A-8 Porte du Ressenti côté API (AD-23)** : aucun chiffre d'une Course éligible avant le Ressenti, sur **tous** les écrans (Bilan, Profil, graphes compris) — l'UX doit s'en assurer pour les écrans hors Détail Séance.
- **A-9 Publication via outbox (AD-5)** : une modification est enregistrée même si la publication échoue (⚠️ Synchro) ; « Resynchroniser » remet en file **toutes** les Séances à venir ; il n'y a pas d'état « publication en cours » par Séance.
- **A-10 Pas d'auth, Tailscale seul (AD-16, AD-17)** : inchangé ; un iPhone hors tailnet = app injoignable, à distinguer de « Hors ligne ».
- **A-11 Une Séance par jour (AD-9)** et semaines ISO lun–dim dans le fuseau de l'athlète : l'en-tête « Semaine N » doit suivre la semaine ISO (convention « Semaines »).

## 5. Sans impact UX

Stack et versions, DuckLake/dbt/medallion, Alembic, CI/GHCR/arm64, rôles Postgres, sauvegardes chiffrées restic et absence de données dans GitHub (NFR-2) hors affichage d'échec, multi-athlète latent, formule CS/régression et non-correction +5 %, facteurs de Daniels (valeurs), seuils VDOT 5/4, bandes des Méthodes et volume de bascule 70 km, semaine allégée ≤ 75 %, Treff/HRRc/EF écartés, fiabilité Apple Watch (addendum §3.1), FIT HealthFit (OQ-5, sauf repli Feedback global déjà couvert), OQ-1/OQ-2, REDs hors périmètre, protocole SM-5, paysage §7, v1.2/v2/v3 réécrits.
