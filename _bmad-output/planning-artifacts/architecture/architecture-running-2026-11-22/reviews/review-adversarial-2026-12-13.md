---
type: review-adversarial
target: ../ARCHITECTURE-SPINE.md
date: 2026-12-13
scope: changements du 13/12 (AD-2, 4, 6, 8, 18, 21, 23, 27, 28, 30) et leurs interactions
---

# Revue adversariale (update du 13/12) : Architecture Spine « running »

## Verdict

Les décisions du 13/12 sont bien posées, mais la `plan_revision` et les propositions n'ont ni forme, ni cycle de vie complets : deux stories conformes à la lettre peuvent encore effacer un Ajustement de maladie, perdre le Mode Reprise ou rendre une proposition impossible à confirmer. **2 trous critiques, 7 élevés, 7 moyens, 3 faibles.**

## Méthode

Pour chaque trou : deux unités qui respectent chaque AD à la lettre, l'incompatibilité qui en résulte, et la plus petite règle qui la ferme. Les décisions du 13/12 du memlog ne sont pas rouvertes. La mention « interaction ancienne » signale un trou dont le texte fautif existait avant le 13/12. Un seul correctif (T5) touche un comportement que Badr doit voir : il est signalé.

Références de lecture : PRD FR-6 à FR-8, FR-24 ; EXPERIENCE.md (propositions, reprise, chiffres masqués).

---

## T1 : le contenu et les repères d'une `plan_revision` n'ont ni forme ni moment d'écriture (**Critique**)

**AD en jeu :** AD-4 (`payload`), AD-8, AD-11, AD-12, AD-21, AD-28.

- *Story « Générer une révision »* lit AD-28 : l'entrée en Mode Reprise est constatée « à la génération […] d'une `plan_revision`, et seulement là », et les repères sont figés « sur le Plan, à l'entrée ». Elle écrit `plan.recovery_mode` et les repères dès la génération.
- *Story « Accepter une révision »* lit AD-21 : « Mode Reprise entré » est un effet de l'acceptation. Elle attend les repères dans la proposition et les écrit à ce moment.

**Incompatibilité.**
- Avec la première, le Plan courant, qui « continue », change de garde-fous avant toute validation : son calendrier est tronqué à `recovery_started_on`. Refuser la révision le laisse en Mode Reprise.
- Avec la seconde, la revérification lit des repères que personne n'a fournis. AD-4 définit le `payload` comme « Séances visées, opérations », ce qui ne contient ni squelette, ni repères, ni seuil candidat, ni `parameter_set`. L'unicité `(plan_id, date)` de AD-9 empêche aussi de stocker les Séances de la révision dans `workout`.
- `recovery_started_on` n'est défini nulle part : date de génération, d'acceptation ou de première Séance.

**Règle (AD-4, forme d'une `proposal`) :**
> Le `payload` d'une `plan_revision` contient le squelette validé (AD-9), `plan_rationale`, la date de génération, `pace_threshold_id`, `parameter_set_id` et, s'il y a lieu, les repères du Mode Reprise. Rien n'est écrit dans `plan`, `workout` ou `step` avant l'acceptation.

**Règle (AD-28, Repères figés) :**
> Pour une `plan_revision`, les repères sont figés dans son `payload` à la génération et copiés sur le Plan à l'acceptation. `recovery_started_on` est la date de la première Course qui suit l'arrêt, ou à défaut celle de la première Séance générée.

---

## T2 : accepter une révision efface ce qui a changé depuis sa génération (**Critique**)

**AD en jeu :** AD-4 (première puce de Confirmation), AD-9, AD-21 (`acceptance_check`).

- *Story « Accepter une révision »* applique les trois motifs de `acceptance_check`, et eux seuls. La révision n'expire pas.
- *Story « Imprévu Malade »* confirme un Ajustement pendant que la révision attend : « le Plan courant continue ».

Séquence : révision générée lundi ; mardi, « Malade » annule les Séances de la semaine ; mercredi, Badr valide la révision, dont les Séances commencent jeudi. Aucun des trois motifs n'est vrai : une Séance annulée n'est pas une violation `always`.

**Incompatibilité.**
- « Séances à venir remplacées » supprime en silence l'Ajustement de maladie, ou l'allègement de surmenage protégé 7 jours par AD-12 (les Séances neuves ne portent pas `adjustment_id`).
- Une autre story applique à la lettre la première puce de AD-4 (« toute Séance visée doit encore être *à venir* […] sinon `PROPOSAL_STALE` ») : une seule Séance courue ou manquée entre-temps périme la révision, avec un autre code. Cela contredit « `plan_revision` n'expire pas ».
- Si la Séance du jour est *réalisée* le matin et que la révision en place une le même jour, l'acceptation viole l'unicité `(plan_id, date)` et finit en erreur 500.

**Règle (AD-21, quatrième et cinquième motifs) :**
> - depuis la génération d'une `plan_revision`, un Imprévu ou un Ajustement a été confirmé, ou une Séance à venir du Plan a été modifiée, déplacée ou annulée. Une nouvelle résolution d'allure et `advance_calendar` ne comptent pas ;
> - une Séance proposée tombe un jour où le Plan a déjà une Séance *réalisée*.

**Règle (AD-4, première puce) :** remplacer « toute Séance visée » par
> pour un `ai_edit`, toute Séance visée […]

(voir T3 pour les propositions déterministes).

---

## T3 : une proposition déterministe périmée ne peut plus jamais être confirmée (**Élevé**)

**AD en jeu :** AD-4 (Confirmation).

- *Story « confirm_proposal »* applique les deux puces dans l'ordre. Une Séance visée modifiée depuis `base_plan_version` donne `409`. Le recalcul part dans la réponse, et la transaction est annulée (« rien n'est appliqué »).
- *Story « Sheet Proposition »* affiche la nouvelle version et renvoie son `effect_digest`.

**Incompatibilité.** `base_plan_version` n'a pas bougé. La première puce renvoie donc `409` à chaque nouvelle confirmation, même avec la bonne empreinte. De plus, la première puce refuse un effet inchangé alors que la deuxième l'accepte.

**Règle (AD-4, deuxième puce) :**
> Pour une proposition déterministe, seule la comparaison des `effect_digest` décide : la règle de `base_plan_version` ne s'applique qu'à `ai_edit`. Une seule fonction du domaine calcule l'effet et son empreinte, pour l'affichage comme pour la confirmation. La réponse `409` n'écrit rien.

---

## T4 : une seule place pour l'*estimé*, deux usages qui s'évincent (**Élevé**)

**AD en jeu :** AD-21 (« au plus un Seuil d'allure *estimé* »), AD-27, AD-28.

- *Story « Réestimation »* crée un *estimé* `best_effort` ou `periodic`. « L'*estimé* précédent passe *rejeté* (`superseded`) ».
- *Story « Plan en Mode Reprise »* a épinglé un *estimé* `recovery` sur un Plan *proposé* ou une `plan_revision` qui n'expirent plus.

**Incompatibilités.**
- La synchro de 03:00 rejette le seuil `recovery` épinglé. À l'acceptation, « seuil épinglé confirmé s'il est *estimé* » ne fait rien : le Plan devient *actif* avec une version rejetée, et le seuil en vigueur reste celui d'avant l'arrêt.
- À l'inverse, générer une reprise rejette le seuil d'une proposition `pace_threshold` ouverte, qui reste affichée.
- Un Plan *proposé* et une `plan_revision`, tous deux en reprise, s'évincent aussi.
- « Corriger » : le tableau de AD-21 dit que l'*estimé* ouvert passe *rejeté*, AD-27 dit que la version `recovery` épinglée est « recalculée ». Une version est immuable. Une story rejette sans remplacer, l'autre modifie la ligne en place.
- Une proposition `pace_threshold` confirmée laisse la version `recovery` calculée sur l'ancien seuil ; seule la correction manuelle est prévue.

**Règle (AD-21, unicité) :**
> Au plus un *estimé* hors `recovery` par athlète, et au plus un *estimé* `recovery` par Plan *proposé* ou `plan_revision` qui l'épingle. Un *estimé* ne remplace qu'un *estimé* de la même portée.

**Règle (AD-27, Effet d'une confirmation ou d'une correction) :**
> Dans la même transaction, tout Plan *proposé* et toute `plan_revision` ouverte épinglent la nouvelle version en vigueur. S'ils sont en Mode Reprise, une nouvelle version `recovery` (nouvelle valeur × facteur) est créée et épinglée, et l'ancienne passe *rejeté*.

---

## T5 : une seule Course après l'arrêt fait disparaître le Mode Reprise (**Élevé**, effet visible à montrer à Badr)

**AD en jeu :** AD-21 (troisième motif), AD-28 (Entrée), PRD FR-24.

- *Story « Générer »* lit « au moins 14 jours sans Course » comme la durée entre la dernière Course et aujourd'hui.
- *Story « Mode Reprise »* le lit comme un arrêt d'au moins 14 jours qui vient de se terminer.

Séquence : 20 jours d'arrêt, reprise générée. Le lendemain, Badr court 4 km, puis valide.

**Incompatibilité.** Avec la première lecture, le constat a changé : `PLAN_STALE`. « Régénérer » ne constate plus d'arrêt et produit un Plan à plein volume, aux allures d'avant l'arrêt, exactement ce que AD-28 doit prévenir. Le plafond par sortie lit de nouveau les Courses d'avant l'arrêt. Avec la seconde, le Plan est accepté tel quel. Les deux stories partagent pourtant `acceptance_check`.

**Règle (AD-28, Entrée) :**
> Une seule fonction du domaine, `recent_break(as_of)`, fait ce constat pour la génération et pour `acceptance_check` : un arrêt d'au moins 14 jours est constaté s'il est en cours, ou si la première Course qui l'a suivi date de moins de 14 jours (même paramètre) et qu'aucun Mode Reprise n'a été accepté depuis.

Le signal `NO_RUN` de AD-30 et la fin de l'épisode, décidés le 13/12, ne changent pas. La durée de 14 jours après le retour est un défaut proposé, à confirmer par Badr.

---

## T6 : `proposal` n'a ni états, ni unicité, ni fermeture quand son Plan change (**Élevé**)

**AD en jeu :** AD-4 (Expiration, Transitions), AD-18, AD-21 (« seules les transitions ci-dessous existent »).

- *Story « Propositions »* modélise expiration et refus par une colonne `status`.
- *Story « Cycle de vie du Plan »* applique le tableau de AD-21, qui n'a aucune ligne Proposition : suspendre, arrêter ou terminer un Plan ne touche pas les propositions ouvertes.

**Incompatibilités.**
- Une `plan_revision` ouverte sur un Plan *actif* survit à « Blessé → suspendre ». L'accepter applique la ligne *suspendu* → *actif* : la pause pour douleur sérieuse est levée par une révision générée **avant** la blessure.
- Une `plan_revision` ou une `pace_threshold` reste ouverte sur un Plan *terminé* ou *annulé*, sans expiration.
- « Revoir le plan » touché deux fois crée deux `plan_revision`. « Remplacement » est cité par AD-4, mais aucune règle ne dit ce qui remplace quoi.
- Le refus est supprimé par une story et conservé par l'autre, alors que les épisodes en dépendent (T12, T15).

**Règle (AD-21, lignes à ajouter) :**
> | Proposition | — → *ouverte* | création | au plus une *ouverte* par `kind` et par athlète ; la précédente passe *remplacée* |
> | Proposition | *ouverte* → *confirmée*, *refusée* ou *expirée* | `confirm_proposal`, refus, fin du jour local (AD-4) | la ligne est conservée |
> | Proposition | *ouverte* → *caduque* | son Plan passe *suspendu*, *annulé* ou *terminé* | même transaction ; un seuil `recovery` épinglé passe *rejeté* ; une `pace_threshold` (`scope = athlete`) reste ouverte |

**Règle (AD-4, complément) :**
> Le résultat d'une génération de révision est abandonné si l'état du Plan a changé depuis la demande.

---

## T7 : le Plan se termine avant l'ingestion de sa dernière Course (**Élevé**, interaction ancienne)

**AD en jeu :** AD-6 (ordre 1 puis 2), AD-20, AD-21, AD-24 (Synchro préalable), AD-23.

- *Story « Cycle de vie »* suit AD-6 et AD-20 : `advance_calendar` tourne en tête et passe le Plan à *terminé* le lendemain de la dernière Séance.
- *Story « Bilan »* suit AD-24 : « la transition est toujours précédée d'une synchro », donc elle suppose les faits reçus.

Séquence : Épreuve le dimanche, app non ouverte ce jour-là. À 03:00 le lundi, l'étape 1 marque la Séance *manquée*, termine le Plan et fige le Bilan. L'étape 2 ingère ensuite la Course.

**Incompatibilité.** Le Bilan immuable compte l'Épreuve comme manquée et perd son record. *Manquée* → *réalisée* exige un Plan *actif* : l'erreur est définitive et passe dans la génération suivante. « Précédée d'une synchro (`advance_calendar` en tête de synchro) » se contredit.

**Règle (AD-20 et AD-6) :**
> `advance_calendar`, en tête de synchro, ne traite que l'expiration des propositions. Les passages à *manquée* puis à *terminé*, et le Bilan, ont lieu après le rattachement (étape 4) et avant `post_sync_reviews`. Si l'ingestion échoue, ils attendent la synchro suivante.

Ajuster de même AD-24 (« Synchro préalable ») et les déclencheurs `advance_calendar` de AD-21. Si l'on préfère garder un seul cas d'usage, `advance_calendar` se déplace en entier après l'étape 4 : l'expiration est déjà garantie par `confirm_proposal`.

---

## T8 : deux propriétaires pour la sortie du Mode Reprise (**Élevé**)

**AD en jeu :** AD-6 (étape 5, modifiée le 13/12), AD-20, AD-28 (Sortie).

- *Story « Mode Reprise »* suit AD-28 : « `advance_calendar` sort du mode […]. Le Seuil d'allure est alors réestimé une fois ».
- *Story « Revues »* suit AD-6 et AD-20 : la « sortie du Mode Reprise » est dans `post_sync_reviews`, après `dbt build`.

**Incompatibilité.** Si les deux existent, le premier sort du mode et réestime sur les faits de la veille ; le second ne voit plus de sortie, donc la seule estimation prévue manque les Courses du jour. Si chaque story compte sur l'autre, personne ne sort du mode.

**Règle (AD-28, Sortie) :** remplacer « `advance_calendar` sort du mode » par
> `post_sync_reviews`, et lui seul, sort du mode […], puis réestime le Seuil d'allure une fois dans la même exécution.

---

## T9 : l'avancement de l'import n'a pas de propriétaire (**Élevé**)

**AD en jeu :** AD-2 (Import initial, tableau des entités), AD-6, AD-15.

- *Story « Import par lots »* déduit le prochain lot de la date la plus ancienne présente dans `bronze`.
- *Story « Synchro »* déduit l'ingestion incrémentale de la date la plus récente présente dans `bronze`.
- *Story « Onboarding »* calcule `history_ready` depuis `gold` et suit la progression par `GET /jobs/:job_id`.

**Incompatibilités.**
- Un mois sans Course est indiscernable d'un mois non importé. `history_ready` reste faux pour un historique court ou troué, ou devient vrai trop tôt. « Le premier lot non terminé » n'est enregistré nulle part.
- Une synchro lancée avant la fin du premier lot n'a pas de borne : elle ingère tout l'historique sous un seul verrou, ce que les lots devaient éviter.
- Chaque lot est une tâche distincte : le `job_id` suivi par le front se termine après le premier, et la barre saute à 100 %.
- Quand un lot échoue, rien ne met le suivant en file.

**Règle (AD-2, Import initial ; entité `history_import` ajoutée au tableau, magasin `app`) :**
> `history_import` (`app`) enregistre les lots (période, statut, erreur). La liste des lots est fixée au départ, à partir de la première activité connue d'intervals.icu. `history_ready` et la progression se lisent sur ces lots, jamais sur `bronze` ou `gold`, par `GET /history-import`. Un lot est terminé quand son `dbt build` a réussi. La synchro n'ingère que ce qui est postérieur au début de l'import. Elle remet en file le premier lot non terminé si aucun n'est en attente.

---

## T10 : `approx_pace` lit un seuil différent de celui de la Séance (**Moyen**)

**AD en jeu :** AD-8, AD-12 (`planned_distance`), AD-24, AD-27.

- *Story « Détail Séance »* appelle `approx_pace` avec `plan.pace_threshold_id`, qui suit la version en vigueur.
- *Story « Nouvelle résolution »* ne touche que les Séances **postérieures à aujourd'hui** et « leurs seules références d'allure ».

**Incompatibilité.** Après une confirmation, la Séance du jour affiche ses fractions à l'ancien seuil et son « ≈ » au nouveau. Le volume prévu des semaines passées, donc le Bilan et la référence des +10 %, change rétroactivement à chaque nouveau seuil. Une story qui lit le snapshot du `step` obtient une autre distance pour la même Séance.

**Règle (AD-8, Allure approximative) :**
> `approx_pace` et `planned_distance` utilisent le seuil du `resolved_settings_snapshot` de la Séance. Une nouvelle résolution met à jour ce snapshot pour tous les Blocs des Séances concernées, ceux en FC compris, sans changer leur plage FC.

---

## T11 : que recalcule-t-on pour une proposition `pace_threshold` ? (**Moyen**)

**AD en jeu :** AD-4, AD-21, AD-27.

- *Story A* « recalcule » en relançant la régression : la valeur change, donc une nouvelle version *estimée* naît pendant la confirmation.
- *Story B* garde la version immuable et ne recalcule que les Séances touchées.

**Incompatibilité.** A crée un *estimé* hors des « seuls déclencheurs » de AD-27. B met la liste des Séances dans l'empreinte : chaque minuit en retire une, et une proposition sans expiration renvoie `PROPOSAL_STALE` dès le lendemain sans changement utile.

**Règle (AD-4) :**
> Pour `pace_threshold`, la valeur estimée n'est jamais recalculée à la confirmation. L'empreinte porte sur la version de seuil proposée et la version en vigueur, pas sur la liste des Séances.

---

## T12 : quand une recommandation de révision est-elle « répondue » ? (**Moyen**)

**AD en jeu :** AD-18, AD-21, AD-30.

- *Story « Recommandation »* marque l'épisode répondu au tap sur « Revoir le plan ».
- *Story « Génération »* ne le marque qu'à la création de la `plan_revision`, car trois tentatives peuvent échouer.
- *Story « Plan actuel »* appelle `request_plan_revision` depuis le bouton permanent, sans connaître l'épisode.

**Incompatibilité.** La fenêtre se rouvre pendant la génération, ou juste avant la révision qu'elle a demandée (elle précède `plan_revision` dans l'ordre de AD-18). Autre cas : après une panne, la recommandation est perdue sans que Badr ait refusé. Un nouvel épisode peut aussi s'ouvrir pendant qu'une révision attend.

**Règle (AD-30, Réponse unique) :**
> `request_plan_revision` enregistre la réponse *acceptée* sur l'épisode en cours, d'où que vienne la demande. Si la génération échoue, la réponse est effacée. La recommandation n'est jamais renvoyée tant qu'une génération de révision est en cours ou qu'une `plan_revision` est ouverte. Refuser la révision vaut réponse définitive pour l'épisode.

---

## T13 : un changement de seuil peut rendre le Plan périmé, malgré AD-21 (**Moyen**)

**AD en jeu :** AD-12, AD-21.

- *Story « Seuil »* s'appuie sur « un changement du Seuil d'allure ne rend pas le Plan périmé ».
- *Story « acceptance_check »* revérifie les garde-fous `always` en mètres, avec `planned_distance`, qui convertit les Blocs en durée par l'allure.

**Incompatibilité.** Un seuil plus rapide allonge la distance calculée d'une sortie longue en durée. À 110 % juste atteints, elle dépasse : `PLAN_STALE`, pour la seule raison que AD-21 exclut. C'est aussi contraire à AD-12 (« une nouvelle résolution n'est pas une hausse »).

**Règle (AD-21, Vérification d'acceptation) :**
> `acceptance_check` calcule `planned_distance` avec le seuil épinglé à la génération, conservé à côté du seuil courant.

---

## T14 : les chiffres masqués face au Bilan, à la CTL et aux messages (**Moyen**)

**AD en jeu :** AD-12 (messages), AD-23, AD-24, AD-30.

- *Story « Porte du Ressenti »* retire la Course des records, volumes et tendances affichés, au niveau des lectures.
- *Story « Bilan »* fige une ligne immuable qui compte toutes les Courses.
- *Story « Garde-fous »* renvoie `params` et `message` avec la plus longue Course réalisée.

**Incompatibilité.** Le Bilan affiché le lendemain de l'Épreuve révèle son chrono et son volume avant le Ressenti, ou doit être figé sans elle, donc faux pour toujours. La CTL et la charge viennent d'intervals.icu déjà agrégées : on ne peut pas en retirer une Course. Un refus de garde-fou cite la distance de la Course masquée. `figures_hidden` ne dit pas non plus quels champs restent.

**Règle (AD-23, Listes et agrégats) :**
> Sont toujours visibles : date, heure de départ et Séance rattachée. Le Bilan est figé avec toutes les Courses, mais répond `409 FEELING_REQUIRED` tant que l'une d'elles attend son Ressenti. Les séries agrégées par intervals.icu (charge, CTL, Form) s'arrêtent à la veille de la première Course en attente. Un message de garde-fou qui s'appuie sur une Course en attente ne donne pas son chiffre.

---

## T15 : qui ferme l'épisode de surmenage quand sa proposition expire ? (**Moyen**)

**AD en jeu :** AD-4 (Expiration), AD-18, AD-29.

- *Story « Expiration »* passe la proposition `overload` à *expirée* à minuit et ne touche pas l'épisode.
- *Story « Détecteur »* suit AD-29 : « un épisode ouvert empêche toute nouvelle proposition ». Aucun événement de fermeture n'est défini.

**Incompatibilité.** Une proposition laissée un soir bloque le détecteur pour toujours. Une story qui ferme l'épisode à l'expiration autorise au contraire une nouvelle proposition le lendemain.

**Règle (AD-29, Épisode) :**
> L'épisode se ferme quand sa proposition est confirmée, refusée ou expirée ; en observation seule, il se ferme quand `overload_decision` redevient faux. La règle du nouveau fait s'applique ensuite, par comparaison avec les faits enregistrés sur le dernier épisode, quel que soit son état.

---

## T16 : une demande à l'IA appliquée avec des allures jamais montrées (**Moyen**)

**AD en jeu :** AD-4 (`workout.revision`, `effect_digest`), AD-27.

- *Story « Nouvelle résolution »* n'incrémente pas `workout.revision` : seules des allures changent, pas l'intention.
- *Story « Demande à l'IA »* s'appuie sur `workout.revision` pour détecter une Séance modifiée. Elle n'a pas d'`effect_digest`.

**Incompatibilité.** Badr lit « 4 × 1 km à 4:10 », corrige son seuil, puis confirme la demande : elle s'applique à 4:02, sans nouvelle relecture. C'est la « version jamais montrée, appliquée en silence » que AD-4 veut prévenir. Si la première story incrémente, le comportement s'inverse.

**Règle (AD-4) :**
> `workout.revision` augmente à toute modification d'une Séance, nouvelle résolution comprise.

---

## Faibles

- **T17 — `check` relatif ou absolu pour une `plan_revision`.** La dernière puce de Confirmation (AD-4) impose `before` = Plan courant ; la matrice de AD-12 dit « oui, absolu ». Une violation déjà présente passe dans un cas et pas dans l'autre. **Règle (AD-4) :** « pour une `plan_revision`, `before` est vide : la vérification est absolue (AD-12) ».
- **T18 — Proposition expirée encore listée.** Entre minuit et la synchro, `GET /pending-actions` peut ouvrir une proposition que `confirm_proposal` refusera. **Règle (AD-18) :** « il ne renvoie jamais une proposition expirée au sens de `Clock` (AD-4), même avant `advance_calendar` ».
- **T19 — Revues avant la validation du Profil.** L'import pouvant durer plusieurs jours, la synchro de 03:00 peut créer un *estimé* et sa proposition avant l'amorçage. **Règle (AD-6) :** « `post_sync_reviews` ne fait rien tant que le Profil n'est pas validé ».

---

## Vérifié, sans trou

- **Verrou `lake` et priorité des lots** (AD-6) : un lot borné, puis la synchro prioritaire. L'ordre est déterminé.
- **`run_note`** (AD-2, AD-22) : un seul porteur, exclue de dbt et du LLM, hors de l'immuabilité du rattachement.
- **`failure_cause`** (AD-21) : deux valeurs fermées, celle de la dernière tentative fait foi.
- **Estimation après une correction manuelle** (AD-27) : la règle « couru après elle » est testable et sans double lecture.
- **« Arrêter » avec intervals.icu en panne** (AD-24) : un seul comportement possible.

## Synthèse

| Trou | Gravité | AD à modifier |
| --- | --- | --- |
| T1 Forme et repères d'une `plan_revision` | Critique | AD-4, AD-28 |
| T2 Révision acceptée sur un Plan qui a changé | Critique | AD-4, AD-21 |
| T3 Confirmation en boucle `409` | Élevé | AD-4 |
| T4 Éviction entre *estimés* | Élevé | AD-21, AD-27 |
| T5 Mode Reprise perdu après une Course | Élevé | AD-28 |
| T6 Cycle de vie de `proposal` | Élevé | AD-4, AD-21 |
| T7 Plan terminé avant l'ingestion | Élevé | AD-6, AD-20, AD-21, AD-24 |
| T8 Sortie du Mode Reprise | Élevé | AD-28 |
| T9 Avancement de l'import | Élevé | AD-2, AD-6 |
| T10 Seuil de `approx_pace` | Moyen | AD-8 |
| T11 Recalcul de `pace_threshold` | Moyen | AD-4 |
| T12 Réponse à la recommandation | Moyen | AD-30 |
| T13 Seuil et `acceptance_check` | Moyen | AD-21 |
| T14 Chiffres masqués, Bilan, CTL | Moyen | AD-23 |
| T15 Fermeture de l'épisode de surmenage | Moyen | AD-29 |
| T16 `workout.revision` | Moyen | AD-4 |
| T17 à T19 | Faible | AD-4, AD-18, AD-6 |
