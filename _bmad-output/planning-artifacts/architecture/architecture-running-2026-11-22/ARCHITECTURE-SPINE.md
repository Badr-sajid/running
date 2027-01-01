---
name: 'running'
type: architecture-spine
purpose: build-substrate
altitude: feature
paradigm: 'Monolithe modulaire à cœur hexagonal (ports & adaptateurs) + lakehouse ELT medallion (DuckLake)'
scope: 'Application de course à pied personnelle v1 — système complet (PWA, backend, pipeline de données, déploiement, exploitation)'
status: final
created: '2026-11-22'
updated: '2026-12-14'
binds: [FR-1, FR-2, FR-3, FR-4, FR-5, FR-6, FR-7, FR-8, FR-9, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, FR-16, FR-17, FR-18, FR-19, FR-20, FR-21, FR-22, FR-23, FR-24, NFR-1, NFR-2, NFR-3, NFR-4, NFR-5, NFR-6, NFR-7, NFR-8, NFR-9, NFR-10]
sources:
  - ../../prds/prd-running-2026-11-20/prd.md
  - ../../prds/prd-running-2026-11-20/addendum.md
  - ../../prds/prd-running-2026-11-20/research-digest.md
  - ../../research/domain-donnees-apple-watch-entrainement-course-2026-11-25/research.md
  - ../../ux-designs/ux-running-2026-11-21/EXPERIENCE.md
  - ../../ux-designs/ux-running-2026-11-21/DESIGN.md
companions: [.memlog.md, reviews/]
---

# Architecture Spine — running

## Design Paradigm

**Monolithe modulaire à cœur hexagonal, adossé à un lakehouse ELT medallion.**

- **Backend** : un seul programme Python, une seule image Docker, deux processus (`api`, `worker`). Le **domaine** est pur (aucune I/O) et contient toutes les règles du PRD. Il atteint le monde extérieur par des **ports**, implémentés par des **adaptateurs**.
- **Données** : deux natures.
  - L'**état de l'app**, c'est-à-dire ce que l'utilisateur ou l'app écrit, vit dans Postgres, base `app`.
  - Les **faits** lus dans intervals.icu vivent dans DuckLake : un catalogue Postgres (base `lake`) et des fichiers Parquet. Ils passent par `bronze` → `silver` → `gold`, et DuckDB sert de moteur de calcul sans état, piloté par dbt.
- **Front** : une PWA React mince, sans aucune règle métier.

| Couche | Répertoire | Contenu |
| --- | --- | --- |
| Domaine | `backend/src/running/domain/` | Machines à états, garde-fous, choix de la Méthode, Conformité, Matrice, détecteur de surmenage, Imprévus, rattachement, Seuil d'allure et zones d'allure, allure approximative, Mode Reprise, révision recommandée, VDOT, constructeur de Blocs et sensations attendues, Bilan, gabarits de raisons, validateur et extracteur de nombres des sorties LLM |
| Application | `backend/src/running/application/` | Cas d'usage (commandes et requêtes), définitions des ports (`Calendar`, `Facts`, `Llm`, `Repository`, `Credentials`, `Clock`) |
| Adaptateurs | `backend/src/running/adapters/` | `intervals/` (publication et ingestion EL), `llm/`, `persistence/` (base `app`), `facts/` (lecture de `gold`), `credentials/`, `clock/` |
| Entrées | `backend/src/running/api/`, `backend/src/running/worker/`, `backend/tools/` | Routeurs FastAPI, tâches Procrastinate, outil `calibrate` |
| Transformation | `data/dbt/` | Modèles et tests bronze, silver et gold |
| Présentation | `frontend/` | PWA React et client API généré |

```mermaid
flowchart LR
  subgraph IN["Entrées"]
    API["api FastAPI"]
    WRK["worker Procrastinate"]
    CLI["tools/calibrate"]
  end
  APP["application : cas d'usage + ports"]
  DOM["domaine pur"]
  subgraph AD["Adaptateurs"]
    CAL["intervals"]
    LLM["llm Anthropic"]
    PER["persistence Postgres app"]
    FAC["facts lecture gold"]
    CRED["credentials"]
    CLK["clock"]
  end
  API --> APP
  WRK --> APP
  CLI --> APP
  APP --> DOM
  CAL -.->|implémente un port| APP
  LLM -.->|implémente un port| APP
  PER -.->|implémente un port| APP
  FAC -.->|implémente un port| APP
  CRED -.->|implémente un port| APP
  CLK -.->|implémente un port| APP
```

## Invariants & Rules

### AD-1 — Sens des dépendances hexagonal

- **Binds:** all
- **Prevents:** un domaine qui appelle directement intervals.icu, Postgres ou le LLM, et devient intestable sans réseau ; un transport vers la montre non remplaçable (principe 6) ; un outil qui écrit en base sans passer par les cas d'usage.
- **Rule:** les dépendances vont dans un seul sens :
  - `domain/` n'importe que la bibliothèque standard et lui-même (régressions et statistiques par le module `statistics`) ;
  - `application/` dépend de `domain/` et définit les ports ;
  - `adapters/`, `api/`, `worker/` et `tools/` dépendent de `application/` et de `domain/`, jamais l'inverse.

  Aucun SDK tiers (intervals.icu, `anthropic`, SQLAlchemy, DuckDB, Procrastinate) n'est importé hors de `adapters/` et `worker/`. La règle d'import est vérifiée en CI (import-linter).

  Les adaptateurs sont branchés sur les ports par une couche d'assemblage, `running.bootstrap`, seule à connaître à la fois les entrées et les adaptateurs : voir [`docs/decisions/0002-assemblage-des-adaptateurs.md`](../../../../docs/decisions/0002-assemblage-des-adaptateurs.md).

### AD-2 — Deux magasins, une frontière en lecture seule

- **Binds:** FR-1, FR-3, FR-8, FR-11, FR-13, FR-16, NFR-3, NFR-6
- **Prevents:** un même fait écrit à deux endroits ; un état métier « raffiné » par un pipeline ; un `dbt run` qui écrase une donnée de l'utilisateur ; un cycle entre `app` et `gold`.
- **Rule:**
  - **Base `app`** : tout l'état écrit par l'utilisateur ou l'app. Elle ne change que selon AD-4.
  - **Lake** : uniquement les faits d'intervals.icu et leurs dérivés. Seule l'ingestion (EL, worker) écrit `bronze`, et seul dbt écrit `silver` et `gold`. L'ingestion couvre :
    - les activités, avec leur GAP moyenne, leur température météo moyenne, et leurs laps avec GAP par lap ;
    - les **streams FC, vitesse, GAP (si fournie) et altitude** ;
    - le wellness : FC au repos et **durée de sommeil** ;
    - la charge, la CTL et la Form ;
    - les réglages de sport : **zones FC**, FC seuil et `gap_model`. Le seuil et les zones d'allure d'intervals.icu ne sont jamais lus (AD-27).

    Ce que `silver` et `gold` n'extraient jamais est fixé par AD-26.
  - **Import initial.** Il couvre tout l'historique disponible pour les activités et le wellness, **du plus récent au plus ancien**. Les streams sont limités à une profondeur paramétrée, d'au moins 12 mois.
    - **`history_import`** (`app`) enregistre les lots : période, statut, erreur. Leur liste est fixée au départ, à partir de la première activité connue d'intervals.icu. Un lot est terminé quand son `dbt build` a réussi.
    - **`history_ready`** autorise « Continuer ». Il est vrai quand les lots des 12 derniers mois, ou de tout l'historique s'il est plus court, sont terminés. `history_ready` et la progression se lisent sur `history_import`, jamais sur `bronze` ou `gold`, par `GET /history-import`. Son passage à vrai déclenche l'amorçage du Seuil d'allure (AD-27).
    - Le reste arrive en arrière-plan, par lots (AD-6). La synchro n'ingère que ce qui est postérieur au début de l'import, et remet en file le premier lot non terminé si aucun ne l'est déjà.
    - Les records portent sur la période couverte par les streams. L'API renvoie la date de début de cette période avec chaque record. L'import peut durer plusieurs jours : la progression reste visible, et `sync_status` ne passe pas en ⚠️ pour autant. Après une erreur, il reprend au premier lot non terminé.
  - **Lectures croisées** :
    - l'app lit uniquement les modèles `gold` marqués comme interface, via le port `Facts` ;
    - dbt lit `app` en lecture seule, **en un seul instantané par exécution**, et seulement des faits saisis (`feeling`, `run_attachment`, Séances prévues) ;
    - aucun modèle `gold` ne dépend d'un résultat de domaine qui lui-même dépend de `gold`.
  - **Rôles Postgres distincts** (`app_rw`, `dbt_ro_app`, `lake_rw`) : la lecture seule est imposée par les droits, pas seulement par convention.

  Le tableau ci-dessous fixe le propriétaire de chaque entité.

| Entité (nom dans le code) | Propriétaire / magasin |
| --- | --- |
| `athlete`, `runner_profile` (`first_name`, blessures, disponibilités, jour de sortie longue, indisponibilités, fuseau, emplacement nutrition vide) | `app` |
| `pace_threshold` (Seuil d'allure versionné — AD-27) | `app` |
| `goal` (inclut `race_event` et `max_sessions_per_week`), `plan` (seuil épinglé, repères du Mode Reprise — AD-28), `workout`, `step`, `instruction` (Consigne) | `app` |
| `proposal` (athlète, Plan facultatif — AD-4), `disruption` (Imprévu), `adjustment`, `user_modification` | `app` |
| `run_attachment` (une ligne par Course éligible, `workout_id` facultatif), `feeling`, `compliance`, `feedback`, `run_note` (« Mes notes », portée par la Course, exclue de dbt et du LLM) | `app` |
| `overload_episode`, `calibration_episode` (AD-29), `revision_episode` (AD-30) | `app` |
| `plan_review` (Bilan de fin de Plan, figé — AD-24) | `app` |
| `parameter_set`, `llm_call`, `publication_outbox`, `sync_status`, `history_import`, `resolved_settings_snapshot` | `app` |
| Courses, laps, streams, FC au repos, durée de sommeil, charge, CTL, Form, zones FC, séries journalières (plus longue Course, volume, meilleur effort par distance en temps réel et en GAP) | lake (`gold`) |

La `method` est une liste fermée définie dans le code ; le Plan la référence par son code.

### AD-3 — Un seul propriétaire par calcul

- **Binds:** FR-4, FR-5, FR-8, FR-13, FR-14, FR-15, FR-16, FR-22, FR-23, FR-24, NFR-3
- **Prevents:** la même règle écrite en Python et en SQL, qui finit par diverger ; un outil de calibrage qui réécrit le détecteur à sa façon ; deux modèles de GAP dans une même série.
- **Rule:**
  - **Domaine (fonctions Python pures)** :
    - Conformité (temps en zone contre la plage résolue stockée, sur la fraction paramétrée), « Tes données », FC à allure comparable, découplage allure / FC, dérive cardiaque ;
    - Matrice, Seuil de surmenage, Lignes de base ;
    - garde-fous FR-5 et FR-22, plafond dépassé (AD-12), choix de la Méthode, `planned_distance` et `planned_duration` ;
    - Seuil d'allure et zones d'allure (AD-27), allure approximative (AD-8), Mode Reprise (AD-28), signaux de révision (AD-30) ;
    - VDOT et chrono irréaliste, Bilan de fin de Plan.
  - **GAP** : une seule source, la GAP d'intervals.icu. Une activité sans GAP est jugée en allure brute, ce qui est signalé, et elle n'entre pas dans la série des meilleurs efforts en GAP. Si OQ-4 montre que le **stream GAP n'existe pas**, toute la série des meilleurs efforts passe en allure brute, ce qui est signalé : une série ne mélange jamais les deux. L'app ne calcule jamais sa propre GAP.
  - **dbt (`gold`)** : uniquement des **faits et séries brutes, sans aucun paramètre métier**. Par exemple :
    - la plus longue Course et le volume par jour local ;
    - le meilleur effort par distance et par date, en temps réel et en GAP ;
    - les streams découpés par lap, sans agrégat dépendant d'une zone ;
    - les séries de charge, CTL, Form, FC au repos et durée de sommeil.
  - **Fenêtres et seuils** (30 jours, 16 semaines, 7 jours, 28 jours, 6 mois) : appliqués uniquement par le domaine sur ces séries, avec les valeurs de `parameter_set`.
  - **Rejeu.** Tout outil hors de l'app, par exemple le calibrage (AD-29), appelle les mêmes fonctions du domaine. Il ne les réécrit jamais.
  - **Contrôle** : chaque calcul a exactement un test qui le recalcule (NFR-8).

### AD-4 — Un seul chemin pour modifier l'état

- **Binds:** FR-5, FR-6, FR-7, FR-11, FR-16, FR-17, FR-18, FR-19, FR-22, FR-23, FR-24
- **Prevents:** un écran ou une tâche qui écrit directement en base et contourne les garde-fous ; une proposition confirmée sur un Plan qui a changé entre-temps ; deux écritures concurrentes sur le même Plan ; une proposition qui réécrit des allures périmées ; une version jamais montrée, appliquée en silence.
- **Rule:** toute modification de `app` passe par un cas d'usage de `application/`, dans **une transaction Postgres**.
  - **Verrou.** Un cas d'usage qui touche un Plan ou ses Séances commence par `SELECT … FOR UPDATE` sur la ligne `plan`, incrémente `plan.version`, puis revérifie les garde-fous (AD-12) **avant** le commit. Toute écriture dans `pace_threshold` prend en plus un verrou consultatif par athlète (`pg_advisory_xact_lock`).
  - **Forme d'une `proposal`.**
    - `kind` : `disruption`, `cap_breach`, `overload`, `ai_edit`, `pace_threshold` ou `plan_revision` ;
    - `scope` : `plan` ou `athlete` ;
    - `base_plan_version` (nul si `scope = athlete`) ;
    - `payload` : une **intention en références** (Séances visées, opérations, références d'intensité), **jamais une valeur résolue**. La résolution (AD-8) a lieu à l'application ;
    - exception : le `payload` d'une `plan_revision` contient le squelette validé (AD-9), `plan_rationale`, la date de génération, `pace_threshold_id`, `parameter_set_id` et, s'il y a lieu, les repères du Mode Reprise (AD-28). Rien n'est écrit dans `plan`, `workout` ou `step` avant l'acceptation ;
    - `dismissed_at` : date de « Décider plus tard ». La proposition reste ouverte, mais ne s'ouvre plus seule (AD-18).
  - **Confirmation.** Un seul cas d'usage, `confirm_proposal`, sous le verrou du Plan :
    - pour un `ai_edit`, toute Séance visée doit encore être *à venir* et ne pas avoir été modifiée depuis `base_plan_version`. `workout.revision` augmente à toute modification d'une Séance, nouvelle résolution comprise. Sinon, la réponse est `409 PROPOSAL_STALE` sans `replacement` : la demande est à refaire ;
    - une proposition déterministe (`disruption`, `cap_breach`, `overload`, `pace_threshold`) est **recalculée** sur l'état courant, jamais rejouée. Le front envoie l'empreinte de l'effet affiché (`effect_digest`, fournie par l'API). Si l'effet recalculé diffère, rien n'est appliqué : la réponse est `409 PROPOSAL_STALE` avec la nouvelle version dans `replacement`, à confirmer avec sa propre empreinte. Une seule fonction du domaine calcule l'effet et l'empreinte, pour l'affichage comme pour la confirmation ;
    - pour `pace_threshold`, la valeur estimée n'est jamais recalculée à la confirmation. L'empreinte porte sur la version proposée et la version en vigueur, pas sur la liste des Séances ;
    - une `plan_revision` suit la vérification d'acceptation de AD-21 (`409 PLAN_STALE`) ;
    - les garde-fous sont revérifiés par la fonction `check(before, after, moment)` de AD-12, selon sa matrice : `before` est le Plan courant, ou vide pour une `plan_revision` (vérification absolue).
  - **Expiration.** `disruption` et `ai_edit`, que l'utilisateur a lui-même demandés, expirent à la fin du jour local où ils ont été proposés. `confirm_proposal` le vérifie lui-même avec le port `Clock` et répond `409 PROPOSAL_EXPIRED`, sans attendre `advance_calendar`. `cap_breach`, `overload`, `pace_threshold` et `plan_revision` n'expirent pas : ils restent ouverts jusqu'à une autre transition de AD-21.
  - **Transitions.** Les transitions d'état passent uniquement par les machines à états de AD-21.

### AD-5 — Publication via une outbox transactionnelle

- **Binds:** FR-7, FR-9, FR-10, FR-17, FR-19, FR-22, FR-23, NFR-7, SM-7
- **Prevents:** une modification perdue quand intervals.icu échoue ; des doublons dans le calendrier ; une Séance déplacée supprimée par erreur ; deux chemins d'écriture vers intervals.icu ; un Plan d'essai publié sur le vrai compte avant le lancement.
- **Rule:**
  - **Enregistrement.** Un cas d'usage qui crée, modifie, déplace, annule ou résout à nouveau des Séances publiées écrit dans la **même transaction** une ligne `publication_outbox`. Cette ligne contient une **référence** (`workout_id`, opération `upsert` ou `delete`), jamais une copie du contenu.
  - **Publication.** Le worker regroupe les lignes en attente de chaque Séance, relit son état courant et le publie, une Séance à la fois. La tâche de publication est mise en file dans la même transaction, sur la file `interactive`, avec un verrou `publication` ; la synchro vide la même outbox sous le même verrou. Un **déplacement est un simple upsert** : la Séance garde son `external_id`, qui est son UUID stable. Une Séance annulée, ou les Séances à venir d'un Plan annulé ou suspendu, produisent un `delete`.
  - **Échec.** Un échec n'annule jamais la modification. Il passe le volet publication de `sync_status` à ⚠️, avec un code de cause.
  - **« Resynchroniser ».** Ce bouton remet en file toutes les Séances à venir du Plan actif.
  - **Interrupteur.** `PUBLICATION_ENABLED` est un réglage de **déploiement** (variable d'environnement, jamais `parameter_set`), **faux par défaut** : vrai sur le Mac, avec le compte de test ; faux sur le VPS jusqu'au lancement (AD-19). Seule la tâche de publication le lit.
    - Quand il est faux, les cas d'usage écrivent l'outbox comme d'habitude, mais aucune ligne n'est envoyée ni marquée comme publiée. Le volet publication de `sync_status` porte `PUBLICATION_DISABLED`, une information sans ⚠️, et « Resynchroniser » est refusé avec ce même code.
    - Au lancement, l'état d'essai est effacé, **outbox comprise**, avant de passer le réglage à vrai.
  - **Exclusivité.** La Publication est la **seule** écriture vers intervals.icu, et elle ne passe que par l'outbox. Seule exception, temporaire : l'outil d'essai de l'epic 1 appelle l'adaptateur directement, pour la seule Séance de test (AD-19) ; il est retiré dès que l'outbox existe (epic 3). La Publication ne porte que sur les Séances : le Seuil d'allure et les réglages de sport ne sont **jamais** écrits (AD-27). Toute écriture ajoutée plus tard passera par cette même outbox.
  - **Mécanisme (OQ-1, tranchée).** Avec la clé API, un upsert est un `POST /events/bulk?upsert=true` et une suppression un `PUT /events/bulk-delete` par `external_id`, l'UUID de la Séance. `icu_event_id` n'est pas stocké. La Séance est envoyée en texte `description`, sans ligne de titre, et relue par `workout_doc` ([`docs/decisions/0003-publication-intervals.md`](../../../../docs/decisions/0003-publication-intervals.md)).

### AD-6 — Tâches longues, deux files, sérialisation du lake

- **Binds:** FR-1, FR-5, FR-11, FR-14, FR-16, FR-23, FR-24, NFR-9
- **Prevents:** une génération de 2 min qui meurt avec une requête HTTP ; deux écritures DuckLake concurrentes ; un Feedback coincé derrière un `dbt build` ou une génération de Plan ; une pile de synchros lancées par des tirer-pour-rafraîchir successifs ; une revue décidée sur les faits d'hier ; la Course du jour bloquée derrière des années d'historique.
- **Rule:** toute opération qui peut durer plus d'environ 1 s est une tâche **Procrastinate**, exécutée par le `worker`. L'`api` répond `202` + `job_id`, puis `GET /jobs/:job_id` renvoie le statut, les **étapes à progression monotone** et le résultat. Deux files :
  - **`lake`** (concurrence 1, verrou `lake`) : la synchro complète, dans cet ordre fixe :
    1. ingestion incrémentale ;
    2. `dbt build` limité aux modèles touchés ;
    3. détection et rattachement (AD-22), avec la Conformité ;
    4. `advance_calendar` (AD-20), seulement si les étapes précédentes ont réussi ;
    5. `post_sync_reviews` : réestimation du Seuil d'allure (AD-27), sortie du Mode Reprise (AD-28), `evaluate_overload` (AD-29), `evaluate_cap_breach` (AD-12) et `evaluate_revision_need` (AD-30). Rien ne tourne tant que le Profil n'est pas validé ;
    6. publications.

    `POST /sync` est **idempotent** : le cas d'usage cherche d'abord une synchro en cours ou en attente et renvoie son `job_id`. Le `queueing_lock` ne couvre que les tâches en attente, et sert de garde-fou en cas de requêtes simultanées. La tâche quotidienne (AD-20) est cette même synchro, avec le même `queueing_lock`.

    L'**import initial** passe par la même file, découpé en tâches d'**un lot** chacune (ingestion, puis `dbt build` limité), de durée bornée par un paramètre. Chaque lot libère le verrou `lake` et met le suivant en file avec une priorité **inférieure** à celle de la synchro. Un lot ne lance ni rattachement, ni `post_sync_reviews`, ni publication.
  - **`interactive`** (concurrence ≥ 2, ne prend jamais le verrou `lake`, lit `gold` en lecture seule) : Feedback, génération et révision de Plan, demande à l'IA.

  **Réglages Procrastinate.** Les tâches `lake` utilisent `lock_mode="mutex"`. Une tâche périodique relance les tâches restées *en cours* après un arrêt brutal (`retry_stalled_jobs`), sans prendre le verrou `lake`. La concurrence se règle par worker : elle laisse toujours au moins deux places à `interactive` pendant qu'une tâche `lake` tourne.

  Pas de websocket ni de push : le front interroge l'état. Les tâches LLM ne sont pas relancées automatiquement par Procrastinate. Leurs tentatives sont gérées par le domaine (AD-7). Une tâche interrompue repart de sa dernière étape enregistrée. L'état du Plan, d'un Feedback et de l'import expose `active_job_id` et la dernière erreur, pour que le front retrouve une tâche après une fermeture de l'app.

### AD-7 — Le LLM propose, le domaine valide

- **Binds:** FR-4, FR-5, FR-6, FR-14, FR-19, FR-22, FR-24, NFR-2, NFR-4, NFR-5, NFR-10, SM-5, SM-6
- **Prevents:** un chiffre inventé affiché ; un Plan non validé publié ; un coût non mesuré ; une fuite des notes personnelles ; deux façons différentes de reconnaître un nombre dans un texte ; une raison du Plan sans propriétaire.
- **Rule:** tout appel au LLM passe par le port `Llm`.
  - **Sortie structurée systématique** (`output_config.format`) :
    - Plan et révision de Plan : squelette (AD-9) et `plan_rationale` ;
    - Feedback : `{strength, improvement, consequence}` ;
    - demande à l'IA : liste de modifications et « pourquoi », ou `unsupported` avec un code : `MULTI_WEEK`, `ADD_OR_REMOVE`, `GOAL_CHANGE` ou `UNCLEAR`. Chaque code a un texte du backend qui dit où aller. Ce résultat ne change rien et ne compte pas comme une tentative. Le domaine vérifie lui-même que toutes les Séances visées sont dans une seule semaine.
  - **Validation avant persistance.** Le domaine valide toute sortie avant de l'enregistrer. L'**extracteur de nombres**, unique et logé dans le domaine, normalise allures, durées, écarts et pourcentages. Il s'applique à **tout texte produit par le LLM** (`justification`, `plan_rationale`, « pourquoi », Feedback) : un nombre absent des faits fournis fait rejeter la sortie.
  - **Raison du Plan.** Elle a deux parties :
    - une partie **déterministe**, produite par un gabarit du backend : Méthode et phrase honnête sur le faible écart entre Méthodes, Mode Reprise et sa raison, référence au dernier `plan_review`, allure de course tirée du chrono réaliste (AD-8), modifications de l'utilisateur perdues par une régénération ;
    - une partie **LLM**, `plan_rationale` : Objectifs secondaires et récit.

    Un test vérifie que la raison cite le `plan_review` quand il existe (SM-6).
  - **Ce que le LLM ne produit jamais** : une valeur d'allure ou de FC (AD-8), un Bloc (AD-9), une Méthode (AD-12), un verdict de garde-fou, ou un nombre absent des faits qui lui ont été fournis.
  - **Faits transmis.** Les faits `decision` sont transmis tels quels. Les faits `descriptive` (AD-26) ne sont transmis qu'étiquetés « contexte, ne fonde aucun chiffre ni aucun choix ».
  - **Tentatives.** 3 au plus par cycle, et un refus du modèle compte comme une tentative échouée. Un cycle a aussi un **délai total**, paramétré : 5 min pour un Plan, 90 s pour un Feedback. Au-delà, il se termine en échec explicite.
  - **Journal.** Chaque appel écrit une ligne `llm_call` : usage, modèle, effort, tokens, coût, tentative et `job_id`.
  - **Données exclues du prompt.** Les **`run_note` n'entrent jamais dans un prompt**. Les **blessures** sont transmises avec l'obligation de justifier chaque Séance concernée (AD-12), sans formulation diagnostique.
  - **Réglages par usage** (`plan`, `feedback`, `ai_edit`) : modèle, effort (**toujours explicite**) et budget de temps. Valeur par défaut : `claude-opus-5-5`.

### AD-8 — Les cibles sont des plages résolues par le code

- **Binds:** FR-5, FR-9, FR-13, FR-22, FR-23, FR-24
- **Prevents:** des allures « hallucinées » ; une Conformité calculée contre une cible impossible à reproduire ; deux sources pour la même allure ; un Plan de reprise construit avec les allures d'avant l'arrêt ; des cibles FC qui changent en silence ; deux allures différentes affichées et comptées pour le même footing.
- **Rule:**
  - **Référence.** Une cible de Bloc est une **référence** : une zone parmi 5 (allure ou FC), une allure Daniels E, T, I, R ou M, ou `GOAL`, l'allure de course.
  - **Valeur résolue.** C'est toujours une plage `{low, high}`, en s/km pour l'allure et en bpm pour la FC. La Publication envoie l'allure exactement, en valeurs absolues, jamais en pourcentage d'un seuil d'intervals.icu. intervals.icu n'accepte pas de FC en bpm absolus : un Bloc ciblé en FC est publié **en zone d'intervals.icu** (`Zn HR`, ou `Zn-Zm HR` quand le regroupement fusionne des zones). La montre suit donc les zones en vigueur ; la plage en bpm du `step` reste la seule référence de la Conformité ([`docs/decisions/0003-publication-intervals.md`](../../../../docs/decisions/0003-publication-intervals.md)).
  - **Résolution d'une référence d'allure.** Le domaine utilise la **version de seuil épinglée sur le Plan** (`plan.pace_threshold_id`) et la table de pourcentages de AD-11 :
    - pour un Plan *actif*, c'est la version en vigueur (AD-27) ;
    - pour un Plan *proposé* ou une `plan_revision`, c'est la version candidate qui lui est attachée, éventuellement *estimée* si son origine est `recovery` (AD-28).
  - **Résolution de `GOAL`.** C'est le chrono visé divisé par la distance, élargi en plage par un paramètre. Si l'alerte de AD-13 est active, c'est le chrono réaliste qui sert, et la raison du Plan le dit. La valeur est figée sur le Plan à la génération : un changement du Seuil d'allure ne la modifie pas. Dans la bande d'intensité, elle est classée d'après l'allure obtenue, comparée aux zones, sans branche par distance (AD-10). En Mode Reprise, elle est interdite dans toute Séance datée **avant `recovery_end_on`**, la fin estimée du mode (AD-28), et permise à partir de cette date. La Séance `race` la garde toujours. La règle est vérifiée par `check` (AD-12).
  - **Résolution d'une référence FC.** Elle utilise les **zones FC d'intervals.icu** lues dans `gold`, à la construction ou à la reconstruction du `step`, puis reste figée. Une synchro qui constate un changement des zones FC le signale dans `sync_status`, sans effet bloquant (« appliqué au prochain Plan »). Aucune résolution n'est refaite automatiquement.
  - **Allure approximative d'un Bloc ciblé en FC.** Une seule fonction du domaine, `approx_pace(intensity_ref, pace_threshold)`, renvoie la plage de la zone d'allure de même numéro que la zone FC, pour le seuil du `resolved_settings_snapshot` de la Séance. Une nouvelle résolution met ce snapshot à jour pour tous les Blocs des Séances concernées, ceux en FC compris, sans changer leur plage FC. Elle sert à l'indication « ≈ » du Détail Séance et à `planned_distance` (AD-12). Elle est calculée à la lecture, jamais publiée, et n'entre jamais dans la Conformité. L'API renvoie aussi la valeur unique à afficher, le milieu de la plage arrondi à 5 s/km.
  - **Cinq zones, bornes finies.** Les zones d'allure de AD-11 ont toutes deux bornes finies. Les zones FC sont vérifiées **dès l'import** et à chaque génération. Plus de cinq zones : une table de regroupement paramétrée les ramène à cinq. Moins de cinq : la génération est refusée avec une cause claire ; un éventuel repli reste à décider avec Badr, si OQ-4 montre que le cas existe.
  - **Instantané.** Chaque résolution enregistre le `resolved_settings_snapshot` utilisé : `parameter_set_id`, `pace_threshold_id` et zones FC.
  - **Conformité.** Elle compare toujours le réalisé à la plage stockée sur le `step`, élargie de la tolérance : `[low − tol, high + tol]`.
  - **VDOT.** Elle ne sert qu'à l'alerte de chrono et au chrono réaliste (AD-13), dont `GOAL` peut dépendre. Elle ne fixe aucune autre allure.

### AD-9 — Séances structurées par le LLM en références, traduites par le code

- **Binds:** FR-5, FR-9, FR-21, FR-22, NFR-4, NFR-9
- **Prevents:** une génération trop lente ou trop chère ; deux façons de construire les Blocs selon l'origine de la Séance ; deux Séances le même jour ; un « but » de Séance périmé après une modification.
- **Rule:**
  - **Structure (révisée par les ADR 0007 et 0008).** Pour chaque Séance, le LLM produit `{date, type, format, blocks, justification}`. Chaque bloc a un nombre de répétitions et des étapes ; chaque étape a un rôle, une référence d'intensité et une durée ou une distance. Il ne donne jamais une allure ni une fréquence cardiaque : le code résout les références (AD-8) et refuse une structure risquée ou sans sens. Un bloc à une seule répétition est publié comme des étapes simples. La Méthode, le Mode Reprise et les repères des garde-fous lui sont **donnés** en entrée par le domaine (AD-12, AD-28). Il ne les choisit jamais.
  - **Épreuve.** Quand `goal` a un `race_event`, le code ajoute lui-même une Séance de type `race` à sa date, avec sa distance et un seul Bloc `GOAL`. Le LLM sait qu'elle existe, mais ne la produit jamais, et une réponse qui place une Séance ce jour-là est rejeté. Elle est publiée comme les autres. Une « date cible » n'en crée aucune. Le constructeur suit la présence d'un `race_event`, jamais la distance (AD-10).
  - **Une Séance par jour.** Il y a une unicité partielle `(plan_id, date)` sur les Séances non *annulées*. Une réponse qui place deux Séances le même jour est rejeté par le validateur, et cela compte comme une tentative.
  - **Un seul chemin.** La génération et la demande à l'IA partagent le même format, les mêmes contrôles de structure et la même résolution. Le code ne structure que ce qu'il fait seul : l'Épreuve, un type changé à la main, un Ajustement en footing. Une modification à la main sans l'IA garde la structure et ne change que le travail (ADR 0007).
  - **Ciblage par type de Bloc (FR-9).** Allure pour les Blocs fractionné, tempo, seuil et allure de course. FC pour l'échauffement, la récupération, le retour au calme, le footing et l'endurance.
  - **Sensations attendues (FR-21).** Elles viennent d'une table fixe du code, indexée par l'`intensity_ref` de la Séance, que le constructeur applique. Le LLM ne les produit jamais.
  - **But de la Séance.** Il vient de la `justification` du LLM. Une Séance construite ou modifiée de façon déterministe reçoit le but du gabarit de son type, et la `justification` est effacée.
  - **Traduction.** Le passage à la syntaxe `description` d'intervals.icu est une fonction déterministe unique, testée par un aller-retour.

### AD-10 — Généricité : aucune logique liée à une distance ou à un Objectif

- **Binds:** all
- **Prevents:** des branches `if marathon` qui figent le produit sur un Objectif, en v1 comme dans les versions suivantes.
- **Rule:** aucune règle du code ne dépend d'une distance, d'une Épreuve ou d'un Objectif particulier. Toutes les distances suivent les mêmes règles. Un comportement qui varie selon la distance est un **paramètre** (AD-11), jamais une branche. C'est le cas de l'affûtage, par plages de distance.

### AD-11 — Paramètres versionnés par athlète

- **Binds:** FR-4, FR-5, FR-13, FR-14, FR-16, FR-17, FR-23, FR-24, NFR-3, NFR-4
- **Prevents:** un recalibrage qui demande un redéploiement ; un Feedback passé impossible à recalculer ; un Plan existant que l'on revérifie avec des seuils différents de ceux qui l'ont produit ; deux Séances d'un même Plan résolues avec deux tables différentes.
- **Rule:**
  - **Où vivent les valeurs.** Toutes les valeurs ajustables sont dans un `parameter_set` versionné et immuable, propre à l'athlète. Cela couvre :
    - tolérances de Conformité, durée minimale d'un Bloc jugé en FC (5 min), fraction de la sortie longue jugée en FC (deux tiers) et durée à partir de laquelle elle s'applique (60 min), garde-fous et fenêtres, bandes des Méthodes et classement des références en zones, largeur de la plage `GOAL`, regroupement des zones FC, volume de bascule vers le polarisé (défaut : 70 km/semaine), affûtage par plages de distance ;
    - Seuil de surmenage (multiple de la variabilité, Ligne de base minimale), ampleur des allègements, drapeau `overload_observation_only` (**défaut : `true`**) ;
    - Seuil d'allure : distances retenues pour la régression, nombre minimal de distances (2), fenêtre (16 semaines), fenêtre d'amorçage (12 mois), période de revue, écart minimal pour proposer, table des pourcentages des zones d'allure et des allures Daniels ;
    - Mode Reprise : 14 jours sans Course, durée minimale (14 jours), table des facteurs de désentraînement, 50 % du volume ;
    - révision recommandée (AD-30) : 14 jours sans Course, fenêtre de 14 jours, part de Séances manquées (50 %), nombre minimal de Séances prévues (3), nombre de Séances *non respectées* d'affilée (3) ;
    - protocoles Malade et Blessé (durées, paliers) et doses d'allègement de l'addendum §2.2 ;
    - rattachement : part de la distance prévue sous laquelle on demande (50 %) ; attente de la Course de l'Épreuve (3 jours) ; horizon du plafond dépassé (7 jours) ; bornes de saisie du Seuil d'allure ;
    - import : profondeur des streams, durée maximale d'un lot ;
    - heuristique VDOT ;
    - modèle, effort, budget de temps et délai total du LLM ;
    - budget IA, seuil d'alerte à 80 % et taux €/$.
  - **Valeurs par défaut.** Elles sont écrites dans le code. Toute modification crée une nouvelle version, par un cas d'usage.
  - **Version épinglée par le Plan.** Elle sert à toute résolution de cible, à tout protocole d'Ajustement et à toute revérification des garde-fous de ce Plan. Une nouvelle version n'atteint un Plan existant qu'à sa prochaine génération ou révision.
  - **Version courante.** Elle sert à la génération, à l'estimation du Seuil d'allure, au détecteur de surmenage, à la Conformité et au Feedback. Chaque `plan`, `compliance`, `feedback`, `plan_review` et `overload_episode` enregistre la version qu'il a utilisée.
  - **Exclusion de dbt.** dbt ne lit jamais `parameter_set` (AD-3).

### AD-12 — Garde-fous : définitions, familles et moments

- **Binds:** FR-4, FR-5, FR-16, FR-17, FR-18, FR-19, FR-22, FR-24
- **Prevents:** deux epics qui définissent différemment la « semaine », la « semaine allégée », la « bande de la Méthode », la fenêtre de 30 jours ou ce qui est contournable ; un Ajustement de réduction qui déclenche une régénération ; une demande à l'IA refusée là où la même modification à la main serait acceptée.
- **Rule:** chaque garde-fou a un `id` stable, une famille et un **moment** : `always` ou `generation_only` (garde-fous qui imposent un minimum). Une seule fonction, `check(before, after, moment)`, les évalue tous. C'est elle qui sert au `dry_run` et à la confirmation.
  - **Calendrier évalué.** Une seule fonction, `unified_calendar(as_of)`, le construit en mémoire :
    - semaines **ISO, du lundi au dimanche, dans le fuseau de l'athlète** ;
    - volume en **distance (m)**, obtenu par une seule fonction `planned_distance(workout)`, qui convertit un Bloc en durée avec la borne lente de sa plage d'allure résolue, ou de son `approx_pace` (AD-8) s'il est ciblé en FC ;
    - le réalisé (séries `gold`) pour les jours passés, et le prévu (Plan candidat) pour les jours à venir ;
    - le jour J (`Clock`) compte les Courses réalisées de J **et** les Séances de J encore *à venir* ;
    - les Séances *manquées* et *annulées* n'y figurent pas ;
    - en Mode Reprise, le calendrier est tronqué à `recovery_started_on` (AD-28).
  - **Choix de la Méthode.** Une fonction déterministe du domaine, jamais le LLM. La Méthode par défaut est Daniels. On passe au polarisé quand la moyenne des 8 dernières semaines non allégées dépasse le volume de bascule (AD-11). La liste fermée v1 contient deux Méthodes : `daniels` et `polarized`.
  - **Hausse de risque.** C'est une hausse de la distance d'une Séance, de la **référence** d'intensité d'un Bloc ou du volume d'une semaine. L'intensité se compare toujours en références, jamais en valeurs résolues : une nouvelle résolution après un changement de seuil n'est pas une hausse.
  - **Sécurité physique** : infranchissable pour toute hausse de risque.
    - `always` : distance d'une Séance, sortie longue comprise, ≤ 115 % (paramètre, ADR 0005) de la plus longue Course réalisée ou Séance à venir sur `[d − 30, d − 1]`, où d est la date de la Séance. **Seule exception : la Séance `race`**, qui n'est jamais contrôlée et n'entre jamais dans la référence, ni elle ni la Course qui lui est rattachée.
    - `always` : pendant 7 jours après un Ajustement de surmenage, **toute hausse manuelle** d'une Séance qu'il a allégée est refusée. La Séance porte l'`adjustment_id` qui l'a allégée.
    - `always` : en Mode Reprise, volume de la première semaine ≤ 50 % de `last_normal_week_volume_m`, et première Séance ≤ `last_normal_week_longest_m` (AD-28).
    - `always` : en Mode Reprise, aucun Bloc `GOAL` dans une Séance datée avant `recovery_end_on`, hors Séance `race` (AD-8). Avancer une Séance `GOAL` avant cette date compte comme une hausse de risque.
    - `generation_only` : une semaine allégée toutes les 3 ou 4 semaines. Elle est définie par un volume ≤ 75 % de celui de la dernière semaine non allégée.
    - `generation_only` : bande d'intensité de la Méthode, mesurée par semaine ISO, en temps prévu (`planned_duration`) par catégorie, **hors affûtage** et hors Séance `race`. Le domaine donne au LLM, avant la génération, le temps d'intensité permis par semaine. Chaque référence est classée par une table de AD-11 : une référence Daniels compte dans sa catégorie, et une zone compte dans la catégorie correspondante. Pour le polarisé, la Z1 du modèle à trois zones correspond à Z1-Z2 des cinq zones.
      - Polarisé : Z1-Z2 ≥ 75 %, Z3 ≤ 10 %, Z4-Z5 ≥ 10 %.
      - Daniels : la majorité du temps en allure E (Z1-Z2 ≥ 50 %, paramètre), avec T ≤ 10 %, I ≤ 8 % et R ≤ 5 %.
    - `generation_only` : affûtage final quand l'Objectif vise une Épreuve. Durée et réduction de volume sont des paramètres par plage de distance (AD-10). Intensité et fréquence sont maintenues. La Séance `race` n'entre pas dans ce volume. Une révision à moins de 4 semaines de l'Objectif raccourcit l'affûtage au temps restant.
  - **Secondaire** : volume hebdomadaire ≤ +10 % par rapport à la **dernière semaine non allégée**. Le message nomme la semaine de référence. En Mode Reprise, la référence est la dernière semaine non allégée depuis `recovery_started_on`. La Séance `race` n'y compte pas.
  - **Préférences du Profil** : disponibilités, jour de la sortie longue et périodes d'indisponibilité, stockés **dans `runner_profile` seul** : le formulaire Objectif les modifie là. S'y ajoute `goal.max_sessions_per_week`, un maximum, hors Séance `race`. Un changement n'atteint un Plan existant qu'à sa prochaine révision. La Séance `race` ignore ces préférences. Elles sont toujours respectées par les Plans générés, et contournables ponctuellement par une modification de l'utilisateur, sans changer le Profil.
  - **Matrice des moments.** Elle est fermée : un nouveau cas d'usage doit s'y ranger.

    | Cas d'usage | `always` | `generation_only` | Secondaire | Préférences |
    | --- | --- | --- | --- | --- |
    | Génération, refus avec Consigne, `plan_revision` (« Reprendre », « Revoir le plan », recommandation acceptée) | oui, absolu | oui, sur les semaines générées ; à moins de 4 semaines de l'Objectif, l'affûtage seulement | refus | respectées |
    | Acceptation d'un Plan *proposé* ou d'une `plan_revision` (AD-21) | oui, absolu | non | rien | — |
    | Modification à la main, déplacement, demande à l'IA | oui, avant / après | non | avertissement persisté sur `user_modification` | contournables |
    | Ajustement déterministe (Imprévu, plafond dépassé, surmenage, Blessé « adapté ») | oui, avant / après | non | rien | contournables |
    | Nouvelle résolution après un changement de seuil, `advance_calendar` | non | non | rien | — |

    « Avant / après » : une modification n'est refusée que si elle **crée ou aggrave** une violation `always` **en augmentant** le risque. Une réduction n'est jamais refusée, et un Ajustement de réduction ne déclenche jamais de régénération.
  - **Plafond dépassé** (FR-18). `evaluate_cap_breach`, idempotent et sans LLM, tourne dans `post_sync_reviews` pour un Plan *actif*.
    - **Condition** : une Séance des 7 prochains jours (paramètre) dépasse le plafond par sortie. Une Séance *manquée* seule ne déclenche rien.
    - **Effet** : une seule `proposal` `cap_breach`, qui ramène au plafond, dans l'ordre des dates, **toutes** les Séances suivantes qui le dépassent. La Séance `race` n'est jamais réduite.
    - **Refus** : définitif pour les Séances listées, qui portent `cap_warning` (écart affiché avec ⚠️) et n'entrent plus dans une nouvelle proposition.
    - **Imprévu et surmenage** : leur propre proposition calcule déjà ces réductions, sans en créer une seconde.
    - **Tranche 1** (PRD §9.1) : `cap_warning` seul, sans `proposal`.
  - **Blessures en v1** : aucun garde-fou déterministe. Le LLM les reçoit et justifie chaque Séance concernée. Une blessure sérieuse passe par l'Imprévu « Blessé » (AD-21). Le modèle de données réserve la place des contraintes structurées pour la v1.1.
  - **Résultat** : `{refused: [{id, code, params, message}], warnings: [...], informational: [...]}`. Le message en français est produit par le backend, qui en est la seule source. Le `dry_run` permet au front de désactiver « Enregistrer » et de griser les jours interdits sans dupliquer la règle.

### AD-13 — Chrono irréaliste

- **Binds:** FR-4
- **Prevents:** une alerte calculée différemment selon l'écran ou la distance.
- **Rule:**
  - **Condition d'alerte** : la **VDOT requise** par le chrono visé dépasse **la VDOT actuelle + min(semaines du Plan ÷ 5 ; 4)**.
  - **VDOT actuelle** : la plus haute VDOT tirée des meilleurs efforts **en temps réel** des 6 derniers mois (série `gold`), toutes distances confondues.
  - **Chrono affiché comme réaliste** : celui qui correspond à la borne de la condition d'alerte.
  - **Usage** : tant que l'alerte est active, ce chrono sert aussi à résoudre `GOAL` (AD-8), même après « Garder mon chrono ». Le chrono visé reste celui de l'Objectif et du Bilan.
  - **Calcul** : même formule de Daniels pour toutes les distances (AD-10).
  - **Paramètres** : 5 et 4 sont réglables (AD-11).
  - **Texte** : produit par un gabarit du backend, qui mentionne l'optimisme des équivalences et la faiblesse de la source VDOT. Le LLM n'en produit pas.
  - **Non bloquante** : elle passe par `POST /goals:check`, sans rien enregistrer.

### AD-14 — Temps : dates locales, fuseau de l'athlète

- **Binds:** FR-7, FR-11, FR-12, FR-16, FR-18, FR-22
- **Prevents:** une Course de 23 h 30 rattachée au lendemain ; une Séance marquée manquée trop tôt ; des Ressentis traités dans le mauvais ordre.
- **Rule:**
  - **Séance.** Elle a une **date locale** (`DATE`), sans heure.
  - **Course.** Elle porte `started_at` (`timestamptz`) et sa date locale, calculée dans le fuseau de l'athlète.
  - **Horodatages techniques.** Ils sont en UTC.
  - **Règles liées au jour.** Toutes se calculent dans le fuseau stocké dans le Profil, par une seule fonction du domaine. Le jour courant vient **uniquement** du port `Clock` (AD-20).
  - **Ordre.** Les Ressentis en attente et la série de 3 🥵 (FR-16) suivent l'ordre de `started_at`, Courses non planifiées comprises.

### AD-15 — Ingestion idempotente

- **Binds:** FR-1, FR-11, FR-12, NFR-7
- **Prevents:** une activité comptée deux fois ; des centaines de Ressentis demandés pour l'historique importé ; un dépassement de quota sans repli.
- **Rule:**
  - **`bronze`** : ajout seul, avec le JSON brut, l'identifiant intervals.icu et `fetched_at`.
  - **`silver`** : déduplique par identifiant d'activité et garde la dernière version. Une activité supprimée dans intervals.icu est marquée `source_deleted`. Son rattachement et son Ressenti sont conservés, et rien n'est recalculé.
  - **Courses éligibles.** Seules les Courses dont `started_at` est **postérieur à la première validation du Profil** entrent dans le cycle Ressenti et Feedback, qu'elles soient planifiées ou non. L'historique importé sert de faits uniquement.
  - **Quotas.** Un limiteur unique dans l'adaptateur impose un plafond local (environ 8 requêtes/s) et un backoff exponentiel sur les réponses 429 et 5xx, sans dépendre d'un en-tête de quota.

### AD-16 — Multi-athlète latent

- **Binds:** NFR-6
- **Prevents:** un identifiant figé dans le code, qui empêcherait d'ajouter un deuxième Profil.
- **Rule:**
  - **`athlete_id`.** Toute table d'`app` le porte, ainsi que toute table du lake qui contient des données d'athlète.
  - **Identifiants externes.** Ceux d'intervals.icu et la clé du LLM sont lus via le port `Credentials`, par athlète. En v1, ce port lit des variables d'environnement.
  - **Aucun identifiant d'athlète en dur** dans le code.
  - **Authentification.** Il n'y en a pas en v1 : l'API résout un athlète unique, configuré au démarrage.

### AD-17 — Réseau et confidentialité

- **Binds:** NFR-1, NFR-2
- **Prevents:** une exposition publique ; une clé dans le bundle du front ; des données personnelles lisibles chez un tiers non prévu, GitHub compris.
- **Rule:**
  - **Aucune exposition sur Internet.** La seule entrée est Tailscale Serve (HTTPS du tailnet, MagicDNS, nom de machine neutre), qui transmet à Caddy.
  - **Clés.** Elles n'existent que dans l'environnement du backend.
  - **Front.** Il n'appelle que l'`api`.
  - **Tiers destinataires.** Les seuls qui reçoivent des données **en clair** sont intervals.icu et Anthropic. L'hébergeur du VPS est un tiers accepté : les données y sont stockées, sans chiffrement applicatif. GitHub (dépôt et CI) ne reçoit **aucune donnée d'athlète** : les fixtures de test sont synthétiques ou anonymisées.
  - **Sauvegardes.** Elles sont **chiffrées sur le VPS avant leur envoi** (restic), et la clé est conservée hors du fournisseur de stockage.

### AD-18 — Contrat front / back

- **Binds:** FR-10, FR-12, FR-16, FR-17, FR-20, FR-21, FR-23, all UI
- **Prevents:** des types d'API recopiés à la main ; une règle métier dupliquée dans le front ; un format d'erreur différent selon l'écran ; une sheet ouverte deux fois ou dans le désordre ; une proposition fermée qui se rouvre seule à chaque ouverture de l'app.
- **Rule:**
  - **Client généré.** OpenAPI (FastAPI) est l'unique source du contrat. Le client TypeScript est **généré** et vérifié en CI : une régénération ne doit produire aucun diff.
  - **Front sans règles.** Il ne contient aucune règle métier. Chaque Séance arrive avec un **`display_state` calculé par le domaine** (à venir, en attente de la course, réalisée, manquée, annulée), accompagné des actions permises et des jours sélectionnables, semaine par semaine.
  - **État de l'Accueil et du hub.** L'API renvoie un seul `home_state`, calculé par le domaine, dans cet ordre de priorité : Plan *actif* (dont attente de la Course de l'Épreuve), *suspendu*, *proposé*, *terminé* ou *annulé* sans nouvel Objectif, aucun Plan. Le front ne le déduit jamais.
  - **`GET /pending-actions`.** Il renvoie les actions en attente **dans cet ordre**, chacune avec `blocking` et `auto_open` :
    1. Ressentis des Courses au rattachement déjà tranché, dans l'ordre de `started_at` (`blocking`) ;
    2. confirmations de rattachement, chacune suivie du Ressenti de sa Course (`blocking`) ;
    3. propositions et recommandation de révision, dans l'ordre `disruption` > `cap_breach` > recommandation de révision (AD-30) > `plan_revision` > `overload` > `pace_threshold` > `ai_edit`. Elles ne sont renvoyées que s'il ne reste aucune action `blocking`, et jamais si elles sont expirées au sens de `Clock`.

    Le front affiche une seule sheet à la fois, dans cet ordre, et n'ouvre seul que les actions `auto_open`.
  - **« Décider plus tard ».** Ce choix enregistre `dismissed_at` **côté serveur** et passe `auto_open` à faux. La proposition reste dans la réponse, pour la ligne « Proposition en attente ». Fermer la recommandation de révision est au contraire une réponse définitive (AD-30). Un Plan *proposé* n'est pas une proposition : il est signalé par l'état du Plan.
  - **`sync_status`.** Il a trois volets, publication, réception des Courses et sauvegarde, chacun avec un code de cause, plus des messages informatifs non bloquants (zones FC modifiées, activité sans GAP, publication désactivée — AD-5).
  - **Erreurs.** Elles suivent RFC 9457 avec un `code` stable.
  - **Hors ligne.** Le front affiche la dernière réponse GET en cache, avec sa date, **en lecture seule**. Aucune mutation n'est mise en file, et aucune sheet bloquante ne s'ouvre depuis le cache.

### AD-19 — Porte de mise en usage

- **Binds:** NFR-8, FR-1, FR-9, FR-16, SM-1..SM-6
- **Prevents:** une version instable en usage ; un chiffre affiché sans test ; un test de contrat qui pollue le vrai calendrier ; un budget de latence jamais mesuré ; un détecteur de surmenage non calibré qui propose des Ajustements.
- **Rule:** les conditions suivantes doivent toutes être remplies.
  - **Déploiement.** Seul un **tag avec une CI verte** est déployé.
  - **Stories.** Une story n'est terminée qu'avec ses tests, et chaque chiffre affiché a un test qui le recalcule.
  - **Contrats intervals.icu.** Chaque appel a un test de contrat (fixtures en CI) et un **aller-retour réel sur le compte intervals.icu de test**. Aucun fichier FIT réel n'entre dans le dépôt.
  - **Compte intervals.icu réel.** Avant le lancement, il ne sert qu'à ceci :
    - **lecture** : pour OQ-4 à OQ-6, puis, dès l'epic 2, pour l'import de l'historique et les synchros, depuis le VPS. Rien n'y est écrit ;
    - **écriture** : **une seule Séance de test**, depuis la version déployée sur le VPS et après OQ-1. Elle peut être **republiée**, sous le même `external_id`, pour les trois cas de seuil d'OQ-4, puis elle est supprimée. Badr change lui-même le seuil d'intervals.icu, un jour sans autre séance prévue à la montre, puis remet sa valeur d'origine : l'app ne l'écrit jamais (AD-27).
    - **Amendement du 27/12/2026 (story 1.5).** Cette écriture passe par `tools/trial_workout.py`, lancé par le service `intervals-trial` de l'image déployée. Chaque commande qui écrit exige `--athlete`, et elle est refusée si la clé appartient à un autre compte. Elle ne touche que la Séance d'UUID fixe. La Séance cible la FC en zones d'intervals.icu (ADR 0003). La commande `fit` montre le fichier que reçoit la montre. Sans seuil d'allure dans intervals.icu, ce fichier n'a pas de cible d'allure : c'est le cas « vide » d'AR69. Procédure : [`docs/procedures/story-1-5-seance-sur-la-montre.md`](../../../../docs/procedures/story-1-5-seance-sur-la-montre.md). Outil retiré le 01/01/2027 (story 3.12).

    Toute autre écriture attend le lancement (`PUBLICATION_ENABLED`, AD-5).
  - **LLM en CI.** Aucun appel réel : un faux adaptateur à réponses enregistrées le remplace.
  - **Avant la première mise en usage**, c'est-à-dire avant de courir le premier Plan, squelette compris :
    - une restauration de sauvegarde réussie ;
    - les budgets NFR-9 mesurés sur le VPS : première tentative (Feedback < 30 s, Plan < 2 min), délai total (90 s et 5 min), et 30 s entre l'ouverture de l'app et la question du Ressenti, à recaler après OQ-2 ;
    - pour le surmenage, **soit** un rapport de `tools/calibrate` qui atteint le critère de FR-16, **soit** `overload_observation_only = true` vérifié en prod.

    `PUBLICATION_ENABLED` ne passe à vrai sur le VPS qu'une fois ces conditions remplies et l'état d'essai effacé (AD-5).

### AD-20 — Horloge et transitions temporelles

- **Binds:** FR-7, FR-8, FR-11, FR-18, FR-23, FR-24, SM-6
- **Prevents:** une epic qui marque « manquée » par une tâche nocturne pendant qu'une autre la calcule à la lecture ; l'heure UTC du serveur utilisée à la place du fuseau ; un Plan terminé dont le Bilan n'existe pas ; une Séance marquée *manquée*, ou un Bilan figé, avant l'arrivée de la Course du jour ; une tâche quotidienne qui tourne en même temps qu'une synchro.
- **Rule:**
  - **Port `Clock`.** C'est la seule source de l'instant et du jour local. Tout appel à `now()` ou `today()` en dehors de ce port est interdit, et la CI le vérifie.
  - **`advance_calendar`.** Ce cas d'usage unique et idempotent applique les transitions dues au seul passage du temps, en passant par AD-21 : Séance *manquée*, Plan *terminé*, Plan *suspendu* dont la date d'Objectif est dépassée, fin d'un Imprévu, Bilan devenu possible (AD-24), expiration des propositions datées (AD-4). Il tourne dans chaque synchro **après le rattachement** (AD-6). Si l'ingestion échoue, ses transitions attendent la synchro suivante. Les revues qui lisent des faits (seuil, Mode Reprise, surmenage, révision recommandée) tournent ensuite, dans `post_sync_reviews`.
  - **Tâche quotidienne.** À 03:00 heure locale de l'athlète, elle met en file une **synchro complète** sur la file `lake`, avec le même `queueing_lock` que `POST /sync`. Si aucune synchro n'a réussi depuis 03:00 (serveur arrêté, source en panne), elle est remise en file à l'heure suivante.
  - **États stockés et état affiché.** Les états *manquée* et *terminé* sont **stockés**. « En attente de la course » est un état d'affichage, déduit de la date.

### AD-21 — Machines à états normatives

- **Binds:** FR-5, FR-6, FR-7, FR-12, FR-14, FR-17, FR-18, FR-19, FR-23, FR-24
- **Prevents:** des transitions inventées séparément par chaque epic, par exemple un « Reprendre » qui crée un nouveau Plan et laisse des doublons dans intervals.icu, ou un seuil de reprise jamais confirmé ; un Plan activé avec des Séances déjà passées ou des garde-fous calculés sur des faits périmés.
- **Rule:** seules les transitions ci-dessous existent. Leurs effets se produisent dans la même transaction (AD-4, AD-5). Des index uniques garantissent, par athlète, **au plus un Plan *actif* ou *suspendu***, **au plus un Plan *proposé***, **au plus une `proposal` *ouverte* par `kind`**, au plus un Seuil d'allure *estimé* hors origine `recovery`, et au plus un *estimé* `recovery` par Plan *proposé* ou `plan_revision` qui l'épingle. Un *estimé* ne remplace qu'un *estimé* de la même portée.

**Vérification d'acceptation.** Une seule fonction du domaine, `acceptance_check`, s'applique à un Plan *proposé* et à une `plan_revision`. Elle est appelée à la lecture, pour prévenir, et à l'acceptation, sous verrou. L'acceptation est refusée avec `409 PLAN_STALE` et ses raisons si :

- une Séance proposée est datée d'avant aujourd'hui ;
- un arrêt d'au moins 14 jours est constaté et il reste moins de 4 semaines avant l'Objectif (voir plus bas) ;
- un garde-fou `always` n'est plus respecté sur le calendrier courant ;
- le constat d'arrêt, `recent_break` (AD-28), n'est plus le même qu'à la génération ;
- une Séance proposée tombe un jour où le Plan a déjà une Séance *réalisée* ;
- pour une `plan_revision`, un Imprévu ou un Ajustement a été confirmé depuis la génération, ou une Séance à venir a été modifiée, déplacée ou annulée. Une nouvelle résolution d'allure et `advance_calendar` ne comptent pas.

L'app propose alors de régénérer, jamais d'office. Un changement du Seuil d'allure ne rend pas le Plan périmé : ses allures sont résolues à nouveau (AD-27), et `acceptance_check` calcule `planned_distance` avec le seuil épinglé à la génération. Toute génération, nouvel Objectif compris, reçoit les protocoles encore en cours (Malade, Blessé, surmenage) comme contraintes.

**Date trop proche.** Après un arrêt d'au moins 14 jours (AD-28), à moins de 4 semaines de l'Objectif, aucune génération vers cette date n'est lancée : `409 GOAL_TOO_CLOSE`, avec « Nouvel objectif » et « Arrêter le plan ». Sans arrêt, la révision reste permise (AD-12).

| Machine | Source → cible | Déclencheur | Effets |
| --- | --- | --- | --- |
| Plan | — → *proposé* | génération validée | remplace le *proposé* précédent (supprimé, sa version de seuil `recovery` passe *rejeté*) |
| Plan | *proposé* → *proposé* | refus avec Consigne | nouvelle version régénérée ; la Consigne est conservée |
| Plan | *proposé* → *proposé* | « Régénérer » après `PLAN_STALE` | nouvelle version générée sur les faits du jour ; les Consignes sont conservées |
| Plan | *proposé* → supprimé | « Abandonner ce plan » | sa version de seuil `recovery` passe *rejeté* ; un Plan *actif* ou *suspendu* n'est pas touché |
| Plan | *proposé* → *actif* | acceptation, `acceptance_check` réussi | l'ancien Plan *actif* ou *suspendu* passe *annulé*, ou *terminé* s'il attendait la Course de l'Épreuve ; seuil épinglé confirmé s'il est *estimé* (AD-28) ; outbox `upsert` de toutes les Séances |
| Plan | *actif* → *actif* | Imprévu « Malade », ou « Blessé » douleur légère, confirmé | Ajustement déterministe de réduction (FR-19) : Séances allégées ou annulées selon le protocole paramétré, à partir d'aujourd'hui seulement ; outbox `upsert` / `delete` ; aucune régénération |
| Plan | *actif* → *actif* | « Revoir le plan », ou recommandation acceptée (AD-30) | régénération mise en file (`interactive`) ; son résultat est une `plan_revision` du **même Plan**, présentée en relecture ; le Plan courant continue. Si une `plan_revision` est déjà ouverte, elle est rouverte, sans nouvelle génération |
| Plan | *actif* → *actif* | `plan_revision` acceptée, `acceptance_check` réussi | Séances à venir remplacées (*annulée*, motif `superseded`, masquées et jamais comptées) ; Mode Reprise entré et seuil `recovery` confirmé si l'arrêt dure depuis au moins 14 jours (AD-28) ; outbox `upsert` / `delete` |
| Plan | *actif* ou *suspendu*, inchangé | `plan_revision` refusée, ou « Régénérer » après `PLAN_STALE` | avec Consigne ou « Régénérer » : nouvelle `plan_revision` ; sans Consigne (« Ne pas reprendre maintenant ») : la révision est abandonnée |
| Plan | *actif* → *suspendu* | Imprévu « Blessé » (douleur sérieuse, ou « Autre » → suspendre) | Séances à venir → *annulée* ; outbox `delete` |
| Plan | *suspendu* → *suspendu* | « Reprendre » | régénération mise en file (`interactive`) ; son résultat est une `plan_revision` du **même Plan**, présentée en relecture |
| Plan | *suspendu* → *actif* | `plan_revision` acceptée, `acceptance_check` réussi | Séances régénérées à partir de la date du jour ; Mode Reprise évalué et seuil `recovery` confirmé (AD-28) ; outbox `upsert` |
| Plan | *actif* ou *suspendu* → *annulé* | « Arrêter », Imprévu « Blessé » → « Autre » → annuler, ou nouveau Plan accepté | Séances à venir → *annulée* ; outbox `delete` ; Bilan demandé (AD-24) |
| Plan | *actif* → *terminé* | `advance_calendar`, lendemain de la dernière Séance ; si c'est une Séance `race` sans Course, dès l'arrivée de la Course et au plus tard 3 jours après | Bilan demandé (AD-24). Pendant l'attente : la Séance `race` n'est pas *manquée*, et aucune revue (`evaluate_cap_breach`, `evaluate_revision_need`) ne tourne |
| Plan | *suspendu* → *annulé* | `advance_calendar`, date de l'Objectif dépassée | Bilan demandé (AD-24) ; annoncé à l'Accueil |
| Proposition | — → *ouverte* | création | la précédente *ouverte* du même `kind` passe *remplacée*. Le résultat d'une génération de révision est abandonné si l'état du Plan a changé depuis la demande ; `request_plan_revision` renvoie la tâche en cours s'il y en a une |
| Proposition | *ouverte* → *confirmée*, *refusée* ou *expirée* | `confirm_proposal`, refus, fin du jour (AD-4) | la ligne est conservée ; un refus ou une expiration laisse le Plan inchangé ; le seuil `recovery` épinglé par une `plan_revision` refusée passe *rejeté* |
| Proposition | *ouverte* → *caduque* | son Plan passe *suspendu*, *annulé* ou *terminé* ; seuil proposé remplacé ; signaux de surmenage retombés (AD-29) | même transaction ; un seuil `recovery` épinglé passe *rejeté* ; une `pace_threshold` reste ouverte quand le Plan change d'état |
| Épisode de révision | — → *en cours* → *terminé* | `evaluate_revision_need`, révision acceptée, ou fin du Plan (AD-30) | réponse `accepted` ou `dismissed`, au plus une |
| Séance | *à venir* → *réalisée* | `attach_run` (AD-22) | Conformité calculée, sauf Séance `race` |
| Séance | *à venir* → *manquée* | `advance_calendar`, lendemain, Plan *actif* (Séance `race` : à la fin de son attente) | — ; une Séance *manquée* le reste, même après un Imprévu déclaré plus tard |
| Séance | *manquée* → *réalisée* | rattachement tardif, tant que le Plan est *actif* | Conformité calculée |
| Séance | *à venir* → *annulée* | Imprévu, Ajustement, `plan_revision`, suspension ou annulation du Plan ; une Séance `race` ne peut l'être que par un Imprévu Malade ou Blessé, ou avec son Plan | outbox `delete` ; `cancel_reason` enregistré |
| Imprévu | — → *actif* | déclaration confirmée | au plus un Imprévu actif par type et par Plan ; une nouvelle déclaration du même type **remplace** le protocole en cours, sans empiler ; `ends_on` tiré des doses (AD-11), nul pour « Blessé » sérieux |
| Imprévu | *actif* → *terminé* | `advance_calendar` après `ends_on`, remplacement, ou reprise ou nouveau Plan accepté | un « Blessé » sérieux ne finit que par une acceptation ; le formulaire rappelle alors « Consulte avant de reprendre », sans bloquer |
| Feedback | — → *en attente du Ressenti* | détection d'une Course éligible (AD-15), rattachée ou non | — |
| Feedback | *en attente du Ressenti* → *en génération* | `record_feeling` | tâche Feedback mise en file dans la même transaction ; `evaluate_overload` (AD-29) |
| Feedback | *en génération* → *prêt* ou *en erreur* | fin du cycle de 3 tentatives | *en erreur* porte `failure_cause`, celle de la dernière tentative : `rejected` (sortie rejetée ou refus du modèle, affiché « avis indisponible ») ou `technical` (panne, affiché « erreur d'analyse ») |
| Feedback | *en erreur* → *arrêté* | « Arrêter l'analyse » | état « avis indisponible » |
| Feedback | *en erreur* ou *arrêté* → *en génération* | « Relancer », `relaunch_count < 2`, Plan *actif* | `relaunch_count` + 1 |
| Seuil d'allure | — → *confirmé* | validation du Profil (origine `initial`, ou `manual` si corrigé) | amorçage (AD-27) |
| Seuil d'allure | — → *confirmé* | « Corriger », à tout moment après l'amorçage (origine `manual`) | l'*estimé* ouvert passe *rejeté* (`superseded`) ; mêmes effets qu'une confirmation, sans `proposal` (AD-27) |
| Seuil d'allure | — → *estimé* | réestimation (AD-27) dont l'écart dépasse le minimum, ou génération en Mode Reprise (origine `recovery`) | l'*estimé* précédent passe *rejeté* (`superseded`) ; `proposal` `pace_threshold` créée, sauf pour l'origine `recovery` |
| Seuil d'allure | *estimé* → *confirmé* | `confirm_proposal`, ou acceptation du Plan ou de la `plan_revision` qui l'épingle | `effective_from` = date locale de confirmation ; Séances à venir à partir de demain résolues à nouveau (AD-27) ; outbox `upsert` |
| Seuil d'allure | *estimé* → *rejeté* | refus, remplacement, ou Plan / révision qui l'épinglait refusé ou remplacé | l'estimation reste dans l'historique |

### AD-22 — Rattachement unique

- **Binds:** FR-11, FR-12, FR-13, FR-15, FR-16, FR-22
- **Prevents:** la détection (worker) et un déplacement (api) qui se croisent ; une Séance rattachée de nouveau après la pose du Ressenti ; une Conformité calculée deux fois ; une Course non planifiée sans Ressenti.
- **Rule:**
  - **Cas d'usage unique.** Le seul cas d'usage qui écrit `run_attachment` est `attach_run`, sous le verrou du Plan (AD-4). **Toute Course éligible** (AD-15) a une ligne `run_attachment`, avec un `workout_id` nul si elle n'est pas planifiée.
  - **Unicité.** Une contrainte d'unicité porte sur l'identifiant d'activité, et une unicité partielle sur `workout_id`.
  - **Statuts.** Un rattachement est `proposed`, `confirmed`, `rejected` ou `unplanned`. Les cas veille et lendemain sont `proposed`, et se tranchent **avant** que le Ressenti soit demandé. Une Course du jour même qui fait moins de la moitié de la distance prévue (paramètre) est aussi `proposed`.
  - **Choix de la Séance.** Le jour même d'abord, puis la veille non réalisée, puis le lendemain : une seule question par Course. Une Séance `race` ne se rattache que le jour même. Si plusieurs Courses tombent le même jour, la plus longue gagne, et peut encore remplacer une plus courte tant que le Ressenti n'est pas posé. Rattacher la Séance du lendemain écrit un `delete` dans l'outbox.
  - **« Mes notes ».** `run_note` est portée par `run_attachment` : une note par Course, planifiée ou libre, modifiable à tout moment.
  - **Immuabilité.** Un rattachement devient immuable dès que le Ressenti est posé.
  - **Conformité.** Elle est persistée avec une contrainte d'unicité, calculée au passage à `confirmed`, et recalculée seulement si une Course plus longue la remplace avant le Ressenti. Un Bloc ciblé en FC de moins de 5 min (paramètre) porte le verdict `not_judged` et sort de la note. Si aucun Bloc n'est jugé, la Conformité est `not_evaluable`. Une Séance `race` n'en a pas : l'app compare le chrono visé à la durée de la Course, et `OFF_TARGET` (AD-30) l'ignore. Son statut vaut `evaluated` ou `not_evaluable` (codes `LAP_MISMATCH`, `UNPLANNED`, `NO_JUDGED_STEP`). Une Conformité `not_evaluable` n'a pas de ligne dans la Matrice (lecture « Ressenti seul »), et elle est exclue de la Conformité moyenne du Bilan, qui en affiche le nombre.

### AD-23 — Porte du Ressenti

- **Binds:** FR-12, FR-14, FR-16
- **Prevents:** des chiffres de la Course visibles avant le Ressenti, sur n'importe quel écran ; un Ressenti modifié ; une tâche Feedback perdue.
- **Rule:**
  - **Porte côté API.** Tant qu'une Course éligible n'a pas de `feeling`, **aucun endpoint** ne renvoie ses chiffres (Conformité, Tes données, laps, streams) : ils répondent `409 FEELING_REQUIRED`. Un test d'intégration couvre tous les GET concernés.
  - **Listes et agrégats.** Un endpoint qui couvre plusieurs Courses répond normalement : la Course en attente y figure sans chiffres (`figures_hidden: true`), et les records, volumes et tendances affichés l'ignorent. Restent visibles : date, heure de départ et Séance rattachée. Les séries déjà agrégées par intervals.icu (charge, CTL, Form) s'arrêtent à la veille de la première Course en attente. Le Bilan n'est écrit qu'une fois tous les Ressentis posés (AD-24) ; d'ici là, il répond `409 FEELING_REQUIRED`. Un message de garde-fou qui s'appuie sur une Course en attente nomme la règle sans donner le chiffre. Ce filtre est appliqué par les cas d'usage de lecture, jamais par `gold`. Les calculs internes (garde-fous, revues) la comptent.
  - **Ressenti.** `feeling` est indexé par l'activité, en insertion seule et idempotent (une seule ligne par activité). Il vaut pour toute Course éligible, planifiée ou non, avec ou sans Plan actif.
  - **Feedback.** `record_feeling` met en file la tâche Feedback **dans la même transaction** que l'enregistrement du Ressenti. Sans Séance ou sans Plan actif, le Feedback est global, sans les niveaux « rôle dans le Plan » et « Objectif ».

### AD-24 — Bilan de fin de Plan figé

- **Binds:** FR-5, FR-8, NFR-10, SM-6
- **Prevents:** un Plan suivant généré sans Bilan ou avec un Bilan périmé, ce qui ferait échouer SM-6 sans le signaler ; un Bilan qui change après coup ; une CTL qui entre dans une décision par le Bilan.
- **Rule:**
  - **Calcul.** Le Bilan de fin de Plan est calculé par le **domaine** (AD-3), à partir des séries `gold` et de l'état `app`.
  - **Contenu.** `plan_review` sépare deux sections :
    - `decision_facts` :
      - chrono visé et chrono réalisé : durée de la Course rattachée à la Séance `race`, ou pour une date cible le meilleur effort sur la distance pendant le Plan, sinon nul ;
      - volumes prévu et réalisé, le prévu s'arrêtant à la date d'arrêt et excluant les Séances *annulées* ;
      - Séances réalisées sur le total, respectées, non respectées et non évaluables, *manquées*, et *annulées* avec leur raison (`superseded` exclu) ;
      - Courses libres, sur une ligne à part ;
      - Conformité moyenne, records, répartition des Ressentis ;
    - `descriptive_facts` : évolution de la CTL.
  - **Écriture.** Il est écrit **une seule fois**, en ligne immuable `plan_review`, dès que deux conditions sont réunies : le Plan est *terminé* ou *annulé*, **et** aucune de ses Courses n'attend son Ressenti. C'est donc la transition du Plan, ou le dernier `record_feeling`, qui l'écrit dans sa transaction. Cette ligne enregistre aussi `parameter_set_id` et l'horodatage des faits utilisés.
  - **Synchro préalable.** Le passage à *terminé* a lieu dans la synchro, après l'ingestion et le rattachement (AD-6, AD-20). Pour une annulation demandée par l'utilisateur, la synchro est d'abord mise en file. Si elle échoue, l'annulation a lieu quand même, et le Bilan porte sur les faits déjà reçus. « Arrêter » n'attend jamais la Course de l'Épreuve.
  - **Génération du Plan suivant.** Elle lit **obligatoirement** le dernier `plan_review` et le cite dans sa raison (AD-7). Les fonctions du domaine ne lisent que `decision_facts`. Le prompt ne reçoit `descriptive_facts` qu'étiqueté comme contexte. La génération est refusée avec `409 FEELING_REQUIRED` tant qu'un Ressenti manque. Si le Plan précédent est encore *actif* ou *suspendu*, elle lit un Bilan provisoire, calculé par la même fonction à la date du jour (`as_of`) et non enregistré ; le Bilan définitif est écrit quand ce Plan est remplacé.

### AD-25 — Opérations

- **Binds:** NFR-1, NFR-7, NFR-8
- **Prevents:** un accès à la prod coupé sans prévenir ; un lake qui grossit sans limite ; une sauvegarde incohérente ; une migration impossible à annuler.
- **Rule:**
  - **Tailscale.** La clé du nœud VPS est **sans expiration** (tag de serveur), et l'état de `tailscaled` est persistant. Le client est en mise à jour automatique.
  - **Sauvegarde.** Elle se fait chaque nuit **sous le verrou `lake`**, ce qui garantit un lot cohérent (base `app`, base `lake` et Parquet). Elle est chiffrée (AD-17) et conservée 30 jours. Un échec est visible dans le volet sauvegarde de `sync_status`. La version de restic est épinglée dans l'image.
  - **Maintenance DuckLake.** Chaque semaine, sous le verrou `lake`, dans cet ordre : vider les données en attente dans le catalogue (`ducklake_flush_inlined_data`), compacter, expirer les instantanés, puis supprimer les fichiers qui ne sont plus référencés (`ducklake_cleanup_old_files`).
  - **Rétention.** `bronze` est conservé sans limite. Les tâches terminées et les logs sont gardés 90 jours, et `llm_call` sans limite.
  - **Migrations.** Alembic, uniquement vers l'avant. Un `pg_dump` précède chaque déploiement.
  - **Images.** Elles sont construites pour **arm64 et amd64**, pour ne pas dépendre de la disponibilité des VPS ARM, et publiées sur GHCR. Les extensions DuckDB sont installées au moment de la construction.

### AD-26 — Hiérarchie des données imposée par le code

- **Binds:** NFR-10, FR-3, FR-8, FR-13, FR-14, FR-15, FR-16
- **Prevents:** une story qui utilise la VFC, la VO2max ou la puissance parce que la donnée est disponible ; une CTL ou un découplage qui devient discrètement la base d'une décision ; un modèle qui mélange les deux usages.
- **Rule:** deux barrières, et une liste fermée de consommateurs.
  - **Signaux exclus non modélisés.** La puissance, la VO2max, la VFC, la dynamique de foulée, les stades et le score de sommeil Apple restent dans le JSON brut de `bronze`. `silver` et `gold` ne les extraient jamais.
  - **Un usage par modèle.** Chaque modèle `gold` d'interface porte `config.meta.usage` : `decision` ou `descriptive`. La CI refuse un modèle qui mélange les deux (par exemple `gold_run_streams` pour la décision, et la température dans un modèle `descriptive` distinct). Sont `descriptive` : charge, CTL, Form, température.
  - **Sorties du domaine typées.** Les résultats du domaine portent aussi un usage. Sont `descriptive` en v1 : la dérive cardiaque, le découplage allure / FC et la FC à allure comparable. Ils peuvent être affichés, y compris dans « Tes données », mais n'alimentent jamais un verdict, la Matrice, le Seuil de surmenage, un garde-fou ou un choix de Plan.
  - **Consommateurs.**
    - Fonctions de décision du domaine (garde-fous, Méthode, Conformité, Matrice, surmenage, Seuil d'allure, Mode Reprise, révision recommandée, chrono) : faits `decision` seulement.
    - Prompts LLM : faits `decision`, plus les faits `descriptive` étiquetés comme contexte (AD-7).
    - Affichage et Bilan : tout.

    Le port `Facts` expose deux familles de lecture. Un test en CI vérifie qu'aucun cas d'usage de décision ne lit un modèle ou un champ `descriptive`, `plan_review.descriptive_facts` compris.
  - **Reclassement.** Passer un fait de `descriptive` à `decision` est un changement de ce spine, pas une décision de story.

### AD-27 — Seuil d'allure possédé par l'app

- **Binds:** FR-2, FR-3, FR-9, FR-13, FR-19, FR-23, FR-24
- **Prevents:** deux vérités sur la même allure (app et intervals.icu) ; une boucle app → intervals.icu → `gold` → app ; un seuil réestimé à deux endroits ; des cibles qui changent en silence ; une proposition répétée chaque nuit ; un facteur de désentraînement effacé par les efforts d'avant l'arrêt ; une correction manuelle contestée dès la synchro suivante.
- **Rule:**
  - **Calcul.** Une fonction pure du domaine calcule la vitesse critique par régression distance / temps (`statistics.linear_regression`), à partir de la série `gold` des meilleurs efforts en GAP (en allure brute pour toute la série si le stream GAP n'existe pas, AD-3), sur les distances de AD-11. La correction des efforts non maximaux n'est pas appliquée.
  - **Fenêtre d'estimation.** `[max(aujourd'hui − 16 semaines, recovery_started_on du dernier Plan entré en Mode Reprise), aujourd'hui]`. Sous le nombre minimal de distances, aucune estimation n'est produite, et la raison est journalisée.
  - **Amorçage.** Le premier seuil est estimé par le cas d'usage `bootstrap_threshold`, quand `history_ready` devient vrai (AD-2), affiché à la validation du Profil (FR-2), puis confirmé (origine `initial`) ou corrigé (origine `manual`) dans la même transaction. Si 16 semaines ne suffisent pas, la fenêtre d'amorçage (12 mois) est utilisée, et sinon la saisie manuelle est obligatoire. La génération d'un Plan est refusée tant qu'aucun seuil n'est confirmé.
  - **Stockage.** `app.pace_threshold` contient des versions immuables : valeur (s/km), date d'estimation, `effective_from`, raison en une ligne, origine (`initial`, `manual`, `best_effort`, `periodic`, `recovery`) et statut (AD-21). Les zones d'allure et les allures Daniels se déduisent d'une version, par la table de AD-11.
  - **Seuil en vigueur.** À une date D, c'est la version *confirmée* dont `effective_from ≤ D` est le plus grand, `confirmed_at` départageant deux versions de même date. `effective_from` est la date locale de confirmation, jamais rétroactive. Une estimation refusée n'est jamais en vigueur. La Conformité d'une Séance utilise la plage stockée sur son `step` (AD-8). Le seuil en vigueur à la date de la Course ne sert qu'aux Courses non planifiées et aux zones d'analyse.
  - **Correction manuelle.** « Corriger » crée à tout moment une version *confirmée* d'origine `manual`, sans proposition : la saisie vaut confirmation. Elle compte comme la dernière estimation, et seul un meilleur effort couru **après** elle peut déclencher une estimation avant la revue périodique. Une valeur hors des bornes plausibles (AD-11) est refusée. En Mode Reprise, la valeur saisie est prise telle quelle, sans facteur. Dans la même transaction, tout Plan *proposé* et toute `plan_revision` ouverte épinglent la nouvelle version en vigueur. S'ils sont en Mode Reprise, une nouvelle version `recovery` (valeur saisie × facteur) est créée et épinglée, et l'ancienne passe *rejeté*.
  - **Déclencheurs, et seulement ceux-là**, dans `post_sync_reviews` (AD-6) :
    - une Course améliore un meilleur effort de la fenêtre ;
    - la dernière estimation, **quel que soit son statut**, est plus ancienne que la période de revue. Ce déclencheur est suspendu en Mode Reprise, et tant qu'une version `recovery` est épinglée sur un Plan *proposé* ou une `plan_revision` ouverte. La sortie du Mode Reprise déclenche une seule estimation.

    Si l'écart avec le seuil en vigueur est sous le minimum paramétré, aucune proposition n'est créée.
  - **Proposition.** Elle est de `scope = athlete`, sans expiration journalière (AD-4). La confirmer sans Plan *actif* confirme le seuil sans rien résoudre à nouveau.
  - **Effet d'une confirmation ou d'une correction.** Les Séances du Plan *actif* dont la date est **strictement postérieure à aujourd'hui** (`Clock`) sont résolues à nouveau, pour leurs seules références d'allure, et repassent par l'outbox sous le verrou du Plan (AD-4). Un Plan *proposé* ou une `plan_revision` est résolu à nouveau avant son prochain affichage.
  - **intervals.icu.** Le seuil et les zones d'allure d'intervals.icu ne sont jamais lus et jamais écrits (Q10, option A). Seules les zones FC en viennent.

### AD-28 — Mode Reprise stocké sur le Plan

- **Binds:** FR-5, FR-17, FR-23, FR-24
- **Prevents:** des garde-fous qui recalculent chacun la date de reprise ; un plafond par sortie ouvert par une Course d'avant l'arrêt ; un facteur de désentraînement appliqué au volume ; un Plan de reprise construit avec les allures d'avant l'arrêt ; une sortie du mode le lendemain de la reprise.
- **Rule:**
  - **Entrée.** Une seule fonction du domaine, `recent_break(as_of)`, constate l'arrêt, pour la génération comme pour `acceptance_check`. Un arrêt d'au moins 14 jours (paramètre) est constaté s'il est en cours, ou si la première Course qui l'a suivi date de moins de 14 jours et qu'aucun Mode Reprise n'a été accepté depuis. Ce constat est fait à la génération d'un Plan ou d'une `plan_revision`, et seulement là. Pour un Plan *actif*, 14 jours sans Course dans `post_sync_reviews` n'ouvrent qu'une recommandation (AD-30) : elle ne fait entrer dans aucun mode et n'appelle jamais le LLM.
  - **Plan déjà en Mode Reprise.** Une révision conserve le mode et ses repères jusqu'à leur sortie normale. Seul un nouvel arrêt d'au moins 14 jours les remplace.
  - **Repères figés.** Pour un Plan *proposé*, ils sont écrits sur le Plan à la génération. Pour une `plan_revision`, ils sont figés dans son `payload` et copiés sur le Plan à l'acceptation. `recovery_started_on` est la date de la première Course qui suit l'arrêt, ou à défaut celle de la première Séance générée. Les repères sont : `recovery_mode`, `recovery_started_on`, `last_run_before_break_on`, et pour la dernière semaine normale (dernière semaine ISO complète, non allégée et hors affûtage, avant l'arrêt) `last_normal_week_start`, `last_normal_week_volume_m` et `last_normal_week_longest_m`. Les garde-fous lisent ces repères et ne les recalculent jamais (AD-12).
  - **Première semaine.** C'est la première semaine ISO complète commençant le jour même ou après `recovery_started_on`. Les jours qui précèdent ce lundi suivent le même plafond, au prorata.
  - **Plafond par sortie.** Le calendrier unifié est tronqué à `recovery_started_on` : il compte le réalisé depuis la reprise et le prévu à venir. Quand il est vide, c'est la règle de la première Séance qui borne.
  - **Allures.** Le facteur de désentraînement, pris dans la table de AD-11 selon la durée de l'arrêt, s'applique au seuil en vigueur (CS × facteur). Il crée une version `recovery` du Seuil d'allure, *estimée* et épinglée sur le Plan *proposé* ou sur la `plan_revision`, qui sert à résoudre ses cibles (AD-8). Elle est confirmée par l'acceptation. Le facteur ne touche jamais le volume ni le plafond par sortie.
  - **Fin du mode.** Une seule fonction du domaine, `recovery_end_on`, la calcule à partir des repères figés et de la version de paramètres épinglée par le Plan : c'est le premier jour local D tel que `D − 30 jours > last_run_before_break_on` **et** `D ≥ recovery_started_on + 14 jours` (paramètre). Elle sert à la génération et à `check` comme date estimée (AD-8, AD-12), et à la sortie.
  - **Sortie.** `post_sync_reviews`, et lui seul, sort du mode, à la première exécution où le jour local atteint `recovery_end_on`. Le Seuil d'allure est alors réestimé une fois, dans la même exécution, sur la fenêtre de AD-27.

### AD-29 — Détecteur de surmenage unique et calibrage par rejeu

- **Binds:** FR-1, FR-16, NFR-2, NFR-3, NFR-10
- **Prevents:** un détecteur réécrit pour le calibrage, qui ne se comporte pas comme celui de l'app ; un calibrage impossible faute de Ressentis dans l'historique ; deux propositions pour le même épisode ; des données de santé sur GitHub.
- **Rule:**
  - **Détecteur.** Il est composé de deux fonctions pures publiques du domaine :
    - `objective_signals(series, params)` : FC au repos et durée de sommeil (faits `decision`), Lignes de base sur au moins 28 jours, écart de la moyenne sur 7 jours exprimé en multiple de la variabilité propre. Un signal sans Ligne de base suffisante est ignoré et signalé ;
    - `overload_decision(feelings, objective_signals, params)` : 3 🥵 d'affilée, Courses non planifiées comprises, et au moins un signal objectif. La proposition est plus ferme si les deux signaux concordent (doses : addendum §2.2).
  - **Déclencheur unique.** Le cas d'usage `evaluate_overload`, idempotent, tourne après `record_feeling` et dans `post_sync_reviews`.
  - **Épisode.** `overload_episode` (`app`) a la clé `(athlete_id, date de déclenchement)`. Il y a au plus un épisode ouvert. Un épisode ouvert, ou un Ajustement de surmenage de moins de 7 jours, empêche toute nouvelle proposition. L'épisode se ferme quand sa proposition est confirmée, refusée ou caduque ; elle devient caduque quand `overload_decision` redevient faux. En observation seule, l'épisode se ferme à ce même moment. Un nouvel épisode n'est possible qu'avec un fait nouveau par rapport au dernier épisode (un nouveau 🥵, ou un signal qui s'aggrave).
  - **Observation seule.** Avec `overload_observation_only` (défaut `true`), l'épisode est enregistré et affiché, sans `proposal`.
  - **Calibrage.**
    - `tools/calibrate` est un point d'entrée (AD-1). Il rejoue **uniquement** `objective_signals` sur l'historique, puisque l'historique importé n'a pas de Ressentis (AD-15). Son critère de fin porte sur cette fonction. `overload_decision` est couverte par des tests unitaires.
    - Les épisodes datés par Badr vivent dans `app.calibration_episode`, écrits par un cas d'usage, et sont sauvegardés avec le reste (AD-17). Ils ne vont jamais dans le dépôt.
    - L'outil lit les faits par le port `Facts` (famille `decision`) et crée une version de `parameter_set` par un cas d'usage. Il tourne sur le VPS (`docker compose run`, sous le verrou `lake`).

### AD-30 — Révision recommandée : une fois par épisode, jamais d'office

- **Binds:** FR-5, FR-13, FR-18, FR-19, FR-24, NFR-4
- **Prevents:** une fenêtre rouverte à chaque synchro après avoir été fermée ; un appel LLM pour une révision que personne n'a demandée ; deux epics qui jugent différemment que les Séances ne suivent plus le Plan ; une recommandation qui modifie le Plan.
- **Rule:**
  - **Signaux.** Une seule fonction pure du domaine, `revision_signals`, les évalue pour un Plan *actif*, avec la version courante de `parameter_set`, enregistrée sur l'épisode. Un seul suffit :
    - `NO_RUN` : au moins 14 jours sans Course ;
    - `MISSED` : au moins la moitié des Séances prévues sur les 14 derniers jours révolus sont *manquées*. Les *annulées* ne comptent pas, et il faut au moins 3 Séances prévues ;
    - `OFF_TARGET` : les 3 dernières Conformités `evaluated` du Plan sont *non respectées*.

    Les signaux se comptent à partir de l'activation du Plan ou de sa dernière révision acceptée, jamais avant.
  - **Épisode.** `evaluate_revision_need`, idempotent, est le seul déclencheur ; il tourne dans `post_sync_reviews`. Il ouvre un `revision_episode` quand un signal devient vrai et qu'aucun épisode n'est en cours, et le termine quand **tous** les signaux sont faux ou qu'une révision est acceptée. Un signal de plus pendant un épisode n'en ouvre pas un autre. Il y a au plus un épisode en cours par Plan.
  - **Réponse unique.** La recommandation reste affichable tant que l'épisode est en cours et sans réponse. « Revoir le plan » lance la génération (AD-21) et enregistre la réponse `accepted` sur l'épisode en cours, d'où que vienne la demande. Si la génération échoue, cette réponse est effacée. La recommandation n'est jamais renvoyée tant qu'une génération de révision est en cours ou qu'une `plan_revision` est ouverte. Refuser la révision vaut réponse définitive pour l'épisode. **Fermer vaut réponse définitive** : plus rien n'est demandé pour cet épisode. Quitter l'app sans répondre n'est pas une réponse.
  - **À la demande.** « Revoir le plan » reste disponible sur tout Plan *actif*, avec ou sans épisode, par le même cas d'usage `request_plan_revision`. « Reprendre » l'utilise aussi.
  - **Sans effet propre.** La recommandation ne modifie ni le Plan ni les Séances, et n'est pas une `proposal`.

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| Langue | Code, schémas et API en **anglais**. Interface en français, au tutoiement (EXPERIENCE.md). Les messages des garde-fous et les gabarits de raisons sont produits par le backend (AD-7, AD-12). Aucun message ne pose de diagnostic médical. |
| Glossaire → code (fixe) | Profil coureur `runner_profile` · Objectif `goal` · Épreuve `race_event` (Séance : type `race`) · Allure de course `GOAL` · Méthode `method` · Plan `plan` · Séance `workout` · Bloc `step` · Course `run` · Ressenti `feeling` · Conformité `compliance` · Feedback `feedback` · Matrice `state_matrix` · Seuil de surmenage `overload_threshold` · Imprévu `disruption` · Ajustement `adjustment` · Consigne `instruction` · Publication `publication` · Bilan de fin de Plan `plan_review` · Mes notes `run_note` · Seuil d'allure `pace_threshold` · Mode Reprise `recovery_mode` · Ligne de base `baseline` · Révision recommandée `revision_episode` · Proposition `proposal` |
| Identifiants | UUID v7 générés par le backend. Les identifiants intervals.icu sont des références externes (`icu_*_id`), jamais des clés primaires. |
| Unités stockées | Entiers SI : m, s, s/km, bpm. Une cible est une plage `{low, high}`. La mise en forme se fait uniquement dans le front. |
| Argent | Coût IA en micro-USD (entier), affiché en € avec le taux de `parameter_set`. |
| Dates | `DATE` locale pour une Séance, `timestamptz` UTC ailleurs, ISO 8601 dans l'API (AD-14). |
| Semaines | Semaine ISO, du lundi au dimanche, dans le fuseau de l'athlète. « Semaine N du Plan » désigne la N-ième semaine ISO touchée par le Plan. |
| Erreurs | RFC 9457, avec un `code` stable en SCREAMING_SNAKE_CASE (`GUARDRAIL_VIOLATION`, `FEELING_REQUIRED`, `PROPOSAL_STALE`, `PROPOSAL_EXPIRED`, `PLAN_STALE`, `GOAL_TOO_CLOSE`). |
| Opérations longues | `202` + `job_id`, puis `GET /jobs/:job_id` (AD-6). |
| Schémas de base | Alembic pour `app`, dbt pour `bronze`, `silver` et `gold`. Aucun des deux ne touche les tables de l'autre. |
| Nommage dbt | `bronze_<source>__<entité>`, `silver_<entité>`, `gold_<entité>`. Seuls les modèles `gold` dont `config.meta.interface` vaut `true` sont lus par l'app, et chacun porte un seul `config.meta.usage` (AD-26). Profil dbt : `threads: 1`. |
| Configuration | pydantic-settings, à partir de variables d'environnement. Les secrets restent hors du dépôt. |
| Logs | JSON structurés, avec `job_id` et `athlete_id`. Ni secret, ni note personnelle, ni prompt complet. |
| Outillage | `uv` (Python), `pnpm` (front), un seul dépôt. `duckdb` est épinglé explicitement dans `pyproject.toml`. Règle d'import vérifiée par import-linter. |

## Stack

Versions vérifiées sur les registres le 13/12/2026. Ce sont des versions minimales : le lockfile fait foi.

| Name | Version |
| --- | --- |
| Python | 3.14.11 |
| FastAPI | 0.168.0 |
| uvicorn | 0.56.0 |
| pydantic | 2.14.4 |
| pydantic-settings | 2.16.4 |
| SQLAlchemy | 2.1.10 |
| Alembic | 1.20.1 |
| psycopg | 3.3.10 |
| Procrastinate | 3.12.0 |
| anthropic (SDK Python) | 2.20.0 |
| Modèle LLM par défaut | claude-opus-5-5 |
| PostgreSQL | 18.7 |
| DuckDB (extension ducklake) | 1.5.6 |
| DuckLake (format) | 1.0 |
| dbt-core | 1.12.8 |
| dbt-duckdb | 1.12.0 (corrige `__dbt_tmp`, ADR 0004) |
| Node.js (LTS) | 26.15.0 |
| pnpm | 12.29.0 |
| TypeScript | 5.9.3 |
| React | 19.3.1 |
| Vite | 8.4.2 |
| @vitejs/plugin-react | 6.3.1 |
| vite-plugin-pwa | 2.0.0 |
| @hey-api/openapi-ts (générateur du client, OQ-7) | 0.99.0 |
| pytest | 9.2.0 |
| Vitest | 5.1.2 |
| Playwright | 1.66.0 |
| Caddy | 2.11.9 |
| restic | 0.20.0 |
| Tailscale | client ≥ 1.104.4, offre Personal (Serve) |
| Hébergement prod | VPS ARM 2 vCPU / 4 Go (type Hetzner CAX11, ou équivalent ARM si indisponible) |

## Structural Seed

### Conteneurs et flux

```mermaid
flowchart TB
  iPhone["iPhone : PWA React"]
  subgraph VPS["VPS — Docker Compose, accès Tailscale uniquement"]
    TS["Tailscale Serve HTTPS"]
    CAD["Caddy : front statique + proxy /api"]
    API["api FastAPI"]
    WRK["worker : files lake et interactive"]
    subgraph PG["PostgreSQL 18"]
      APPDB[("base app : état, tâches, outbox")]
      LAKEDB[("base lake : catalogue DuckLake")]
    end
    PQ[("Parquet bronze / silver / gold")]
  end
  ICU["intervals.icu"]
  ANT["API Anthropic"]
  HF["HealthFit vers Apple Watch"]
  S3[("stockage objet : sauvegardes chiffrées")]
  iPhone --> TS --> CAD --> API
  API --> APPDB
  API -->|lecture gold| LAKEDB
  API -->|lecture gold| PQ
  WRK --> APPDB
  WRK -->|ingestion + dbt| LAKEDB
  WRK -->|ingestion + dbt| PQ
  WRK -->|publication + lectures| ICU
  WRK --> ANT
  WRK -->|restic| S3
  ICU <--> HF
```

### Synchro et Feedback

```mermaid
sequenceDiagram
  participant F as PWA
  participant A as api
  participant L as worker lake
  participant I as worker interactive
  F->>A: POST /sync
  A-->>F: 202 job_id (idempotent)
  L->>L: ingestion incrémentale puis dbt build
  L->>L: attach_run puis Conformité
  L->>L: advance_calendar
  L->>L: post_sync_reviews (seuil, Mode Reprise, surmenage, plafond, révision)
  L->>L: publications (outbox)
  F->>A: GET /pending-actions
  A-->>F: Ressenti requis
  F->>A: POST feeling
  A->>A: record_feeling + file Feedback + evaluate_overload (même transaction)
  I->>I: LLM puis validateur (3 tentatives max)
  F->>A: GET /jobs/:job_id
  A-->>F: Feedback prêt
```

### Déploiement et environnements

```mermaid
flowchart LR
  DEV["développement : Mac, Docker Compose, Tailscale Serve vers iPhone"]
  GH["GitHub Actions : CI + images arm64 et amd64 vers GHCR"]
  PROD["usage réel : VPS, pg_dump, compose pull/up, alembic upgrade"]
  ICUT["compte intervals.icu de test"]
  ICUP["compte intervals.icu réel"]
  DEV -->|tag de version| GH
  GH -->|script manuel via Tailscale SSH| PROD
  DEV -->|tests aller-retour réels| ICUT
  PROD -->|lecture dès l'epic 2, publication au lancement| ICUP
```

- **Irremplaçable** : `app` et `lake`. **Reconstructible** : bronze (en réingérant) et silver/gold (par `dbt build`).
- Pas d'environnement intermédiaire : la CI et la porte de AD-19 en tiennent lieu.

### Entités principales (base app)

```mermaid
erDiagram
  ATHLETE ||--|| RUNNER_PROFILE : possede
  ATHLETE ||--o{ PARAMETER_SET : versionne
  ATHLETE ||--o{ PACE_THRESHOLD : estime
  ATHLETE ||--o{ GOAL : vise
  ATHLETE ||--o{ PROPOSAL : recoit
  ATHLETE ||--o{ RUN_ATTACHMENT : court
  ATHLETE ||--o{ OVERLOAD_EPISODE : signale
  ATHLETE ||--o{ CALIBRATION_EPISODE : date
  GOAL ||--o{ PLAN : genere
  PLAN }o--|| PACE_THRESHOLD : epingle
  PLAN ||--o{ WORKOUT : contient
  WORKOUT ||--o{ STEP : compose
  PLAN ||--o{ INSTRUCTION : recoit
  PLAN ||--o{ REVISION_EPISODE : signale
  PLAN ||--o{ DISRUPTION : subit
  PLAN ||--o{ ADJUSTMENT : subit
  PLAN ||--o{ USER_MODIFICATION : subit
  PLAN |o--o{ PROPOSAL : concerne
  PACE_THRESHOLD |o--o| PROPOSAL : propose
  PLAN ||--o| PLAN_REVIEW : fige
  WORKOUT |o--o| RUN_ATTACHMENT : rattache
  RUN_ATTACHMENT ||--o| FEELING : porte
  RUN_ATTACHMENT ||--o| COMPLIANCE : porte
  RUN_ATTACHMENT ||--o| FEEDBACK : porte
  RUN_ATTACHMENT ||--o| RUN_NOTE : annote
  WORKOUT ||--o{ PUBLICATION_OUTBOX : emet
  STEP }o--|| RESOLVED_SETTINGS_SNAPSHOT : resout
  RESOLVED_SETTINGS_SNAPSHOT }o--|| PACE_THRESHOLD : cite
  ATHLETE ||--o{ LLM_CALL : coute
  ATHLETE ||--o{ HISTORY_IMPORT : importe
```

`RUN_ATTACHMENT` existe pour toute Course éligible, planifiée ou non (AD-22) : le Ressenti, le Feedback et les notes sont donc portés par l'activité.

### Arborescence de départ

```text
running/
  backend/
    src/running/
      domain/        # règles pures, machines à états (AD-1, AD-3, AD-21)
      application/   # cas d'usage + ports
      adapters/      # intervals/, llm/, persistence/, facts/, credentials/, clock/
      api/           # FastAPI
      worker/        # tâches Procrastinate (files lake, interactive)
    tools/calibrate/ # rejeu des signaux objectifs (AD-29)
    migrations/      # Alembic (app)
    tests/           # unit/, contract/, integration/
  data/dbt/          # models/bronze|silver|gold, tests
  frontend/          # PWA React + client API généré
  deploy/            # compose.yaml, Caddyfile, scripts déploiement/sauvegarde/restauration
```

## Capability → Architecture Map

| Capability / Area | Lives in | Governed by |
| --- | --- | --- |
| FR-1 Import initial | file `lake` → `adapters/intervals` (EL) → dbt → `gold` | AD-2, AD-6, AD-15 |
| FR-2, FR-3 Profil coureur | `app.runner_profile` + séries `gold` ; amorçage du seuil | AD-2, AD-3, AD-16, AD-26, AD-27 |
| FR-23 Seuil d'allure | `domain` → `app.pace_threshold` → `proposal` | AD-4, AD-8, AD-21, AD-27 |
| FR-4 Objectif, chrono irréaliste | `domain` (VDOT) + `POST /goals:check` | AD-10, AD-11, AD-13 |
| FR-5, FR-6 Génération et relecture | `domain` (Méthode) → file `interactive` → `Llm` → validateur → constructeur de Blocs | AD-7, AD-8, AD-9, AD-12, AD-21, AD-24, AD-28, AD-30 |
| FR-24 Mode Reprise | `domain` → repères figés sur `plan` ; `plan_revision` | AD-12, AD-21, AD-27, AD-28, AD-30 |
| FR-7 Cycle de vie du Plan | machines à états du `domain` | AD-4, AD-5, AD-20, AD-21 |
| FR-8 Bilan de fin de Plan | `domain` → `app.plan_review` | AD-3, AD-24, AD-26 |
| FR-9, FR-10 Publication et synchro | `publication_outbox` → file `interactive` (et synchro) → intervals.icu ; `sync_status` | AD-5, AD-8, AD-9, AD-18 |
| FR-11, FR-12 Détection et Ressenti | `attach_run`, `record_feeling`, `GET /pending-actions` | AD-14, AD-15, AD-18, AD-21, AD-22, AD-23 |
| FR-13, FR-14, FR-15 Conformité, Feedback, Matrice | `domain` + `Llm` → `compliance`, `feedback` | AD-3, AD-7, AD-8, AD-21, AD-22, AD-26 |
| FR-16 Seuil de surmenage | `evaluate_overload` → `overload_episode` ; `tools/calibrate` | AD-3, AD-11, AD-12, AD-19, AD-29 |
| FR-17, FR-18, FR-19 Imprévus, Séances manquées, Ajustements | `domain` (arbre de décision, états) ; `confirm_proposal` ; `evaluate_cap_breach`, `evaluate_revision_need` | AD-4, AD-5, AD-12, AD-20, AD-21, AD-30 |
| FR-22 Modifications | cas d'usage + garde-fous (`dry_run`) | AD-4, AD-9, AD-11, AD-12 |
| FR-20, FR-21 Accueil, détail | `frontend` + `display_state` ; sensations attendues | AD-9, AD-18 |
| NFR-3, NFR-5 Calculs déterministes, raison en une ligne | `domain`, gabarits de raisons, validateur LLM | AD-3, AD-7, AD-12 |
| NFR-4 Coût IA | `llm_call` → Profil › coût IA | AD-7, AD-11 |
| NFR-1, NFR-2, NFR-7 Plateforme, confidentialité, dépendances | déploiement, adaptateurs | AD-1, AD-15, AD-17, AD-25 |
| NFR-6 Porte ouverte au partage | modèle de données | AD-16 |
| NFR-8 Solidité | CI, tests, porte | AD-19, AD-25 |
| NFR-9 Temps de réponse | file `interactive`, squelette produit par le LLM | AD-6, AD-9, AD-19 |
| NFR-10 Hiérarchie des données | modèles `gold` (`meta.usage`), port `Facts`, sorties typées | AD-24, AD-26 |

## Open Questions

OQ-1, OQ-2, OQ-4, OQ-5 et OQ-7 se font au début de la tranche 1 (PRD §9.1), avec la mise en place du VPS. Les epics suivent les tranches du PRD, jamais les couches de ce document.

**Levée partielle de la porte de la tranche 1 (AR3), décidée par Badr le 27/12/2026.** Les essais réels d'OQ-2, d'OQ-4 et d'OQ-5 attendent la location du VPS. Leurs outils sont prêts et passent sur le Mac et sur le compte de test : `lake-trial`, `tools/trial_workout.py` et `tools/inspect_run.py`. L'epic 2 démarre donc sans attendre ces essais, aux conditions suivantes :
  - il se développe et se teste sur le compte de test, avec des fixtures synthétiques ou anonymisées ;
  - ce qui dépend d'un résultat encore ouvert (nombre de zones FC, stream GAP, température, durées sur le VPS) suit le comportement observé sur le compte de test ; chaque cas de repli d'OQ-4 et d'OQ-5 reste codé et testé ;
  - les stories 1.2, 1.4, 1.5 et 1.6 restent `in-progress` jusqu'à leurs essais réels ;
  - un résultat qui contredit une hypothèse rouvre les stories concernées de l'epic 2 ;
  - la porte reste exigée **avant tout epic suivant** (epic 3 et au-delà) : aucune Publication sur le compte réel tant qu'une Séance à allures absolues n'est pas arrivée sur la montre et que sa Course n'a pas été relue.

- **OQ-1 — Publication intervals.icu avec une clé API : tranchée le 26/12/2026.** Sur le compte de test, avec une clé API, l'upsert par `external_id` (`events/bulk?upsert=true`) et la suppression par `external_id` (`events/bulk-delete`) fonctionnent : la restriction OAuth de la documentation ne s'applique pas. Aucun repli n'est retenu. L'essai a aussi montré qu'intervals.icu n'accepte pas de FC en bpm absolus : AD-5 et AD-8 sont ajustés. Essai et raisons : [`docs/decisions/0003-publication-intervals.md`](../../../../docs/decisions/0003-publication-intervals.md).
- **OQ-2 — DuckLake et dbt-duckdb sur DuckDB 1.5.6 (spike d'une demi-journée, en tête de la tranche 1).** Le spike tourne sur arm64 et Python 3.14. Il couvre : un attach `ducklake:postgres:`, l'installation des extensions au build de l'image, un `dbt build` avec `threads: 1`, et le chemin physique d'un modèle table après deux builds (bug `__dbt_tmp`, dbt-duckdb #617, corrigé sur `main` mais pas encore publié). L'attach se déclare avec le préfixe `ducklake:` ou `is_ducklake: true`, sinon la deuxième exécution d'un modèle table échoue. Le spike mesure aussi la durée de démarrage de `dbt build`, ajoutée à chaque synchro et à chaque lot d'import. Repli : catalogue DuckLake en SQLite, ou montée en DuckDB 2.0.x avec un `pg_dump lake` préalable. **Essai sur le Mac le 27/12/2026 : réussi avec dbt-duckdb 1.12.0, sans repli ; mesures sur le VPS ARM à faire (AR71).** Le `DATA_PATH` est enregistré par le catalogue à la première écriture : tout écrivain utilise `/data/lake/`, dans un conteneur. dbt tourne dans le processus du worker (`dbtRunner`). Essai, mesures et raisons : [`docs/decisions/0004-lake-ducklake-dbt.md`](../../../../docs/decisions/0004-lake-ducklake-dbt.md).
- **OQ-4 — Comportements d'intervals.icu (PRD Q4), à faire avec OQ-1.** Écritures sur le compte de test ; sur le compte réel, lectures, plus la seule Séance de test (AD-19). Le spike vérifie :
  - le **nombre de zones FC** du compte réel (AD-8). Moins de cinq : repli à décider avec Badr ;
  - l'existence du **stream GAP**, la GAP par lap et la valeur de `gap_model`. Sans stream GAP, toute la série des meilleurs efforts passe en allure brute (AD-3) ;
  - la température météo moyenne de l'activité. Si elle est absente, elle n'est pas affichée, et l'app le dit ;
  - la source de la charge d'une Course (allure, FC ou puissance) et la Form. Les deux restent descriptives (AD-26) ;
  - l'arrivée sur la montre, via HealthFit, d'une Séance à cibles d'allure **absolues**, avec un `threshold_pace` renseigné, vide, puis périmé : la même Séance de test est republiée sur le compte réel pour chaque cas (AD-19). L'essai d'OQ-1 a montré que sans seuil d'allure, le FIT exporté par intervals.icu n'a **aucune cible** sur les Blocs d'allure : OQ-4 confirme ce cas sur la montre, et vérifie qu'un seuil périmé ne change pas la valeur absolue. Si les cibles se perdent, on rouvre l'écriture du seuil **par l'outbox** (AD-5), jamais par une manipulation manuelle à l'usage.
- **OQ-5 — Contenu du FIT HealthFit (PRD Q9), test d'une soirée au début de la tranche 1.** Il se fait sur une Course réelle, dont le fichier reste hors du dépôt. On vérifie la fréquence de la FC, les laps et l'altitude, et on ajuste la durée minimale d'un Bloc jugé en FC (AD-11). Si les laps ne suivent pas les Blocs, ou si la FC est trop peu échantillonnée, la Conformité est `not_evaluable` (AD-22) et le Feedback est global. **Essai synthétique du 27/12/2026, compte de test :** une Course envoyée le jour de sa Séance lui est associée par intervals.icu (`paired_event_id`), avec un intervalle par lap. Le GAP est calculé par intervals.icu : stream `ga_velocity` et `gap` par lap. Un TCX ne porte pas de température. Il reste à essayer une Course réelle envoyée par HealthFit : [`docs/procedures/story-1-6-relire-la-course.md`](../../../../docs/procedures/story-1-6-relire-la-course.md).
- **OQ-6 — Durée de sommeil (PRD Q11), avant la tranche 3.** On vérifie qu'elle arrive dans le wellness d'intervals.icu (`sleepSecs`) via HealthFit. Sinon, le signal sommeil de AD-29 reste ignoré et signalé.
- **OQ-7 — Générateur du client TypeScript : tranchée le 18/12/2026.** `@hey-api/openapi-ts` 0.99.0 est retenu, en version exacte, à la place d'`openapi-typescript`, en maintenance et sans prise en charge déclarée de TypeScript 7. Essai et raisons : [`docs/decisions/0001-generateur-client-typescript.md`](../../../../docs/decisions/0001-generateur-client-typescript.md). TypeScript reste en 5.9.3 en v1. La règle de AD-18 (client généré, sans diff) ne change pas.

## Deferred

- **Orchestrateur de données** (Dagster, Airflow, Kestra) : le worker suffit en v1. On pourra l'ajouter plus tard sans toucher au domaine.
- **Contraintes de blessure structurées** vérifiées par le code : prévues pour la v1.1. Leur place est réservée (AD-12).
- **Correction de prédiction du chrono** propre à une distance (Vickers & Vertosick pour le marathon) ou par le kilométrage : si elle est ajoutée, ce sera sous forme de paramètre (AD-10).
- **DuckDB 2.0.x LTS / DuckLake 1.1** : décision au plus tard fin février 2027, avant la fin du support de DuckDB 1.5 (mars 2027). Migration faite si dbt-duckdb a déclaré sa compatibilité ; sinon, reportée avec sa raison et une nouvelle date. Elle est irréversible, à précéder d'un `pg_dump lake`.
- **TypeScript 7** : le générateur retenu par OQ-7 l'accepte déjà ; la montée de version est un choix à part, à faire quand le reste de l'outillage du front le permet.
- **Passage au cloud** : Postgres managé et Parquet sur S3/GCS ou MotherDuck. C'est un changement de configuration.
- **Valeurs par défaut des tables du Seuil d'allure** (pourcentages des zones d'allure et des allures Daniels, classement des références) et des facteurs de désentraînement : ce sont des paramètres (AD-11), dont les valeurs seront fixées dans les stories du constructeur de Blocs et du Mode Reprise.
- **Écriture du Seuil d'allure dans intervals.icu** : exclue en v1 (Q10, option A). Elle ne sera rouverte que si OQ-4 le rend nécessaire, et alors par l'outbox.
- **Affichage des signaux exclus** (puissance, VO2max, VFC, sommeil Apple) : rien en v1. Un éventuel affichage passera par un modèle `descriptive` (AD-26).
- **Indice de polarisation de Treff, HRRc, facteur d'efficience** : non utilisés en v1. Les bandes sont des seuils simples (AD-12).
- **Suivi de la répartition d'intensité réalisée, progression plus prudente après une blessure, repères de durée de Plan** : reportés par le PRD à la v1.2.
- **Fournisseur de stockage objet** : n'importe quel fournisseur compatible S3, puisque les données y arrivent chiffrées.
- **Supervision avancée** (Prometheus, Grafana) : en v1, on s'appuie sur les logs JSON et `sync_status`.
- **Évaluation de la qualité des prompts** (comparaison SM-5) : manuelle, hors CI.
- **Authentification, comptes, stockage chiffré des identifiants en base** : seulement si un partage est envisagé (NFR-6).
- **Remplacement du transport vers la montre** (v2) : un nouvel adaptateur.
- **Nutrition et sommeil** (v3) : emplacements vides dans `runner_profile`, en dehors de la durée de sommeil lue dès la v1.
