## Deferred from: code review of story 1-1-ouvrir-l-application-sur-mon-iphone (2026-12-18)

- **ARCHITECTURE-SPINE.md ne reflète pas le choix OQ-7.** L'ADR `docs/decisions/0001-generateur-client-typescript.md` retient `@hey-api/openapi-ts` 0.99.0, mais le tableau Stack du spine (ligne 679) indique toujours `openapi-typescript 7.13.0` et OQ-7 (ligne 868) y est encore présentée comme ouverte, sans lien vers l'ADR. Correction à faire dans le document d'architecture (hors code), pour qu'un agent ou un lecteur ne reparte pas sur le mauvais générateur.
  - **Résolu le 2026-12-18** (branche `fix/revue-story-1-1`) : tableau Stack, OQ-7 marquée tranchée avec lien vers l'ADR 0001, et entrée « TypeScript 7 » des reports mise à jour.

## Deferred from: code review of story 1-1-ouvrir-l-application-sur-mon-iphone, 2e passe (2026-12-18)

- **Tests manquants sur l'écouteur `visibilitychange` de `ServerStatus`.** Aucun test ne vérifie qu'un `visibilitychange` avec `document.visibilityState === 'hidden'` ne relance pas `getHealth`, ni que l'écouteur est retiré au démontage. Un `void check()` inconditionnel passerait les tests et enverrait une requête à chaque passage en arrière-plan. Impact faible : le retour au premier plan refait une vérification. Un test dans `frontend/src/ServerStatus.test.tsx` suffit.
  - **Résolu le 2026-12-18** (branche `fix/revue-story-1-1`) : deux tests ajoutés (page masquée, démontage) ; ils échouent sur une version sans condition et sans retrait de l'écouteur.
- **AD-1 dans ARCHITECTURE-SPINE.md ne renvoie pas à l'ADR 0002.** La décision sur l'assemblage des adaptateurs (`running.bootstrap`) n'est trouvable que dans `docs/decisions/0002-assemblage-des-adaptateurs.md` ; ajouter un lien depuis AD-1 pour qu'un lecteur du spine la trouve.
  - **Résolu le 2026-12-18** (branche `fix/revue-story-1-1`) : paragraphe et lien ajoutés sous la règle de AD-1.

## Décision D3 de la revue de la story 1.1 : arborescence AR1 (2026-12-18)

- **`backend/migrations/`, `data/dbt/`, `backend/tests/contract/` et `backend/tests/integration/` ne sont pas créés.** Décision de Badr : chaque dossier est créé par la story qui en a besoin, avec son contenu (par exemple `alembic init` pour `migrations/`). AR1 décrit l'arborescence cible ; git ne suit pas les dossiers vides.

## Report de la story 1-3-publier-modifier-et-supprimer-une-séance-de-test (2026-12-26)

- **Port `Credentials` pas encore créé.** AD-16 prévoit que la clé intervals.icu soit lue par athlète via le port `Credentials`. En story 1.3, `IntervalsCalendar` reçoit la clé dans son constructeur, et seul l'outil d'essai la lit dans l'environnement. Le port arrive avec la composition `running.bootstrap` (ADR 0002), au premier cas d'usage qui publie pour un athlète (epic 3, outbox).

## Deferred from: code review of stories 1-2 et 1-3 (2026-12-26)

- **[1.2] Pas de retour arrière documenté après un déploiement raté.** Si `compose up --wait` ou `/api/health` échoue dans `deploy/deploy.sh`, le schéma est déjà migré et la nouvelle version tourne ou est arrêtée ; le script affiche le chemin du dump mais rien ne dit comment restaurer (`pg_restore`) ni redéployer la version de `DEPLOYED_VERSION`, avec des migrations à sens unique (AR40).
- ~~**[1.3] Non vérifié : un Bloc en durée avec cible d'allure pourrait revenir en distance.**~~ Résolu le 28/12 (story 3.1) : les 9 formats de Séance, Blocs en durée avec allure compris, reviennent identiques du compte de test (`tests/fixtures/intervals/session_formats.json`, `tools/record_session_formats.py`). `_read_step` (`adapters/intervals/workout_format.py`) garde la distance dès que `raw["distance"]` est non nul. La fixture n'a aucun Bloc `- 10m 4:30-4:40/km Pace` ; si intervals.icu y ajoute une distance estimée, la relecture n'est plus identique (FR9). Pour trancher : publier ce Bloc sur le compte de test et regarder son `workout_doc`. Gravité si vrai : moyenne.
- **[1.3] `IntervalsCalendar.get()` télécharge tout le calendrier à chaque appel, et le limiteur est propre à chaque instance.** Acceptable pour une seule Séance de test ; à revoir avant que l'outbox de l'epic 3 n'utilise le port (fenêtre de dates autour de `workout.day`, limiteur partagé par processus).
- **[1.3] Le domaine ne porte pas la plage en bpm que l'ADR 0003 désigne comme référence de la Conformité.** `HrZones` ne contient que des numéros de zone intervals.icu ; à ajouter quand le `step` sera stocké, pour que les zones ne deviennent pas la cible FC du domaine.
- ~~**[1.2] Critères 3 et 4 (hors Tailscale, redémarrage du VPS) non vérifiés, mise en place du VPS non documentée (constat D1).**~~ Résolu le 27/12/2026 : VPS Hetzner CAX11 loué, procédure dans `docs/procedures/mise-en-place-du-vps.md`, critères 3 et 4 vérifiés (aucun port hors tailnet, retour seul après redémarrage).

## Report de la story 1-4-vérifier-que-le-serveur-sait-traiter-mes-courses (2026-12-27)

- ~~**Mesures OQ-2 sur le VPS ARM (AR71).**~~ Résolu le 28/12/2026 : sur le CAX11, une synchro d'une Course prend 4,1 à 4,5 s (NFR9 : 30 s), sans repli ; mesures dans l'ADR 0004.
- **Écriture `bronze` encore ligne par ligne.** Une transaction par lot ramène 4 000 lignes de 43 s à 6 s. Pour l'import de l'historique (epic 2), passer par un insert en bloc (Arrow ou `read_json`) si les lots restent lents.

## Report des stories 1-5 et 1-6 (2026-12-27)

- **Essais réels sur le vrai compte, depuis le VPS (AD-19).** Les outils sont prêts et passent sur le compte de test : `trial_workout.py` (commandes `account` et `fit`, garde `--athlete`) et `inspect_run.py` (`run` et `inventory`), lancés par le service `intervals-trial`. Il reste les trois cas de seuil d'AR69 sur la montre, la Course réelle envoyée par HealthFit, l'inventaire AR72, puis le choix des replis avec Badr. Les procédures sont dans `docs/procedures/`. Les stories 1.5 et 1.6 restent `in-progress` jusque-là.
- **Porte AR3 levée en partie pour l'epic 2 seulement** (ARCHITECTURE-SPINE, Open Questions). Elle reste exigée avant l'epic 3.
- **`inventory` lit les laps de chaque Course associée, une requête par Course.** C'est acceptable pour un inventaire unique. L'import de l'epic 2 passera par le lake.

## Report de la story 2-1-être-accueilli-et-naviguer-dans-l-application (2026-12-27)

- **VoiceOver et texte à 200 % à vérifier sur l'iPhone (UX-DR46, UX-DR47, UX-DR49).** Les tests vérifient les rôles, les libellés, `aria-invalid`, l'erreur reliée au champ et le bouton désactivé atteignable. Les tailles sont en `rem` sur `-apple-system-body`, sans hauteur fixe. Le parcours réel avec VoiceOver et en Grand texte reste à faire sur l'iPhone par Badr.
- ~~**Écrans Plan actuel, Historique et Profil coureur : « Cet écran arrive bientôt. »**~~ Résolu par l'epic 2 : Profil coureur est construit, et le hub Plan ne propose plus que lui (story 2.7). Plan actuel et Historique reviennent avec les epics 3 et 5.
- **`current_athlete` est mis en cache par le processus de l'API.** C'est sûr en v1 avec un seul athlète. Si un athlète est supprimé de la base pendant que l'API tourne (cas des tests d'intégration lancés sur une base servie), il faut redémarrer l'API.

## Report des stories 2-2 à 2-10 (2026-12-27)

- **L'import réel sur le vrai compte, depuis le VPS (AD-19).** Tout l'epic est vérifié de bout en bout sur une stack locale avec le compte de test : import en 14 lots, seuil proposé, profil validé, correction, synchro d'une nouvelle Course, suppression détectée. Avant le VPS, le compte réel ne doit pas être branché sur une stack du Mac (critère « mon compte réel sur le VPS » de la story 2.2).
- **Données synthétiques laissées sur le compte de test i868657.** 84 Courses TCX (du 7 nov. 2025 au 27 déc. 2026, dont 3 courses test à allure connue) et environ 53 jours de wellness. Une Course du 25 déc. a été supprimée pour l'essai de suppression. À effacer quand ce n'est plus utile, ou à garder comme jeu d'essai.
- **VoiceOver et texte à 200 % sur l'iPhone** pour les nouveaux écrans : import, formulaire du Profil (puces, rôles checkbox et radio), Seuil d'allure, Synchro, bannières hors ligne.
- **Tirer pour rafraîchir sans retour visuel pendant le geste.** Le geste lance la synchro, et « Synchro… » s'affiche ensuite. Une vraie animation viendra si le geste paraît mort sur l'iPhone.
- **Date d'effet d'une correction du seuil.** Une correction entre en vigueur le jour même (story 2.8 : « elle entre en vigueur »), et le message dit « Tes séances changent à partir de demain. ». Quand des Séances existeront (epic 3), il faudra vérifier que celles du jour gardent l'ancien seuil.
- **Records et tendances comptent aussi les Courses sans Ressenti.** La règle AD-23 (rien ne compte avant le Ressenti) arrive avec le Ressenti (epic 4) ; aucune Course n'en a avant.
- **`sync_status` ne couvre que la réception des Courses.** La publication (epic 3) et la sauvegarde (epic 6) ajouteront leurs volets ; l'écran Synchro montre « Publication désactivée » en attendant.
- **Propositions de seuil (`best_effort`, `periodic`, `recovery`) et revues après synchro.** L'origine existe dans `pace_threshold`, mais rien ne les crée encore : epic 4.
- **Une synchro ne relit que 7 jours avant la dernière réussie (`sync_overlap_days`).** Une Course plus ancienne modifiée ou supprimée dans intervals.icu n'est pas vue. Si ça arrive, une relecture complète des lots est à prévoir.
- **Premier build après le passage à l'incrémental : tout recalculer une fois.** Sur 83 Courses, il prend 126 s ; ensuite 7 à 9 s par lot et 4 à 9 s par synchro (NFR9 : 30 s). Sur un long historique réel, mesurer la durée d'un `--full-refresh` sur le VPS.

## Le VPS sur le compte de test (2026-12-28)

- **Nettoyer l'app avant de passer au vrai compte.** Décision de Badr : le VPS importe pour l'instant le compte de test i868657 (import du 28/12 : 12 lots en 3 min sur le CAX11, aucune erreur, seuil proposé 4:25 /km), et sa montre est branchée sur ce compte pour les essais des stories 1.5 et 1.6. Au passage au vrai compte, il faut vider la base `app` (athlète, historique, Profil, Seuil d'allure, statut de synchro, jobs) et le lake (`bronze`, `silver`, `gold`, catalogue `lake` et volume `lakedata`), puis changer `INTERVALS_API_KEY` dans `/opt/running/.env`. Sinon, les Courses synthétiques se mélangent aux vraies. La story 2.2 reste `review` jusqu'à l'import du vrai compte. L'architecture n'est pas modifiée.

## Epic 3 : Plan, génération et publication (2026-12-28)

Construit et vérifié : domaine (allures ADR 0005, Séances, garde-fous, Méthode, VDOT, arrêt), génération avec le LLM (3 tentatives, cycle de 5 min), persistance (migration `c3e5a7b90403`), cas d'usage, worker (`generate_plan`, `publish`, `publish_retry`), API et écrans (Nouvel Objectif, génération, relecture, Consigne, Plan actuel, Séance, Synchro › Publication, coût de l'IA). Les réponses de l'essai AR70 sont rejouées en CI (`tests/contract/test_recorded_plans.py`) : aucun appel réel au LLM en CI.

- **[3.3] Validation des tables d'allures sur un ancien plan (AR11) : faite le 2026-12-31.** Badr n'a qu'un ancien plan (un semi), jugé parfait pour lui ; il accepte de valider sur ce seul plan. Bandes, semaines allégées et hausse de volume confirmées ; plafond de sortie monté de 110 à 115 %. Détail dans ADR 0005. Sur le VPS : `tools/run_cap.py 115`.
- ~~**[3.4] Latence de la première tentative au-dessus du seuil d'AR70** sur les Plans de 16 semaines (voir ADR 0006).~~ Résolu le 2026-12-28 : Badr accepte environ 3 minutes et garde l'effort `medium`.
- **[3.11] Maquette du Plan proposé et textes « plus à jour » à valider par Badr (UX-DR45, UX-DR51).** L'écran est construit avec des textes provisoires (`PlanView.tsx`, `Staleness` dans `application/plans.py`).
- ~~**[3.12] Outil direct de l'epic 1 (`tools/trial_workout.py`) pas encore retiré.**~~ Résolu le 2027-01-01 : Plan réel publié par l'outbox, vu dans intervals.icu et sur la montre par Badr ; l'outil est retiré. Le service `intervals-trial` reste pour `inspect_run.py` (story 1.6). Il sert encore aux essais montre 1.5 et 1.6 de Badr. Il faut le retirer, avec le service `intervals-trial`, dès que ces essais sont faits (AD-5). La publication réelle par l'outbox est vérifiée le 2026-12-30 : `PUBLICATION_ENABLED=true` sur le VPS branché sur le compte de test i868657, « Resynchroniser », Séances visibles dans intervals.icu et sur la montre. À remettre à `false` avant le passage au vrai compte.
- **[3.12] `IntervalsCalendar.get()` lit tout le calendrier.** L'outbox n'appelle que `upsert` et `delete` : le problème noté en 1.3 ne la touche pas.
- **[3.7] Chargeur d'historique synthétique prêt, pas lancé** (`tools/load_synthetic_history.py`, AR74). Le compte de test a déjà des Courses importées, donc il n'a pas été nécessaire. Il écrit dans le lake local seulement, jamais dans intervals.icu.
- **[VPS] Avant de déployer l'epic 3,** ajouter `ANTHROPIC_API_KEY` dans `/opt/running/.env`, et laisser `PUBLICATION_ENABLED` absent ou à `false` (AD-5, AD-19).
- **[3.14] « Rafraîchir » sur la Séance du jour lance la synchro, mais l'état « courue » arrive avec l'epic 4.** Une Séance du jour reste « en attente de la course ».
- **[3.15] « Arrêter le plan » met la synchro en file sans l'attendre.** Elle s'exécute avant que les suppressions ne partent, mais l'annulation est enregistrée tout de suite. Si une Course du jour doit compter, l'epic 4 devra la rattacher au Plan arrêté.
- **[3.16] Une correction du seuil re-résout les Séances à partir de demain.** Celle du jour garde l'ancien seuil, ce qui répond au point laissé en 2.8.
- ~~**[front] Test d'onboarding instable sous charge** (« the import starts on request… ») : environ 1 échec sur 10 lancements complets de vitest, jamais en isolé. Un `findByRole` attend au-delà de 1 s.~~ Corrigé le 2026-12-28 : la lecture renvoie l'import en cours une fois lancé, et l'attente de la barre va jusqu'à 3 s. 12 lancements complets sur 12 réussis ; à surveiller en CI.
- **VoiceOver et texte à 200 %** à vérifier sur l'iPhone pour les nouveaux écrans : la sheet Consigne (focus sur le titre, arrière-plan inerte, retour au bouton), les semaines dépliables, « ≈ 5:40 /km » lu « environ 5 minutes 40 par kilomètre ».

## Epic 4 : rattachement et Ressenti (2026-12-28)

Stories 4.1 et 4.2 faites pendant l'essai 1.6, avant la porte AR3, à la demande de Badr. À reprendre si le rapport 1.6 change la donne (laps, GAP).

- **[4.1] Conformité** : faite en 4.4 (`evaluate_compliances` après le rattachement et après une réponse « C'est ta séance ? »).
- **[4.1] Séance manquée** : `advance_calendar` (AD-21) n'existe pas encore. Une Séance de la veille non réalisée reste `planned`, et le rattachement accepte `planned` ou `missed`.
- **[4.1] Effacement de l'état d'essai** : il faut le lancer sur le VPS **avant** de déployer la 4.2 (docs/procedures/story-4-1-effacer-l-essai.md).
- **[4.2/4.7] Feedback** : la ligne `feedback` naît dans la transaction du Ressenti ; la tâche part juste après le commit. Si elle se perd, l'écran la relance (pas de `job_id`) ou la passe en « erreur d'analyse » (tâche finie sans résultat). La sheet Ressenti se ferme après l'envoi : « Analyse en cours… » se lit sur l'écran de la Séance, pas encore dans la sheet.
- **[4.2] Sheets pendant une saisie** : UX-DR9 veut qu'aucune sheet ne s'ouvre pendant une saisie. La sheet Ressenti s'ouvre dès que la liste arrive : à régler avec la file de sheets complète (propositions, epic 6).
- **[4.2] Focus après le Ressenti** : il ira sur « Mon avis (IA) » quand la sheet ouvrira l'écran de la Course (avec la liste des Courses, story 4.12).
- **[4.2] VoiceOver et texte à 200 %** : à vérifier sur l'iPhone (options en une colonne en grand texte).
- **[4.4] Laps** : récupérés avec les streams (`GET /activity/{id}?intervals=true`, clé `laps`). Les Courses déjà importées n'en ont pas : seule une nouvelle synchro de la fenêtre les ramène. Une Course sans laps donne une analyse globale.
- **[4.4/4.12] Écran d'une Course** : il s'ouvre depuis une Séance réalisée, depuis « Dernier feedback » à l'Accueil et depuis une Course libre du Plan actuel.
- **[4.5/4.18] Tendances** : FC à allure comparable (footing, ±10 s/km, 3 Courses sur 8 semaines) et découplage (sortie longue de 40 min ou plus). Sans assez d'historique, l'allure moyenne les remplace. Seuils à revoir avec de vraies données.
- **[4.7] Effort du Feedback** : `low` (Opus 5.5), pour tenir la première tentative sous 30 s (NFR9). À mesurer sur le VPS avec de vrais appels, crédit Anthropic rechargé.
- **[4.7] Température** : le Feedback ne reçoit que des faits `decision` ; la température (descriptive) reste hors prompt.
- **[4.9] Bilan** : un Plan terminé ne demande pas encore son Bilan (AD-24) : il vient avec l'epic 5.
- **[4.10] Plafond dépassé** : le ⚠️ est calculé à la lecture, sur l'état courant (il disparaît seul). La proposition `cap_breach` qui ramène au plafond arrive avec les propositions (epic 6) et `post_sync_reviews`.
- **[4.17] Graphe** : SVG maison, sans bibliothèque ; pas encore de crosshair au toucher ni de vue tableau. Rendu à regarder sur l'iPhone (taille du texte, mode sombre).
- **[4.4–4.6] Libellés** : verdicts « respecté / hors cible / non jugé » et libellés de la Matrice provisoires, à relire sur l'iPhone.

## Story 4.14 — sauvegardes

- Les crons (sauvegarde 01:30, maintenance dimanche 02:30) suivent l'heure du serveur,
  pas le fuseau du Profil ; le verrou du lac évite tout croisement avec la synchro de
  03:00 locale, quel que soit l'ordre.
- Dumps par propriétaire (`app_rw`, `lake_rw`) : pas de superutilisateur dans le worker.
  Les rôles eux-mêmes ne sont pas sauvegardés : `db-init` les recrée avant restauration.
- Essai de bout en bout fait dans l'image (dépôt restic local, bases supprimées puis
  restaurées).
- **Restauration réelle réussie le 2026-12-30 (AR43).** Sauvegarde fraîche du VPS vers
  Backblaze B2, puis restauration sur une instance vierge (projet Docker `restore-test`
  sur le Mac, 0.4.5, copie désarmée : publication, clés intervals.icu et Anthropic
  vides, worker jamais démarré). Comptes identiques au VPS : Profil 1, Plans 8,
  Séances 37, Courses rattachées 0, Ressentis 0, Courses dans le lac 83 ; l'API lit
  le Profil validé. Instance effacée ensuite. Pour la porte de lancement :
  `--restored-on 2026-12-30`, valable 30 jours (`WINDOW_DAYS`) : à refaire
  sur le vrai compte avant le jalon 1 de la v1 (vers le 24 janvier 2027, PRD §10).

## Story 5.1 — Épreuve

- UX-DR51 : les maquettes de l'Épreuve ne sont pas dessinées ; l'écran suit les
  composants existants (badge « 🏁 Épreuve », choix radio). À valider par Badr.
- La Course rattachée à une Épreuve est retirée des références des garde-fous
  (plafond, volume) par son jour et sa distance ; elle compte toujours pour l'arrêt.

## Story 5.2 — affûtage

- Lecture retenue de « baisse de 41 à 60 % » : volume **moyen** des semaines
  d'affûtage (Épreuve exclue) comparé à la dernière semaine non allégée d'avant.
  Fréquence : au plus une Séance de moins que cette semaine ; qualité : une Séance
  rapide par semaine d'affûtage sauf celle de l'Épreuve. Seuils en paramètres.
- Plages : ≤ 30 km → 2 semaines, au-delà → 3 (`taper_weeks_by_distance`).

## Story 5.4 — Bilan

- Calculé à la première ouverture une fois toutes les Ressentis données, puis figé
  (`plan_review`, écrit une seule fois). Pas de calcul en tâche de fond.
- « Records » : meilleur effort de chaque distance pendant le Plan qui bat tous ceux
  d'avant (gold_best_effort). Chrono d'une date cible : meilleur effort sur la
  distance de l'Objectif pendant le Plan, sinon « pas de chrono ».
- `partial` : la réception était en échec au moment du calcul.

## Story 5.5 — Historique

- AR55 (Plans clos avant la livraison) : le Bilan se calcule à sa première ouverture,
  comme pour tout Plan clos ; aucun lot de rattrapage. Un vieux Plan d'essai dont des
  Courses n'ont pas de Ressenti demandera ces Ressentis d'abord.
- L'état vide reprend le style des autres écrans : à valider par Badr (« validé »).

## 5.6 — Plan qui se souvient
- Si une Course arrive entre la demande et le job de génération, son Ressenti manque : le job génère sans citer de Bilan (cas rare, demandé à la génération suivante).
- Un Bilan pas encore ouvert est recalculé à la génération sans être figé, pour que celui que tu ouvres garde sa CTL.

## 6.1 — Déplacer une Séance
- Seul le plafond de sortie (RUN_CAP) bloque ; le volume hebdomadaire avertit, les jours hors habitudes informent. Seules les violations ajoutées par le déplacement comptent (clé garde-fou + jour).
- Une Séance déjà au-dessus du plafond garde sa violation en changeant de jour : elle bloque aussi le déplacement (l'écart est nommé). La réduction est la story 6.6.
- Maquette « Déplacer » avec flèches de semaine à valider par Badr (UX-DR51).

## 6.2 — Modifier une Séance à la main
- « Baisse jamais refusée » est lue sur la distance : si la distance ne monte pas, un plafond franchi devient un avertissement. Le garde-fou d'intensité (3.3) ne tourne pas sur une modification à la main.
- Les modifications de Badr sont comptées dans `snapshot.athlete_edits` (SM-C1), à part des futurs Ajustements.

## 6.3 / 6.4 — Imprévu « Dernière minute » et propositions
- Table `proposal` (migration f2b4d6e90d12, à déployer) : au plus une ouverte par `kind` (index unique partiel). Effacée avec l'essai.
- « Dernière minute » vise la prochaine Séance à venir (aujourd'hui ou plus tard), jamais l'Épreuve. « Déplacer » choisit le premier jour libre dans les 7 jours qui garde les plafonds, de préférence un jour habituel.
- Confirmation : l'effet est recalculé ; si son empreinte diffère, 409 PROPOSAL_STALE et le front relit la proposition à jour (pas de `replacement` dans le problème : la liste des actions en attente la recalcule).
- Les réductions de plafond dans la proposition (FR19) viennent avec la story 6.6.
- « Empêchement » est sur la Séance du jour et sur « Plan actuel » ; les autres Séances gardent l'annulation simple.

## 6.5 — Malade
- Protocole en paramètres (`sick_*`). Fièvre/sous le cou : J0–J4 annulées, reprise en footing Z2 à 50 % puis 75 %, espacée d'au moins 48 h, normale à J10. Au-dessus du cou : Séance du jour raccourcie d'un tiers en footing (ou annulée), puis seules les Séances non-endurance deviennent des footings jusqu'à J4.
- L'Épreuve dans la fenêtre du protocole est proposée annulée (cause « sick »).
- « Protocole en cours » = la dernière proposition Malade confirmée tant que sa fin n'est pas passée ; elle entre dans le prompt de génération.
- Les signaux d'alarme sont un texte fixe à faire valider par Badr.

## 6.6 — Plafond dépassé
- Ouverte après chaque synchro (`cap_breach.review`) si une Séance des 7 prochains jours dépasse le plafond, hors Séances refusées (`snapshot.cap_refused`). Les réductions s'enchaînent dans l'ordre des dates : une Séance réduite devient la référence des suivantes.
- Une Séance rapide est réduite en baissant sa partie rapide jusqu'à ce que la séance entière tienne sous le plafond.
- Un Imprévu (dernière minute, malade) inclut les réductions qu'il provoque (FR19).
- Maquette et texte « plafond dépassé » à valider par Badr (UX-DR45, UX-DR51). Le frontend réutilise la feuille de proposition générique.

## Story 6.7 — Demander un changement à l'IA

- Le libellé « 110 % de ta plus longue course des 30 jours » du refus GUARD_RUN_CAP est écrit en dur côté front ; à relire avec les textes UX (plafond paramétrable `run_cap_pct`).
- La fermeture de la feuille pendant l'attente laisse le job finir : la proposition attend sur l'Accueil (dismissed_at posé à la création), sans notification.
- Les empreintes (fingerprint) remplacent une colonne `revision` sur `workout` ; à reconsidérer si d'autres éditions concurrentes apparaissent.
- Pas de mesure réelle du coût/latence de l'appel `llm_edit_model` (effort low) : à faire avec le crédit Anthropic.

## Story 7.1 — Déclarer une blessure

- « Légère » ne touche pas l'Épreuve dans les 7 jours (contrairement à « Malade » qui l'annule) : à trancher avec Badr.
- Les critères de « Forte ou gênante » / « Légère » / « Autre » sont des textes provisoires à valider (UX, sans pathologie nommée).
- L'Imprévu « Blessé » n'a pas de table `disruption` dédiée : il vit dans la `proposal` confirmée (payload reason=injury), comme « Malade ».
- Migration `a3c5e7f92e14` (index plan_one_active étendu à suspended) à déployer.

## Story 7.2 — Vivre avec un Plan en pause

- « Plan annulé : la date est passée pendant la pause » se déduit de `ended_at > target_day` (date UTC) : pas de colonne de raison sur `plan`.
- Le prompt reçoit désormais « Imprévu en cours (maladie ou blessure) » ; à relire lors de la prochaine mesure LLM.
- Maquette de la carte « Plan en pause » à valider sur iPhone (UX-DR30).

## Stories 7.3 et 7.4 — Revoir le plan, appliquer la révision

- Une révision est un enregistrement `plan` avec `revises_id` (migration `b4d6f8a03f15`), pas une ligne `proposal` de kind `plan_revision` : elle réutilise toute la relecture d'un Plan proposé (Consigne, régénération, abandon = « Garder mon plan actuel »). Le kind `plan_revision` reste inutilisé.
- Comme un Plan proposé, une révision proposée remplace un autre Plan proposé (et inversement) : un seul à la fois.
- « Plus à jour » se détecte par l'empreinte des Séances à venir (`revises_digest`) : un Imprévu confirmé sans aucun changement de Séance ne rend pas la révision caduque.
- Les Séances remplacées passent annulées avec la raison `revised`, masquées de la semaine et du Bilan ; l'acceptation reprend le seuil, les paramètres et la Méthode de la révision.
- SM-C1 : `revision.applied()` compte les révisions acceptées ; pas encore exposé dans l'UI.
- Maquette du bouton « Revoir le plan » à valider (UX-DR51).

## Story 7.5 — Reprendre un Plan en pause

- « Reprendre » est une révision du Plan en pause : les nouvelles Séances commencent demain (premier jour de toute génération), pas aujourd'hui.
- La blessure « se clôt » parce que le Plan redevient actif : aucun état d'Imprévu stocké à part.

## Story 7.6 — Repartir en douceur après un long arrêt

- Table des facteurs de désentraînement provisoire : 14 jours → 95 % de la vitesse, 28 jours → 90 % (`recovery_factor_pct`). À valider (AD-11) avant usage réel.
- Un arrêt sans aucune Course visible dans l'historique lu (365 jours) garde le refus « Aucune course depuis au moins 14 jours » : pas de dernière semaine normale pour borner la reprise.
- La dernière semaine normale saute une semaine allégée, mais pas une semaine d'affûtage (l'historique ne dit pas laquelle l'était).
- Le facteur appliqué au seuil corrigé pendant une reprise en attente se recalcule depuis les repères (± 1 jour près de la génération).
- Correctif de 7.1 : la contrainte `plan_status` ne connaissait pas `suspended` (migration `d7a9c1e26b17`), vu par le nouveau test d'intégration.
- Migrations à déployer : `c5e7a9b14a16` (repères) et `d7a9c1e26b17` (contrainte).

## Story 7.7 — Être prévenu quand ma date est trop proche

- `RECOVERY_TOO_LATE` ne vaut que pour un nouvel arrêt : une révision d'un Plan déjà en Mode Reprise (mêmes repères) reste possible sous 4 semaines.
- Texte du message à valider avec Badr.

## Story 7.8 — Sortir du Mode Reprise

- La sortie efface les repères du Plan (`recovery=None`) : le repère « reprise » disparaît aussi des semaines passées.
- La réestimation de sortie est d'origine `periodic` (pas d'origine dédiée dans la contrainte) ; écart minimal `threshold_change_min_s = 3` s/km, à valider.
- `in_force` départage désormais deux versions confirmées au même instant par leur id uuid7.
- Le module `new_paces` (proposition `pace_threshold`) servira à la story 8.5.

## Story 7.9 — Recevoir un conseil quand le Plan ne me correspond plus

- Le conseil vit dans `proposal` de kind `plan_revision` (payload reason, ended) : « Fermer » = refus, fin d'épisode = `ended` quand les signaux retombent.
- **Maquette et textes du conseil à valider par Badr (UX-DR45, UX-DR51)** — c'est un critère de la story, non fait.
- « Plan en attente de l'Épreuve » exclu via `_awaiting_race`, sans test dédié.
- Une génération de révision qui échoue après coup n'est pas renvoyée vers le conseil : l'échec s'affiche sur la carte « Révision non créée ».

## Story 8.1 — Connaître mes valeurs habituelles

- **AR10 à vérifier par Badr sur le vrai compte** : la durée de sommeil arrive-t-elle par HealthFit dans le wellness (`sleepSecs`) ? Le Profil affiche « Non reçue : signal ignoré » si aucun jour n'en a ; l'outil de calibrage (8.3) donnera le nombre de jours reçus.
- Ligne de base : jours mesurés dans les 60 jours qui précèdent les 7 derniers, 28 au moins ; variabilité = écart-type des jours ; moyenne récente = 7 derniers jours, 4 mesurés au moins. Écart exprimé en écarts-types, du côté défavorable. Seuil provisoire 1,0 (`overload_gap_spreads`), à calibrer en 8.3.
- Une FC au repos ou un sommeil à 0 est traité comme absent.
- Textes du « Suivi de la fatigue » (UX-DR12) à valider.

## Story 8.2 — Observer mes signes de fatigue

- `overload_episode` n'a pas de clé unique (athlète, date) comme l'écrit AD-29 : un épisode clos puis un nouveau le même jour, sur un fait nouveau, doit rester possible. L'index partiel « un seul ouvert » est là.
- Fait nouveau = un 🥵 qui n'était pas dans l'épisode précédent, ou un signal plus dégradé (ou nouvellement dégradé) qu'alors.
- L'évaluation après Ressenti tourne dans l'API juste après `record_feeling` (deux transactions) ; la synchro la refait de toute façon.
- La réinitialisation d'essai (AR73) efface aussi les épisodes, puisqu'elle efface les Ressentis.
- Textes du suivi (« Fatigue observée depuis le … », « 3 Courses 🥵 d'affilée · FC au repos … ») à valider.

## Story 8.3 — Calibrer la détection sur mon passé

- **À faire par Badr sur le VPS** (après déploiement des migrations jusqu'à `f9c1e3a48d19`, sur le vrai compte) : saisir ses périodes avec `tools/calibrate.py add`, lancer `run` avec plusieurs `--gap`, puis `keep --gap X` si le critère est atteint. Les périodes sont dans `app.calibration_episode`, donc dans la sauvegarde restic ; jamais dans le dépôt.
- L'outil est dans `tools/` (copié dans l'image) et lit le lake en lecture seule, sans prendre le verrou `lake` d'AD-29 : un rejeu pendant un dbt build lirait l'état précédent, sans risque d'écriture.
- Une alerte compte pour une période si elle la touche à 3 jours près (`overload_calibration_lead_days`). Critère FR16 : plus de la moitié des périodes détectées et aucune fausse alerte.
- Seul le seuil en écarts-types (`--gap`) se règle par l'outil ; les autres valeurs (28 jours, 7 jours) restent celles de `parameter_set`.
- `keep` marque `overload_calibrated` ; quitter l'observation seule est une étape à part (`observe --off`, story 8.4).

## Story 8.4 — Alléger mon Plan quand la fatigue s'installe

- Quitter l'observation seule : `tools/calibrate.py observe --off`, refusé tant qu'aucun calibrage n'est retenu (`overload_calibrated`). Pas d'écran : c'est un réglage de Badr.
- La proposition couvre les 7 jours qui commencent le jour où elle est lue : laissée en attente, elle glisse d'un jour chaque jour et « Confirmer » renvoie « relis la proposition mise à jour » (FR19 : revérifiée, pas expirée).
- L'épisode se ferme quand sa proposition est confirmée ou refusée, à l'évaluation suivante (le hook `on_refuse` ne reçoit pas la proposition). Une proposition ouverte devient caduque quand les signaux retombent.
- « Moins de 7 jours » se compte depuis la date UTC de confirmation (`decided_at`), pas la date locale : un écart d'un jour possible autour de minuit.
- Séance allégée : la date de l'allègement est dans le snapshot (`adjusted_on`) ; l'augmenter (distance, type ou intensité) est refusé jusqu'à J+7 avec la date. La raccourcir reste permis.
- Textes du pourquoi (« Tes 3 dernières Courses étaient 🥵, et ta FC au repos est à … ») à valider (UX-DR51).

## Story 8.5 — Recevoir des allures à jour

- La revue tourne après chaque synchro, après la sortie du Mode Reprise. Repère = dernière estimation (quel que soit son sort) ou dernière date d'effet d'un seuil confirmé, correction manuelle comprise : seul un effort *postérieur* à ce repère peut déclencher.
- « Améliore un meilleur effort des 16 dernières semaines » = bat le meilleur temps de la même distance (même base GAP/brute) dans les 16 semaines qui précèdent cet effort. Une première fois sur une distance ne compte pas.
- Période de revue : 35 jours (`threshold_review_days`, dans la fourchette 4 à 6 semaines).
- Une estimation sous l'écart minimal est gardée en `rejected` avec sa raison : elle fixe le repère, et l'historique (versions confirmées seules) ne la montre pas.
- Pas de revue si un Plan actif, proposé ou en génération porte des repères de reprise (Mode Reprise en cours, ou reprise en attente). Un Plan en pause (blessure) n'arrête pas la revue.
- Sans assez de distances, rien n'est noté : la revue se refait à chaque synchro jusqu'à ce que les efforts suffisent (calcul local, sans coût).

## Revue des 64 stories en `review` (2026-12-30)

Lecture du code et des tests face aux critères, sans essai sur iPhone ni sur le VPS.
48 stories passent en `done`. 16 restaient en `review` : leur code est prêt, il manquait
un geste ou un accord de Badr. Le même jour, Badr a donné six accords sur captures :
il en reste 10.

- **1.5** : essais sur la montre avec les trois cas de seuil. **2.2** : import du vrai compte depuis le VPS.
- **4.13** : rejeu des avis et notes de Badr. **4.14** : restauration réelle faite le 2026-12-30. **4.15** : mesures, restauration et CI notées dans `tools/launch_check.py`. **4.16** : lancement du premier Plan.
- **5.7** : comparaison à l'ancien plan de semi-marathon de Badr (le semi remplace le marathon, PRD §21). **5.8** : point après environ 3 semaines du premier Plan (la story le voulait avant les epics 6 à 8, déjà codés).
- **Validés par Badr le 2026-12-30** : 5.1 (Épreuve), 6.1 (flèches de semaine, avec les sept jours remis sur une ligne), 6.6 (« plafond dépassé »), 7.3 (« Revoir le plan »), 7.9 (conseil) et la table de désentraînement de 7.6 (95 % à 14 jours, 90 % à 28 jours).
- **8.1** : vérifier que le sommeil arrive sur le vrai compte (AR10). **8.3** : périodes de fatigue et calibrage.

Écarts trouvés et corrigés pendant la revue, avec un test pour chacun :

- 5.4 : une Course refusée (« Non, course libre ») manquait au Bilan ; « pas de chrono » ne s'affichait plus pour une date cible.
- 6.6 : une Séance rapide pouvait être raccourcie plus que le plafond ne le demande.
- 6.7 : l'IA pouvait alourdir une Séance allégée depuis moins de 7 jours, ou proposer de l'allure de course en Mode Reprise.
- 3.14 : distance et durée totales absentes du détail d'une Séance à venir.
- 3.15 : « Arrêter le plan » attend maintenant la synchro (30 s au plus) avant d'annuler. Sans réponse d'intervals.icu, le Plan s'arrête quand même.
- 4.15 : `launch_check.py` lit les paramètres en vigueur et bloque si les garde-fous d'historique sont éteints.

Restent ouverts, sans bloquer :

- VoiceOver et texte à 200 % à essayer sur iPhone.
- 7.1 : « Légère » ne touche pas l'Épreuve ; à trancher par Badr.
- 7.9 : l'exclusion « en attente de l'Épreuve » n'a toujours pas de test dédié.

## À revoir si besoin : relance d'une génération perdue (revue du 2026-12-30)

`restart_lost_generation`, appelé par `GET /plan-state` (`application/plans.py`). Badr a choisi de ne pas corriger pour l'instant.

- Si la file de tâches est en panne, `_start` passe le Plan en échec puis relance l'exception : `/plan-state` répond une fois en 500. Correctif : `try/except` qui journalise sans relancer.
- Deux lectures simultanées d'un Plan perdu depuis plus d'une minute peuvent lancer deux générations, donc deux appels payants. Correctif : `queueing_lock=str(plan_id)` dans `enqueue_generation`, ou relire le Plan verrouillé avant de lancer la tâche.

## Nombre de Séances par semaine : une cible (décision de Badr, 2026-12-31)

Badr avait choisi 4 Séances par semaine, et l'IA en plaçait 3 : le champ n'était qu'un maximum. Il devient une cible, sans changer le nom du champ (`max_sessions_per_week`, ni base ni API touchées).

- La consigne de génération demande exactement N séances par semaine, chacune avec un vrai rôle (sortie longue, qualité, endurance, récupération) et une durée utile pour ce rôle, et une progression d'une semaine à l'autre. Badr a refusé une première version qui demandait de raccourcir les séances pour tenir les plafonds.
- Nouveau contrôle `sessions_per_week`, pour la génération seulement (une Séance annulée ensuite n'est jamais refusée). Il autorise une de moins pour une semaine courte (la première ou la dernière), allégée, d'affûtage ou de l'Épreuve, et autant que de jours possibles s'il y en a moins. Les garde-fous de sécurité restent prioritaires : une semaine trop courte est refusée, et l'IA réessaie avec la raison.
- Pas de contrôle en Mode Reprise ni pendant un protocole « Malade » : leurs règles décident.
- L'Objectif est refusé si les jours disponibles sont moins nombreux que les Séances choisies.

## Premier Plan du vrai compte sans Mode Reprise ni garde-fous d'historique (décision de Badr, 2026-12-31)

Sur le vrai compte, après une pause du 14/11 au 24/12, le Mode Reprise a produit un Plan de semi trop bas pour Badr : 4,6 puis 10,8 km la première semaine, une sortie longue sous 6 km, puis une montée bornée à +10 % par semaine. Badr a choisi de générer son premier Plan sans ces protections, puis de les rallumer pour les Plans suivants.

- Nouveau paramètre `comeback_rules` (Mode Reprise et refus après un arrêt), éteint et rallumé avec les garde-fous d'historique par `tools/guards.py off|on`. Valeur par défaut : allumé.
- Les autres garde-fous restent : jours, une Séance par jour, sortie longue, indisponibilités, nombre de Séances, date, semaines allégées, intensité, affûtage.
- `launch_check.py` reste rouge tant que l'un des deux est éteint.
- À rallumer après la génération du premier Plan : `tools/guards.py on`. Un Plan généré garde la version de paramètres avec laquelle il a été fait.
- À corriger plus tard, si le Mode Reprise sert de nouveau : sa consigne affiche « 0 km » de volume récent et ne donne pas de point de départ, donc l'IA démarre au plus bas et les +10 % par semaine l'y gardent (voir la proposition du 2026-12-31 : point de départ près du plafond de reprise, et plancher à 80 %).
