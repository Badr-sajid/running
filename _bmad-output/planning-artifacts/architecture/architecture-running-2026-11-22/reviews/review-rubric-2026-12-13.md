# Revue rubrique — ARCHITECTURE-SPINE.md (running, mise à jour du 2026-12-13)

- **Objet revu** : `../ARCHITECTURE-SPINE.md` (AD-1..AD-30, OQ-1, OQ-2, OQ-4..OQ-6), surtout le diff du jour contre `HEAD`
- **Références** : `prd.md` (FR-1..FR-24, NFR-1..NFR-10), `EXPERIENCE.md`, décisions finales du 13/12 dans `../.memlog.md` (non rouvertes)
- **Exclus** : amendements PRD déjà prévus (FR-2, FR-18, FR-24)
- **Méthode** : lecture croisée des documents, plus une comparaison par script des lignes `Binds` et de la carte des capacités. Aucune exécution, aucune vérification de versions.

## Verdict

Les décisions du 13/12 sont fidèlement reportées et la plupart des Rules sont vérifiables, mais le spine **n'est pas encore prêt** pour les epics Plan et Seuil d'allure. Une `plan_revision` n'expire plus, alors que sa vérification d'acceptation, son cycle de vie et son seuil épinglé restent conçus pour une proposition d'un jour. Aucun constat critique, 3 hauts, 8 moyens, 7 bas. Les corrections sont des ajouts de règles ; aucune ne rouvre une décision de Badr.

## Grille

| Critère | Évaluation | Commentaire |
| --- | --- | --- |
| Fixe les vrais points de divergence | Partiel | Bien fixés : épisode de révision, réponse unique, import par lots, allure approximative. Manquent : le cycle de vie des propositions (H-2) et l'amorçage du seuil pendant l'import (M-2). |
| Rules applicables et efficaces | Majoritairement | `acceptance_check` n'empêche pas tout ce que AD-4 et AD-21 disent prévenir (H-1). |
| Rien de risqué sous Deferred | Oui, avec réserve | Les valeurs des tables sont bien des paramètres. La forme de la table des zones doit être contrainte (M-6). |
| Couvre le PRD | Oui, avec réserves | Tous les FR sont dans la carte ; NFR-3 et NFR-5 n'y sont pas (B-1). Source des records anciens non fixée (M-7). |
| Données, état, API | Partiel | H-2, M-1, M-3. |
| Déploiement, environnements, opérations, sécurité | Oui | Décidés (AD-16, AD-17, AD-19, AD-25). Les changements du jour ne les affaiblissent pas. |
| Tests | Oui | AD-19 couvre les nouveaux mécanismes par la règle générale. |
| Cohérence interne | Partiel | M-4, M-5, B-1 à B-3. |

## Constats

### Critiques

Aucun.

### Hauts

**H-1 — `acceptance_check` ne voit pas ce qui a changé dans le Plan *actif* depuis la génération de la révision (AD-4, AD-21).**
Les trois motifs de `PLAN_STALE` (Séance passée, garde-fou `always`, constat des 14 jours) suffisent pour un Plan *proposé*, pas pour une `plan_revision`. Pendant que celle-ci attend, le Plan courant continue :
- **Sécurité.** Révision générée lundi, « Malade » confirmé mardi (5 jours annulés), révision acceptée mercredi. Si ses Séances sont encore à venir et sous les plafonds, elles remplacent le protocole. Même effet avec un allègement de surmenage : le blocage de 7 jours ne vise que les hausses **manuelles**.
- **Séance du jour.** Révision générée le matin avec une Séance ce jour, Course courue et rattachée à midi, révision acceptée le soir. La date n'est pas passée, donc la vérification réussit, mais l'unicité `(plan_id, date)` de AD-9 est violée.
- **Modification perdue.** Une Séance déplacée après la génération est écrasée sans être annoncée, contre FR-19.

De plus, la première puce de « Confirmation » (AD-4) impose `PROPOSAL_STALE` à toute proposition dont une Séance visée a changé, alors que la quatrième renvoie la `plan_revision` à `PLAN_STALE`. Deux epics peuvent lire deux règles.

*Correctif* : dans `acceptance_check`, ajouter pour une `plan_revision` : « un Imprévu, un Ajustement ou une `user_modification` a été enregistré sur le Plan depuis `base_plan_version`, ou une Séance proposée tombe un jour qui porte déjà une Séance *réalisée* ». Ne pas comparer simplement `plan.version`, qui change aussi pour un rattachement ou une nouvelle résolution. Dans AD-4, limiter la première puce aux autres `kind`. Ajouter dans AD-9 que la génération reçoit les protocoles et allègements encore en cours comme contraintes, puisque « Revoir le plan » est maintenant possible à tout moment.

**H-2 — La `proposal` n'a pas de machine à états, alors que deux de ses types n'expirent plus (AD-4, AD-18, AD-21, AD-30).**
AD-21 affirme que « seules les transitions ci-dessous existent », mais ne contient ni `proposal` ni `revision_episode`. L'expiration du soir masquait ce trou ; elle ne s'applique plus à `plan_revision`. Restent non décidés :
- le sort d'une `plan_revision` ouverte quand le Plan passe *terminé*, *annulé* ou *suspendu* : elle reste dans `GET /pending-actions` sans pouvoir être acceptée ;
- deux « Revoir le plan » successifs : aucune unicité ne limite les révisions ouvertes ou en génération, et « remplacement » n'est défini nulle part ;
- la sortie d'une révision `PLAN_STALE` : la ligne « Régénérer » n'existe que pour *proposé* → *proposé* ;
- la fermeture de la `proposal` `pace_threshold` quand son seuil passe `superseded` par une correction manuelle ;
- la fin du `revision_episode` quand le Plan n'est plus *actif*.

*Correctif* : ajouter à AD-21 une machine **Proposition** : *ouverte* → *confirmée* | *refusée* | *expirée* | *remplacée* | *caduque*. Règles : au plus une `plan_revision` *ouverte* par Plan (index partiel) ; une nouvelle remplace l'ancienne quand sa génération réussit ; `request_plan_revision` est idempotent (`queueing_lock` par Plan) ; un Plan qui passe *terminé* ou *annulé* rend *caduques* ses propositions de `scope = plan` et termine son épisode ; une suspension rend aussi *caduque* la `plan_revision` ouverte ; un seuil *rejeté* ferme sa proposition. Ajouter la ligne « Régénérer » pour une `plan_revision` périmée, et une machine **Épisode de révision** : *ouvert* → *répondu* → *terminé*.

**H-3 — La version `recovery` épinglée peut être rejetée par une autre estimation pendant la relecture (AD-21, AD-27, AD-28).**
AD-21 impose au plus un seuil *estimé* par athlète, et toute réestimation fait passer l'*estimé* précédent à *rejeté*. Or un Plan *proposé* ou une `plan_revision` peut maintenant attendre plusieurs jours avec une version `recovery` *estimée*. Le Plan n'étant pas encore en Mode Reprise, la revue périodique n'est pas suspendue : une synchro peut rejeter la version épinglée. L'acceptation confirmerait alors un seuil *rejeté*, ou ferait perdre le facteur de désentraînement. La correction manuelle a la même contradiction : AD-21 dit que l'*estimé* ouvert passe *rejeté*, AD-27 dit que la version `recovery` est « recalculée », alors que les versions sont immuables. AD-27 ne dit pas non plus si ce recalcul applique le facteur, juste après « sans facteur ».

*Correctif* : dans AD-27, suspendre toute réestimation tant qu'une version `recovery` est épinglée sur un Plan *proposé* ou une `plan_revision` *ouverte*. Pour « Corriger » dans ce cas, écrire : « la version `recovery` passe *rejeté* ; une nouvelle version `recovery`, égale à la valeur saisie × facteur, est créée et épinglée à sa place, dans la même transaction ». Reporter cet effet dans la ligne « Corriger » de AD-21. Si Badr voulait la valeur saisie sans facteur ici aussi, l'écrire : c'est le seul point à lui faire confirmer.

### Moyens

**M-1 — `PROPOSAL_STALE` décrit deux réponses différentes (AD-4).** Pour une proposition déterministe, la première puce refuse dès qu'une Séance visée a changé ; la deuxième recalcule et n'échoue que si l'effet diffère. *Correctif* : réserver la première puce à `ai_edit`. Fixer dans la réponse un champ `replacement` (nouvelle version et `effect_digest`, ou nul) qui indique au front s'il faut confirmer ou refaire la demande.

**M-2 — Personne ne calcule le premier seuil pendant l'import (AD-6, AD-27).** AD-27 l'estime « à l'import », mais un lot ne lance pas `post_sync_reviews`, et les déclencheurs sont « seulement ceux-là ». La progression de l'import, répartie sur plusieurs tâches, n'a ni table propriétaire ni endpoint. *Correctif* : le lot qui rend `history_ready` vrai lance l'estimation d'amorçage. Ajouter `import_run` (progression, dernier lot, cause d'erreur) au tableau de AD-2, exposé par `GET /import`. La validation du Profil vérifie `history_ready` côté serveur.

**M-3 — `revision_signals` n'a pas de version de paramètres attribuée (AD-11, AD-30).** AD-11 répartit les usages entre version épinglée et version courante sans citer les signaux de révision ni la sortie du Mode Reprise. *Correctif* : utiliser la version courante pour les signaux et la version épinglée pour la sortie du mode. Enregistrer `parameter_set_id` sur `revision_episode`.

**M-4 — La sortie du Mode Reprise a deux propriétaires (AD-6, AD-20, AD-28).** AD-6 et AD-20 la placent dans `post_sync_reviews` ; AD-28 dit que `advance_calendar` sort du mode. *Correctif* : la garder dans `post_sync_reviews`, où les faits sont à jour pour la réestimation unique, et corriger AD-28.

**M-5 — Réviser un Plan déjà en Mode Reprise n'est pas défini (AD-28).** « Revoir le plan » est possible à tout moment. Si le constat des 14 jours est faux à la génération, rien ne dit si le Plan garde son mode et ses repères ; une implémentation peut perdre le plafond de 50 %. *Correctif* : « Une révision conserve le Mode Reprise et ses repères jusqu'à leur sortie normale ; seul un nouvel arrêt d'au moins 14 jours les remplace. »

**M-6 — `approx_pace` suppose cinq zones FC et des bornes finies (AD-8, AD-12).** La correspondance se fait par numéro, alors que les zones FC viennent des réglages d'intervals.icu, où leur nombre n'est pas garanti. De plus, `planned_distance` utilise la borne lente : une Z1 sans borne lente rend le volume incalculable. *Correctif* : refuser ou regrouper explicitement un réglage qui n'a pas cinq zones, avec un message dans `sync_status`, et exiger des bornes finies pour les cinq zones d'allure de AD-11.

**M-7 — Les records antérieurs à la profondeur des streams n'ont pas de source (AD-2, FR-1, FR-3).** Les meilleurs efforts viennent de streams limités à une profondeur paramétrée, alors que FR-1 importe « les records ». L'epic Profil peut afficher un « record » qui n'en est pas un. *Correctif* : soit ingérer les records d'intervals.icu comme fait d'affichage distinct, soit fixer que les records portent sur la période couverte et que l'écran l'affiche.

**M-8 — Un message de garde-fou peut révéler une Course masquée (AD-12, AD-23).** Les calculs internes comptent la Course en attente de Ressenti, et le message d'un `dry_run` cite la distance de référence. *Correctif* : si la référence est une Course masquée, le message nomme le garde-fou sans chiffre ; étendre le test d'intégration de AD-23 au `dry_run`.

### Bas

- **B-1 — Carte des capacités incomplète.** NFR-3 et NFR-5 sont dans `binds` mais absentes de la carte. Liens utiles manquants : FR-5 → AD-28, AD-30 ; FR-13 → AD-30 ; FR-12 → AD-18, AD-21 ; FR-14 et FR-16 → AD-23 ; FR-24 → AD-4, AD-8. En sens inverse, la carte cite AD-30 pour FR-17, que AD-30 ne lie pas.
- **B-2 — Liste fermée de AD-26.** `revision_signals` manque parmi les fonctions de décision. L'ajouter, sinon le test CI peut l'ignorer.
- **B-3 — Contexte de `check` à la confirmation.** AD-4 applique `before` = Plan courant à toutes les propositions ; AD-12 dit « absolu » pour une `plan_revision`. Renvoyer AD-4 à la matrice de AD-12.
- **B-4 — Glossaire.** `proposal` (« Proposition ») n'y figure pas, alors que c'est un terme central de l'API.
- **B-5 — Échec après « Revoir le plan ».** AD-30 ne dit pas si un échec de génération laisse la recommandation ouverte. Préciser que le tap vaut réponse et que la relance se fait à la demande.
- **B-6 — « Synchro préalable » inexacte (AD-24).** `advance_calendar` précède l'ingestion : le passage à *terminé* a donc lieu avant la lecture des nouvelles Courses. L'UX assume la conséquence (Bilan figé sans la dernière Course) ; corriger la phrase pour ne pas promettre le contraire.
- **B-7 — Source UX en retard.** `EXPERIENCE.md` fait encore expirer la reprise en fin de jour et n'a pas « Revoir le plan ». Le memlog le prévoit ; à reporter avant de découper les epics.

## Ce qui est solide

- L'épisode de révision (AD-30) empêche bien la fenêtre répétée et l'appel LLM non demandé.
- L'import par lots (AD-6) préserve la synchro du jour et reste compatible avec le verrou unique du lake.
- `effect_digest` garantit qu'un effet recalculé est montré avant d'être appliqué.
- `run_note`, les trois volets de `sync_status` et `failure_cause` sont repris de façon cohérente dans les AD, le tableau des entités, l'ERD et le glossaire.
