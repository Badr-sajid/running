---
status: final
stepsCompleted:
  - step-01-validate-prerequisites
  - step-02-design-epics
  - step-03-create-stories
  - step-04-final-validation
inputDocuments:
  - _bmad-output/planning-artifacts/prds/prd-running-2026-11-20/prd.md
  - _bmad-output/planning-artifacts/prds/prd-running-2026-11-20/addendum.md
  - _bmad-output/planning-artifacts/architecture/architecture-running-2026-11-22/ARCHITECTURE-SPINE.md
  - _bmad-output/planning-artifacts/ux-designs/ux-running-2026-11-21/DESIGN.md
  - _bmad-output/planning-artifacts/ux-designs/ux-running-2026-11-21/EXPERIENCE.md
---

# running - Epic Breakdown

## Overview

Ce document décompose en epics et en stories les exigences du PRD, du contrat UX (`DESIGN.md` et `EXPERIENCE.md`) et du spine d'architecture de running.

Conventions :

- Les numéros FR et NFR sont ceux du PRD. Le vocabulaire est celui de son glossaire (§2).
- Les exigences ci-dessous sont condensées. En cas de doute, le document source prime ; pour l'interface, `DESIGN.md` et `EXPERIENCE.md` priment sur les maquettes.
- Les valeurs marquées « (paramètre) » vivent dans le `parameter_set` versionné (AD-11), jamais en dur dans une règle.
- Chaque story crée ou modifie seulement les tables et modèles de données dont elle a besoin.
- T1, T2 et T3 désignent les tranches de livraison du PRD §9.1 : Courir, La vraie vie, L'adaptation.

## Requirements Inventory

### Functional Requirements

**FR1 : Import initial.** Le système importe depuis intervals.icu l'historique des Courses, les records, la charge, la CTL, la FC au repos et la durée de sommeil.
- L'import va du plus récent au plus ancien et affiche sa progression. « Continuer » est possible dès que les 12 derniers mois, ou tout l'historique s'il est plus court, sont importés ; le reste arrive en arrière-plan sans être signalé comme une erreur.
- HealthFit n'est jamais lu directement. Du sommeil, seule la durée est lue.

**FR2 : Complément et validation du Profil.** La première ouverture demande seulement un prénom. L'utilisateur complète ensuite blessures actuelles et passées, disponibilités par jour, jour de la sortie longue et périodes d'indisponibilité, puis valide.
- Aucun Plan n'est généré avant une première validation.
- La validation affiche le Seuil d'allure estimé (16 semaines, sinon 12 mois), à confirmer ou corriger ; à défaut d'estimation, la saisie est obligatoire. Une valeur hors de la plage plausible (paramètre) est refusée.
- Records, FC et sommeil importés sont en lecture seule.
- Les zones de FC sont vérifiées dès l'import : cinq, ou plus et alors regroupées en cinq ; sinon, l'application le dit aussitôt.
- Le Profil reste modifiable. Un changement de disponibilités, de sortie longue ou d'indisponibilité vaut à la prochaine révision du Plan, et l'application le dit.

**FR3 : Profil vivant.** Le Profil intègre automatiquement chaque Course, son Ressenti et chaque Bilan de fin de Plan.
- Il est consultable : records, CTL, FC au repos, durée de sommeil, Seuil d'allure daté, et leurs tendances. Une tendance est une ligne de texte (valeur actuelle et écart sur 28 jours), sans graphe.
- Le modèle de données réserve un emplacement nutrition, vide en v1.

**FR4 : Saisie de l'Objectif.** L'utilisateur saisit un Objectif principal (chrono sur une distance, à la date d'une Épreuve ou à une date cible), des Objectifs secondaires en texte libre et un nombre de Séances par semaine : une cible que chaque semaine tient, une de moins au plus pour une semaine courte, allégée, d'affûtage ou de l'Épreuve (décision de Badr, 2026-12-31).
- Le Plan va d'aujourd'hui à la date de l'Objectif. Une date à moins de 4 semaines est refusée à la saisie.
- Disponibilités et jour de la sortie longue viennent du Profil ; les modifier dans ce formulaire modifie le Profil.
- Si le chrono visé s'écarte de l'équivalence de performance des 6 derniers mois, un avertissement non bloquant donne le chrono réaliste et rappelle les limites de la méthode. L'utilisateur peut garder son chrono.
- Les Objectifs secondaires sont transmis à la génération et cités dans la raison du Plan quand ils l'influencent.

**FR5 : Génération du Plan.** Le système génère un Plan à partir du Profil, du dernier Bilan et de l'Objectif.
- **Méthode** choisie par une règle déterministe : Daniels par défaut, polarisé au-delà d'un volume hebdomadaire (70 km, paramètre). Sa raison en une ligne dit honnêtement que les études montrent peu d'écart entre Méthodes.
- **Sécurité physique** : aucune Séance à plus de 115 % (paramètre, 110 % avant la validation de la story 3.3) de la plus longue des 30 jours précédents (Courses réalisées et Séances à venir) ; une semaine allégée toutes les 3 ou 4 semaines ; bande d'intensités de la Méthode, semaine par semaine, hors affûtage ; affûtage final si l'Objectif vise une Épreuve (2 semaines, 3 pour un marathon, paramètre).
- **Secondaire** : volume hebdomadaire à +10 % au plus de la dernière semaine non allégée (depuis la reprise en Mode Reprise).
- **Préférences** : disponibilités, jour de la sortie longue, indisponibilités et nombre maximal de Séances respectés.
- **Blessures** : transmises au LLM, qui justifie chaque Séance concernée ; aucun garde-fou vérifié par le code en v1.
- **Épreuve** : Séance posée par l'application, jamais par le LLM. Elle est exemptée du plafond par sortie, du volume hebdomadaire, de la bande d'intensités, du volume d'affûtage et des jours disponibles. Elle ne sert jamais de référence ensuite, ne se déplace pas et ne se modifie pas. Une « date cible » ne crée ni Séance spéciale ni exemption.
- Les garde-fous à minimum ne sont vérifiés qu'à la génération.
- Un Plan qui viole un garde-fou n'est jamais présenté : 3 tentatives au plus, puis un échec explicite nomme le garde-fou, propose de modifier l'Objectif et ne publie rien.
- La progression semaine par semaine est lisible avant l'acceptation.

**FR6 : Relecture.** L'utilisateur accepte le Plan entier, ou le refuse avec une Consigne qui déclenche une régénération (mêmes garde-fous, même limite de tentatives).
- Un Plan proposé peut rester en attente ou être abandonné sans Consigne, sans effet sur un Plan actif ou suspendu.
- À l'acceptation, l'application revérifie : Séance passée, garde-fou de sécurité non respecté ou constat d'arrêt changé ; pour un Plan révisé, aussi tout Imprévu, Ajustement ou modification survenu depuis. Si le Plan n'est plus à jour, il n'est pas activé et une régénération est proposée, jamais lancée d'office.
- Demander une révision alors qu'une autre attend rouvre celle-ci, sans appel au LLM.
- Sans arrêt de 14 jours, une révision à moins de 4 semaines de l'Objectif reste possible : plafonds et affûtage raccourci sont vérifiés, pas la semaine allégée ni la bande d'intensités.

**FR7 : Cycle de vie du Plan.**
- Accepter un Plan, après revérification, le rend *actif* et le publie.
- Un nouvel Objectif est possible pendant un Plan actif ou suspendu. Accepter le nouveau Plan, après confirmation, *annule* l'ancien et retire ses Séances à venir d'intervals.icu.
- Un Plan devient *terminé* le lendemain de sa dernière Séance. Si c'est une Épreuve sans Course, il l'attend 3 jours au plus (paramètre) et l'accueil le dit ; accepter un nouveau Plan pendant cette attente *termine* l'ancien.
- « Arrêter le plan », après confirmation, *annule* un Plan actif ou suspendu et retire ses Séances à venir, même si intervals.icu est indisponible.
- Un Plan suspendu dont la date d'Objectif est dépassée passe *annulé*, avec son Bilan, et l'accueil le dit.

**FR8 : Bilan de fin de Plan.** À la fin ou à l'annulation, le système calcule un Bilan déterministe : volume réalisé et prévu, Conformité moyenne, Séances manquées, évolution de la CTL (descriptive) et des records, répartition des Ressentis, chrono visé et réalisé.
- Il est figé une seule fois, quand le Plan est *terminé* ou *annulé* et que toutes ses Courses ont leur Ressenti. Il est consultable et lu par la génération suivante.
- Chrono réalisé : durée de la Course rattachée pour une Épreuve ; pour une date cible, meilleur effort sur la distance pendant le Plan, sinon « pas de chrono ».
- Le volume prévu s'arrête à la date d'arrêt et exclut les Séances annulées, comptées à part avec leur raison. Les Séances remplacées par une révision ne comptent pas ; les Courses libres sont sur une ligne à part ; une Séance déplacée n'est pas manquée.

**FR9 : Publication du Plan.** Le système publie chaque Séance avec ses Blocs et ses cibles dans le calendrier intervals.icu.
- Une seule cible par Bloc : allure pour fractionné, tempo, seuil et allure de course ; FC pour tous les autres.
- L'allure de course vaut chrono visé ÷ distance, ou chrono réaliste si l'alerte de FR4 est active, et le Plan proposé le dit. Un changement du Seuil d'allure ne la modifie pas.
- Republier ne crée aucun doublon. Une Séance relue depuis intervals.icu est identique à celle du Plan (Blocs, durées, cibles).

**FR10 : État de la synchro.** L'utilisateur voit la dernière Séance publiée, la dernière Course reçue, un statut ✅ / ⚠️ pour chacun des trois volets (publication, réception des Courses, sauvegarde) et « Resynchroniser ». Un échec affiche sa cause, sans perte du Plan.

**FR11 : Détection et rattachement des Courses.** Les nouvelles Courses sont détectées à l'ouverture et sur rafraîchissement manuel, sans notification, puis rattachées aux Séances.
- Rattachement à la Séance du même jour. S'il y a plusieurs Courses, la plus longue est rattachée tant qu'aucun Ressenti n'est posé ; les autres sont non planifiées.
- Course de moins de la moitié de la distance prévue (paramètre) : l'application demande au lieu de rattacher d'office.
- Course de la veille ou du lendemain d'une Séance non réalisée : rattachement proposé, confirmé d'un tap, avec une seule question et priorité à la Séance de la veille. La date de référence est la date actuelle de la Séance. L'Épreuve ne se rattache que le jour même.
- Une activité n'est jamais comptée deux fois. Sans Course, la Séance du jour est « en attente de la course ».

**FR12 : Saisie du Ressenti.** Toute Course courue après la première validation du Profil, planifiée ou non, demande un Ressenti (3 emojis, un tap) avant tout chiffre. L'historique importé n'en demande pas.
- D'ici là, ses chiffres sont masqués partout, Bilan compris, et les records, volumes et tendances affichés l'ignorent.
- La saisie est obligatoire et définitive. Plusieurs Courses en attente sont traitées dans l'ordre chronologique. « Empêchement » reste accessible depuis le Plan actuel.

**FR13 : Conformité bloc par bloc.** Le système compare chaque Bloc prévu au réalisé : verdict d'une ligne par Bloc et note globale.
- Allure : moyenne en GAP d'intervals.icu dans la plage élargie de ±5 s/km ; sans GAP, allure brute, et l'application le dit.
- FC : au moins 80 % de la durée dans la zone. Bloc de plus de 60 min : jugé sur ses deux premiers tiers, dérive affichée à titre indicatif. Bloc de moins de 5 min : affiché, non jugé, hors de la note.
- Note : pourcentage de Blocs jugés qui sont respectés. Séance « respectée » à partir de 80 %.
- Épreuve : pas de Conformité, chrono visé comparé au chrono réalisé.
- La température est enregistrée et affichée comme contexte.
- Nombre de laps différent du nombre de Blocs, ou Course non planifiée : Feedback global sans verdict par Bloc, et l'application le dit. Les tolérances sont des paramètres.

**FR14 : Feedback en deux couches.** « Mon avis (IA) » et « Tes données » sont visuellement séparés.
- « Mon avis (IA) » couvre la Séance, son rôle dans le Plan et l'Objectif, avec exactement 1 point fort, 1 point à améliorer et 1 conséquence. Si la Séance n'est pas respectée, il dit ce qui a manqué et comment faire mieux.
- « Tes données » montre 1 chiffre principal et 2 secondaires, choisis par règle déterministe selon le type de Séance. La FC à allure comparable et le découplage sont éligibles comme tendances.
- Un nombre absent des données calculées fait rejeter le texte ; 3 tentatives au plus, puis « avis indisponible ». Une panne donne « erreur d'analyse ».
- Dans les deux cas : « Relancer » (2 fois au plus, Plan actif seulement) ou « Arrêter l'analyse ».
- Aucun compliment sans chiffre. Un graphe par Course, deux pour une sortie longue. « Mes notes » est libre, porté par la Course et jamais envoyé à l'IA.

**FR15 : Lecture de l'état du jour.** Chaque Course rattachée est qualifiée selon les 6 cases de la Matrice respect × ressenti, et la lecture est transmise au Feedback comme un fait.

**FR16 : Seuil de surmenage.** Le système propose un Ajustement quand 3 Courses 🥵 d'affilée (non planifiées comprises) concordent avec au moins un signal objectif : FC au repos au-dessus, ou durée de sommeil au-dessous de la Ligne de base, en moyenne sur 7 jours.
- Un signal : −20 % ; deux signaux : −40 %. Durée 7 jours, tout en endurance (paramètres).
- Un signal dont la Ligne de base a moins de 28 jours n'est pas utilisé, et l'application le dit.
- Le « pourquoi » cite l'écart mesuré, jamais le seuil comme un fait établi.
- Calibrage par rétro-analyse de l'historique : détecter au moins la majorité des épisodes datés par Badr, sans fausse alerte. Sinon, le détecteur reste en observation seule.

**FR17 : Déclarer un Imprévu.** En deux taps (« Empêchement », puis le type), une question au plus, puis une confirmation.
- *Dernière minute* : annuler ou déplacer la Séance.
- *Malade* : « Oui » (fièvre ou symptômes sous le cou) annule de J0 à J4, reprend à J5 par paliers d'au moins 48 h et revient à la normale à J10 ; « Non » raccourcit la Séance du jour d'un tiers en footing, ou l'annule, puis endurance jusqu'à J5. Les signaux d'alarme sont affichés dans les deux cas.
- *Blessé* : douleur sérieuse, Plan suspendu et conseil de consulter ; douleur légère, −30 % sans intensité pendant 7 jours ; « Autre », suspendre ou annuler le Plan.
- Un Plan suspendu n'est réactivé que par « Reprendre », qui régénère le Plan et le soumet à acceptation.
- Chaque Imprévu affiche sa date de fin, sauf une blessure sérieuse, qui finit à l'acceptation d'une reprise ou d'un nouveau Plan. Toute génération tient compte des Imprévus en cours.
- Les messages ne posent aucun diagnostic.

**FR18 : Séance manquée.** Une Séance passée, sans Course ni Imprévu, devient *manquée* le lendemain. Le Plan ne bouge pas de lui-même.
- **Plafond dépassé** : si une Séance des 7 prochains jours dépasse le plafond par sortie, l'application propose une seule réduction, qui recalcule toutes les Séances suivantes. Un refus est définitif et laisse un ⚠️ avec l'écart. L'Épreuve n'est jamais réduite.
- **Révision recommandée** : 14 jours sans Course, ou au moins la moitié des Séances manquées sur 14 jours (3 prévues au minimum), ou 3 Séances non respectées d'affilée (paramètres). La recommandation ne change rien au Plan ; la fermer est définitif pour l'épisode en cours.
- « Revoir le plan » reste disponible à tout moment sur un Plan actif.

**FR19 : Ajustement confirmé.** Tout Ajustement est proposé avec son « pourquoi » en une ligne, ne s'applique qu'après confirmation, puis le Plan est republié.
- Annuler, déplacer, alléger ou transformer en footing est déterministe, sans LLM. Reprendre, revoir ou régénérer passe par la génération.
- Une régénération ne conserve pas les modifications antérieures de l'utilisateur, et le « pourquoi » le dit.
- Tout Plan modifié repasse par les garde-fous. Si une réduction fait dépasser le plafond plus loin, la même proposition réduit aussi ces Séances.
- Refuser laisse le Plan inchangé. « Décider plus tard » : la proposition ne se rouvre pas seule. Imprévu et demande à l'IA expirent à la fin du jour ; les autres n'expirent pas et sont revérifiées à la confirmation.

**FR20 : Séance du jour.** L'accueil affiche une carte unique « Séance du jour » (but, durée, état) et un accès au Plan, aux Feedbacks récents et à l'état de la synchro. Sans Plan actif, il propose de définir un Objectif. Il signale une proposition en attente ou un Plan proposé à relire.

**FR21 : Détail d'une Séance.** Pour toute Séance : but en une ligne, sensations attendues, liste des Blocs avec durée ou distance et cible. La durée prévue est calculée par le code.

**FR22 : Modification du Plan par l'utilisateur.** Sur un Plan actif, une Séance à venir sans Course rattachée peut être déplacée, modifiée à la main ou modifiée par une demande à l'IA. L'Épreuve est verrouillée.
- *Déplacer* : jour postérieur à aujourd'hui, antérieur à l'Objectif et libre, éventuellement dans une autre semaine.
- *Modifier à la main* : distance, type, intensité choisie dans une liste nommée. Changer le type reconstruit les Blocs par un modèle déterministe.
- *Demander à l'IA* : une phrase, une semaine au plus. Plusieurs semaines, ajout ou suppression de Séance, changement d'Objectif et demande ambiguë ont chacun un texte propre, sans effet et sans compter comme une tentative. Après 3 échecs, l'application nomme le garde-fou et propose la modification à la main.
- *Vérification* sur toutes les Séances restantes : une hausse de risque qui franchit un plafond de sécurité est refusée ; une réduction ne l'est jamais ; un dépassement du volume hebdomadaire est enregistré avec avertissement ; les préférences du Profil sont contournables ponctuellement.
- Pendant 7 jours après un Ajustement de surmenage, toute hausse d'une Séance allégée est refusée.
- Toute modification est republiée ; si la republication échoue, elle est conservée et la synchro affiche ⚠️.
- Une proposition en attente est revérifiée à la confirmation ; si elle change, la nouvelle version est montrée avant d'être appliquée. Les modifications sont comptées à part des Ajustements.

**FR23 : Maintien du Seuil d'allure.** Le système réestime le Seuil d'allure à la hausse comme à la baisse, sur les meilleurs efforts des 16 dernières semaines : dès qu'une Course améliore l'un d'eux, et toutes les 4 à 6 semaines (paramètre).
- Un changement est un Ajustement proposé, appliqué après confirmation aux Séances à partir du lendemain, puis republié. Après un refus, une nouvelle proposition attend un nouveau meilleur effort ou la revue suivante.
- Le seuil en vigueur est le dernier confirmé ; il sert aux cibles et à l'analyse. Il n'est ni lu ni écrit dans intervals.icu ; les cibles sont publiées en allures absolues.
- L'utilisateur peut le corriger à tout moment, avec effet à partir du lendemain.
- En Mode Reprise, il est réduit par le facteur de désentraînement, puis réestimé sur les seules Courses de la reprise ; la revue périodique est suspendue.
- Chaque changement est visible dans le Profil avec sa date et sa raison.

**FR24 : Mode Reprise.** Après au moins 14 jours sans Course, le Plan généré ou repris passe en Mode Reprise ; une Course isolée ne le supprime pas. La reprise est toujours régénérée, relue et acceptée.
- Allures réduites par le facteur de désentraînement, jamais le volume. Première semaine à 50 % au plus de la dernière semaine normale. Première Séance au plus égale à la plus longue de cette semaine.
- Plafond par sortie calculé sur les seules Courses et Séances depuis la reprise. Aucun Bloc à allure de course avant la fin estimée du mode, hors Épreuve.
- Fin quand la fenêtre de 30 jours ne contient plus de Course d'avant l'arrêt, et au plus tôt 14 jours après la reprise.
- À moins de 4 semaines de l'Objectif après un tel arrêt, aucune génération vers cette date : « Nouvel objectif » ou « Arrêter le plan ».

### NonFunctional Requirements

NFR1 : **Plateforme.** Application web mobile-first, utilisée sur iPhone en PWA. Développement sur Mac ; usage réel sur un serveur loué et privé dès le premier Plan couru. Pas d'app iOS native.

NFR2 : **Confidentialité.** Les données ne vont qu'à intervals.icu, au fournisseur du LLM et à l'hébergeur accepté. Rien n'est exposé sur Internet, aucune clé côté client, sauvegardes chiffrées avant envoi, aucune donnée de l'utilisateur dans le dépôt ni la CI.

NFR3 : **Exactitude.** Tout chiffre affiché est recalculable de façon déterministe à partir des données d'intervals.icu.

NFR4 : **Coût.** Moins de 10 € par mois d'appels IA (environ 1 Plan, 15 Feedbacks, 5 demandes à l'IA). Le coût réel est mesuré et consultable.

NFR5 : **Explicabilité.** Chaque décision de l'application (Méthode, Plan, Ajustement) a sa raison en une ligne.

NFR6 : **Porte ouverte au partage.** Mono-utilisateur, sans compte ni authentification, mais données rattachées à un athlète et aucun identifiant figé dans le code.

NFR7 : **Dépendances.** Quotas d'API respectés et erreurs visibles dans l'état de la synchro. HealthFit est la seule source des Courses et le transport vers la montre ; devoir l'ouvrir est accepté. Pas de Strava.

NFR8 : **Solidité.** Aucune version instable en usage. Aucune story terminée sans tests, aucun appel intervals.icu sans test de contrat, aller-retour du Plan vérifié, aucun chiffre du Feedback sans test qui le recalcule.

NFR9 : **Temps de réponse.** Première tentative : Feedback en moins de 30 s, Plan en moins de 2 min, avec attente visible. Tentatives comprises : 90 s et 5 min au plus, puis échec affiché. Ouverture jusqu'à la question du Ressenti, Course déjà dans intervals.icu : 30 s (à recaler après mesure).

NFR10 : **Hiérarchie des données.** Seules l'allure GPS, la FC en effort stable, la FC au repos et la durée de sommeil fondent une décision. Puissance, VO2max, VFC, dynamique de foulée, stades et scores de sommeil ne fondent jamais une cible, un signal ni un verdict. La CTL reste descriptive.

### Additional Requirements

**Démarrage et ordre de livraison**

- AR1 : **Aucun starter template n'est imposé.** L'architecture fixe une arborescence à créer : `backend/` (domain, application, adapters, api, worker, tools, migrations, tests), `data/dbt/`, `frontend/`, `deploy/`. Dépôt unique, `uv` et `pnpm`, versions minimales du tableau Stack. La story 1.1 pose ce socle.
- AR2 : Les epics suivent les trois tranches de valeur (PRD §9.1), jamais les couches techniques. Le squelette vertical vient d'abord : un Plan de 4 semaines vers une « date cible », publié, couru et commenté de bout en bout.
- AR3 : **Porte de la tranche 1** : une Séance à allures absolues arrivée sur la montre, et sa Course relue. Aucune autre story ne démarre avant.
- AR4 : Tant que T2 n'est pas livrée, une génération demandée après 14 jours sans Course est refusée avec une explication. La Séance « Épreuve » est livrée avant le premier Plan qui en vise une.
- AR45 : **Surmenage (validé par Badr à l'étape 1)** : aucun détecteur avant T3, conformément au PRD §9.1 ; il démarre alors en observation seule. La condition de AR43 sur le surmenage est donc sans objet en T1.
- AR46 : **Annuler une Séance en T1 (validé par Badr à l'étape 1)** : confirmation simple, puis republication, sans le mécanisme de propositions de FR19. Si l'annulation fait dépasser le plafond plus loin, seul le ⚠️ s'affiche.

**Décisions de la table ronde sur les epics (13/12, validées par Badr)**

- AR47 : **Compte réel dès l'epic 2** : l'application importe l'historique du vrai compte intervals.icu depuis le VPS, en lecture seule. AD-19 l'autorise depuis le 14/12.
- AR48 : **Jugement du Plan en fin d'epic 3** : un Plan généré vers une date cible est comparé à un ancien plan de Badr, sur une grille fixée avant la lecture. S'il n'est pas jugé crédible, la génération est corrigée avant l'epic 4. Le test SM-5 complet attend l'Épreuve (epic 5).
- AR49 : **Feedback rejoué dans l'epic 4** : une dizaine de Courses passées structurées, dont le prévu est ressaisi, sont analysées sur le VPS et les avis notés par Badr. Aucune donnée réelle n'entre dans le dépôt.
- AR50 : **Plan *terminé* dès l'epic 4** : la transition est livrée avant le premier Plan couru ; le Bilan arrive avec l'epic 5.
- AR51 : **Vraie validation du Profil au lancement du premier Plan**, en fin d'epic 4, pour ne pas accumuler de Ressentis obligatoires. Les essais précédents utilisent une validation d'essai, dont l'état est effacé avant le lancement ; l'historique importé est conservé.
- AR52 : **Pause après le premier Plan couru** : Badr répond par écrit à trois questions (ce qui a servi, agacé, manqué), puis les epics 6 à 8 sont revus avant leur développement.

**Décisions de l'élicitation sur les epics (13/12, validées par Badr)**

- AR53 : **Correction du Seuil d'allure sur un Plan actif** (nouvelle résolution des Séances à partir du lendemain et republication) : livrée dans l'epic 3.
- AR54 : **Refus de génération après 14 jours sans Course** (AR4) : livré dans l'epic 3, remplacé par le Mode Reprise à l'epic 7. Le message donne la condition de déblocage : 14 jours après la première Course de reprise.
- AR55 : **Pas d'accès au Bilan avant l'epic 5** : d'ici là, les cartes « Plan arrêté » et « Plan terminé » proposent seulement « Définir un objectif ». L'epic 5 calcule aussi le Bilan des Plans déjà clos.
- AR56 : **« Dernier feedback » et progression de la semaine** (FR20) : livrés dans l'epic 4.
- AR57 : **Sauvegarde et son volet de synchro** (FR10) : construits et restaurés avec succès dans l'epic 4, avant le lancement.
- AR58 : **Réestimation unique à la sortie du Mode Reprise** (AD-28) : livrée dans l'epic 7, avec la proposition associée. L'epic 8 ajoute les déclencheurs automatiques.
- AR59 : **Publication désactivée sur le VPS jusqu'au lancement**, hors Séance de test de l'epic 1, car un athlète n'a qu'un seul compte intervals.icu. Les essais de publication se font depuis le Mac, sur le compte de test.
- AR60 : **Procédure de lancement en fin d'epic 4** : effacer l'état d'essai, relancer l'estimation du Seuil d'allure (elle ne repart pas seule, l'import étant déjà fini), valider le Profil, puis activer la publication.
- AR61 : **Règle d'usage affichée au lancement**, tant que les epics 6 et 7 ne sont pas livrés : malade, annuler les Séances ; blessé, arrêter le Plan. Depuis, elle renvoie vers « Empêchement ».
- AR62 : **Condition de la pause (précise AR52)** : après environ 3 semaines d'usage du premier Plan (jalon 1 du PRD §10), 2 semaines courues au moins ; s'il s'arrête avant, un autre Plan est d'abord lancé. Le Plan continue pendant la pause. Modifiée le 01/01/2027.
- AR63 : **Limite du jugement du Plan (précise AR48)** : après 3 corrections sans Plan jugé crédible, l'approche de génération est revue avec Badr.
- AR64 : **Lancement sans attendre avril 2027** : le semi-marathon de fin avril remplace le marathon, et le premier Plan de l'application le prépare dès janvier (PRD §21). Modifiée le 01/01/2027.
- AR65 : **Epic 4 ordonné en deux temps** : d'abord les stories indispensables au lancement, puis celles de confort (graphes, tendances), livrables après.
- AR66 : **Rejeu dans l'ordre chronologique (précise AR49)** : Badr note aussi la répétition d'un avis à l'autre.
- AR67 : **Suivi de SM-2 pendant le premier Plan** : chaque recours à une IA externe ou à Strava est noté, puis examiné pendant la pause (AR52).
- AR68 : **Migration DuckDB 2.0 et DuckLake 1.1** : décidée au plus tard fin février 2027, car DuckDB 1.5 n'est plus maintenu après mars 2027. Elle est faite si dbt-duckdb est compatible ; sinon, elle est reportée avec sa raison et une nouvelle date, puis réexaminée avant le lancement. Elle est irréversible et suit toujours une sauvegarde vérifiée.
- AR69 : **Séance de test unique, republiée pour trois cas (OQ-4, epic 1)** : seuil d'allure d'intervals.icu renseigné, vide, puis périmé. Badr change ce seuil à la main, un jour sans séance prévue à la montre, puis remet sa valeur d'origine. La Séance est ensuite supprimée. Précise AR42.
- AR70 : **Essai de génération avant tout écran (début de l'epic 3)** : un script, un profil synthétique et les vrais garde-fous mesurent le taux de réussite en 3 tentatives, la durée et le coût.
- AR71 : **OQ-2 mesuré sur le VPS (epic 1)**, pas seulement sur le Mac, dont la durée d'une synchro.
- AR72 : **Inventaire des Courses structurées pendant OQ-5 (epic 1)** : nombre et correspondance entre laps et Blocs. S'il en manque pour le rejeu (AR49), les Séances courues du premier Plan complètent.

**Décisions du contrôle de préparation (14/12, validées par Badr)**

- AR73 : **Effacement de l'état d'essai livré en story 4.1 (précise AR51 et AR60)** : il est lancé sur le VPS avant le déploiement de la story 4.2, pour ne pas demander un Ressenti pour chaque Course courue depuis la validation d'essai. La story 4.16 le réutilise.
- AR74 : **Historique synthétique sur le Mac (précise AR59)** : les essais de génération et de publication s'appuient sur des Courses synthétiques récentes, chargées en local. Rien d'autre que les Séances n'est écrit dans le compte de test.

**Vérifications préalables (spikes)**

- AR5 : **OQ-1**, début T1 : upsert et suppression par `external_id` avec une clé API, sur le compte de test ; ajuster AD-5 selon le résultat.
- AR6 : **OQ-2**, début T1 : DuckLake et dbt-duckdb sur DuckDB 1.5.6 (arm64, Python 3.14), durée de démarrage de `dbt build`.
- AR7 : **OQ-4**, début T1 : nombre de zones FC du compte réel, stream GAP, température, source de la charge, arrivée sur la montre de cibles en allures absolues.
- AR8 : **OQ-5**, début T1 : contenu du FIT HealthFit (fréquence de la FC, laps, altitude), avant les stories Feedback.
- AR9 : **OQ-7**, début T1 : choix du générateur du client TypeScript.
- AR10 : **OQ-6**, avant T3 : arrivée de la durée de sommeil dans le wellness d'intervals.icu.
- AR11 : **H10**, avant la story du constructeur de Blocs : tables des pourcentages de zones et d'allures Daniels validées par Badr sur des exemples en min/km. Les bandes de Méthode sont éprouvées sur 2 ou 3 anciens plans avant la story de génération.

**Structure et données**

- AR12 : Architecture hexagonale, sens des dépendances vérifié en CI par import-linter ; aucun SDK tiers hors de `adapters/` et `worker/` (AD-1).
- AR13 : Deux magasins : Postgres `app` pour l'état, DuckLake (`bronze`, `silver`, `gold` par dbt) pour les faits, avec trois rôles Postgres distincts (AD-2).
- AR14 : Import par lots suivis dans `history_import`, du plus récent au plus ancien, repris au premier lot non terminé ; `history_ready` autorise « Continuer » (AD-2, AD-6).
- AR15 : Un seul propriétaire par calcul : règles dans le domaine, faits bruts sans paramètre métier dans dbt. La GAP n'est jamais recalculée, et une série ne mélange jamais GAP et allure brute (AD-3).
- AR16 : `parameter_set` versionné, immuable et propre à l'athlète ; version épinglée par le Plan et version courante ont des usages distincts (AD-11).
- AR17 : `athlete_id` sur toute table de données d'athlète ; identifiants externes lus par le port `Credentials` (AD-16).
- AR18 : Dates locales dans le fuseau de l'athlète, port `Clock` comme seule source du temps, vérifié en CI (AD-14, AD-20).
- AR19 : Ingestion idempotente, activités supprimées marquées `source_deleted`, limiteur local d'environ 8 requêtes/s et backoff sur 429 et 5xx (AD-15).
- AR20 : Hiérarchie des données imposée par le code : signaux exclus jamais extraits de `bronze`, un usage `decision` ou `descriptive` par modèle `gold`, contrôle en CI (AD-26).

**Règles d'état et traitements**

- AR21 : Toute modification d'état passe par un cas d'usage, sous transaction et verrou du Plan. Les propositions portent une intention en références et se confirment par `confirm_proposal`, avec `effect_digest`, `PROPOSAL_STALE` et `PROPOSAL_EXPIRED` (AD-4).
- AR22 : Machines à états normatives et index d'unicité de AD-21 ; `acceptance_check` commun au Plan proposé et à la révision (`PLAN_STALE`, `GOAL_TOO_CLOSE`).
- AR23 : Publication par outbox transactionnelle, seule écriture vers intervals.icu ; `external_id` stable par Séance (AD-5).
- AR24 : Tâches longues sur Procrastinate, files `lake` (concurrence 1) et `interactive` (2 au moins), `202` + `job_id`, étapes monotones, `POST /sync` idempotent et ordre fixe de la synchro (AD-6).
- AR25 : `advance_calendar` unique et idempotent, après le rattachement ; synchro complète quotidienne à 03:00 heure locale (AD-20).
- AR26 : `attach_run` est le seul cas d'usage qui écrit un rattachement, immuable après le Ressenti (AD-22).
- AR27 : Porte du Ressenti côté API : `409 FEELING_REQUIRED` sur tout endpoint de chiffres, `figures_hidden` dans les listes, test d'intégration sur tous les GET concernés (AD-23).
- AR28 : Bilan calculé par le domaine, écrit une fois, sections `decision_facts` et `descriptive_facts` séparées ; Bilan provisoire non enregistré si le Plan précédent est encore en cours (AD-24).
- AR29 : `recent_break`, repères figés du Mode Reprise et version `recovery` du Seuil d'allure épinglée (AD-27, AD-28).
- AR30 : `evaluate_overload` et `tools/calibrate` partagent les mêmes fonctions du domaine ; `overload_observation_only` vaut `true` par défaut (AD-29).
- AR31 : Un `revision_episode` au plus en cours par Plan, une seule réponse, aucun appel LLM sans demande (AD-30).

**LLM, cibles et garde-fous**

- AR32 : Port `Llm` : sortie structurée, extracteur de nombres unique, 3 tentatives et délai total par cycle, journal `llm_call`, notes personnelles jamais transmises, modèle et effort réglables par usage (AD-7).
- AR33 : Cibles stockées en références, résolues par le code en plages absolues, avec instantané des réglages utilisés ; `GOAL` figée à la génération ; `approx_pace` unique (AD-8).
- AR34 : Le LLM produit les Séances structurées en Blocs, en références d'intensité, jamais en allures. Le code vérifie la structure et ne fait que la traduction : résolution des références et traduction unique vers `description`, avec test aller-retour (AD-9, révisé par l'ADR 0007 du 2026-12-31). Chaque Séance a aussi un format choisi par le LLM, et les côtes, les lignes droites et la séance test sont des types à part (ADR 0008 du 2027-01-01).
- AR35 : Aucune branche liée à une distance ou à un Objectif particulier (AD-10).
- AR36 : Une seule fonction `check(before, after, moment)` sur `unified_calendar`, selon la matrice des moments ; `dry_run` pour le front ; messages produits par le backend (AD-12).
- AR37 : Chrono irréaliste : VDOT requise supérieure à VDOT actuelle + min(semaines ÷ 5 ; 4), par `POST /goals:check`, sans rien enregistrer (AD-13).

**Contrat, exploitation et mise en usage**

- AR38 : OpenAPI est l'unique contrat, client TypeScript généré et sans diff en CI. `display_state`, `home_state` et `GET /pending-actions` (ordonné, `blocking`, `auto_open`) viennent du domaine ; erreurs RFC 9457 à code stable (AD-18).
- AR39 : Accès par Tailscale Serve puis Caddy uniquement ; clés seulement dans l'environnement du backend (AD-17).
- AR40 : VPS sous Docker Compose, images arm64 et amd64 sur GHCR, `pg_dump` avant chaque déploiement, migrations Alembic vers l'avant uniquement (AD-25).
- AR41 : Sauvegarde chiffrée chaque nuit sous le verrou `lake` (restic, 30 jours), maintenance DuckLake hebdomadaire, logs JSON sans secret ni note ni prompt complet (AD-17, AD-25).
- AR42 : Déploiement d'un tag à CI verte seulement ; aller-retour réel sur le compte intervals.icu de test ; aucun appel LLM réel en CI ; fixtures synthétiques ou anonymisées. Sur le compte réel, pendant les essais de T1 : lecture, plus une seule Séance de test créée, republiée pour les trois cas de AR69, puis supprimée (AD-19).
- AR43 : Avant de courir le premier Plan : restauration de sauvegarde réussie, budgets de NFR9 mesurés sur le VPS, et surmenage soit calibré, soit en observation seule vérifiée (AD-19).
- AR44 : Conventions : code, schémas et API en anglais selon le glossaire fixé, UUID v7, entiers SI, coûts en micro-USD, semaines ISO, mise en forme dans le front seulement.

### UX Design Requirements

**Fondations visuelles**

- UX-DR1 : Implémenter les tokens de couleur de `DESIGN.md` (mode clair uniquement), avec leurs interdits : `primary` jamais en texte ni sous du texte blanc, `border-control` pour le contour des champs et puces, aucun rouge.
- UX-DR2 : Implémenter les rôles typographiques en police système iOS, chiffres `tabular-nums`, tailles en `rem` sur la base `-apple-system-body` (17 px), champs jamais sous 16 px.
- UX-DR3 : Implémenter les tokens d'espacement, de rayon et d'élévation : colonne unique dès 375 px, marge de 20 px, zones sûres iOS, aucune ombre sauf sur les sheets.
- UX-DR4 : Une seule fonction de formatage produit texte affiché et texte lu : `m:ss /km`, km, bpm, virgule décimale française, et leurs équivalents vocaux (« ≈ », « 🥵 ×3 », « ⚠️ », « J-131 »).

**Navigation et structure**

- UX-DR5 : PWA installable sur l'écran d'accueil, barre de 4 onglets (Accueil, Plan, Synchro, Profil), point d'alerte sur Synchro, 2 niveaux de navigation au plus par onglet, barre masquée sur onboarding, génération, Plan proposé et sheets.
- UX-DR6 : Hub Plan avec Plan actuel, Historique et Profil coureur, plus la carte « Bilan de ton plan » tant qu'aucun Plan n'est proposé, actif ou suspendu.
- UX-DR7 : Composants d'action : `button-primary`, `button-secondary`, `button-text`, `button-row`, `icon-button`, `back-link` et `action-bar` fixe. Un bouton désactivé garde sa forme à 40 % d'opacité, affiche sa raison juste au-dessus, reste atteignable au VoiceOver et mène au champ fautif.
- UX-DR8 : Composant `sheet` : poignée, titre et boutons fixes, contenu défilant, hauteur maximale, voile, bouton visible de fermeture. Une seule sheet à la fois ; jamais d'ouverture automatique pendant une saisie ou par-dessus une autre.
- UX-DR9 : File des sheets automatiques suivant `GET /pending-actions` : Ressentis, rattachements suivis de leur Ressenti, puis propositions. Fermer une proposition arrête l'enchaînement.

**Onboarding, Profil et Objectif**

- UX-DR10 : Écran Bienvenue (prénom seul), puis import avec `import-progress`, textes d'attente, « Continuer », erreur avec cause et « Réessayer » sur place.
- UX-DR11 : Formulaire Profil coureur : valeurs importées en lecture seule, Seuil d'allure à confirmer ou corriger, blessures, jours disponibles, sortie longue, indisponibilités. « Valider mon profil » est désactivé si le seuil est vide ou hors bornes.
- UX-DR12 : Consultation du Profil coureur : records avec date de début de période, CTL « indicatif », FC au repos, sommeil, tendances en une ligne de mots, suivi du surmenage en une ligne.
- UX-DR13 : Écran Seuil d'allure : valeur en vigueur et date, historique (date, valeur, raison) et « Corriger ».
- UX-DR14 : Formulaire Nouvel Objectif : sélecteurs natifs iOS, choix Épreuve ou date cible, aides calculées sous les champs, date refusée dès la saisie avec la première date possible, `banner-with-action` du chrono irréaliste qui disparaît après « Garder mon chrono ».
- UX-DR15 : Champs et puces : `form-field`, `chip-toggle` (multiple), `chip-choice` (unique, rôle radio), `chip-disabled` avec raison lue, « ✓ » sur les puces actives.

**Plan**

- UX-DR16 : Génération en plein écran avec `generation-steps` (Profil lu, Méthode choisie, Garde-fous vérifiés), « Tu peux fermer l'app. » et reprise à la dernière étape faite. Les tentatives sont invisibles.
- UX-DR17 : Écran d'échec de génération à trois variantes : garde-fou nommé + « Modifier l'objectif », panne + « Réessayer », révision ou reprise + « Revenir au plan ».
- UX-DR18 : Plan proposé dans l'ordre fixé : Mode Reprise, Méthode et raison, dernier Bilan, « En savoir plus » (`disclosure`), semaines dépliables ; barre « Valider le plan », « Refuser », « Décider plus tard » toujours visible.
- UX-DR19 : Plan proposé plus à jour : bannière avec la raison dès l'ouverture, « Régénérer » à la place de « Valider le plan ».
- UX-DR20 : Sheet Consigne à champ obligatoire, avec sortie adaptée au contexte : « Abandonner ce plan », « Ne pas reprendre maintenant » ou « Garder mon plan actuel ».
- UX-DR21 : Confirmations de remplacement et d'arrêt du Plan, avec la conséquence en clair, l'attente de synchro et le message si intervals.icu ne répond pas.
- UX-DR22 : Plan actuel en `week-section` : semaine courante dépliée, volume, repères « cette semaine », « allégée », « affûtage », « reprise », Courses libres à leur date. Les actions dépendent de l'état ; « Nouvel objectif » puis « Arrêter le plan » sont en bas.
- UX-DR23 : Sheet Modifier à trois modes : Déplacer (puces de jours fournies par l'API, flèches de semaine), Modifier à la main (liste d'intensités nommées avec cible résultante), Demander à l'IA (phrase, attente, proposition).
- UX-DR24 : Trois résultats de vérification distincts : refus de sécurité avec « Enregistrer » désactivé, avertissement de volume avec bouton actif, ligne d'information pour les préférences.
- UX-DR25 : Sheet Empêchement : types, puis une question au plus avec « ‹ Retour » ; Séance visée nommée ; signaux d'alarme en bannière jamais tronquée, au-dessus de la proposition et lus avant les boutons.
- UX-DR26 : Sheet Proposition : pourquoi, `change-list` (avant → après, 5 lignes puis « Voir les N autres »), « Confirmer », « Refuser », « Décider plus tard », échéance « À décider aujourd'hui », version recalculée ou expirée.
- UX-DR27 : Sheet Révision recommandée à deux réponses, « Revoir le plan » et « Fermer ». Toute fermeture, glissement et voile compris, vaut réponse définitive pour l'épisode, avec le rappel affiché.
- UX-DR28 : Bilan en `bilan-group` (Chrono, Volume, Conformité, Forme et records, Ressentis en `stat-split-ressentis`), sans graphe, et Historique en `list-row-two-line` avec `badge-plan` et état vide.

**Accueil et Séance**

- UX-DR29 : Accueil : salutation, carte unique, « Dernier feedback », `week-progress`, compte à rebours et bouton calendrier ; lignes conditionnelles « Proposition en attente » (une seule, la plus prioritaire) et « Plan proposé à relire ».
- UX-DR30 : Cartes d'état de l'Accueil et du hub selon `home_state` : Séance du jour, Repos, attente de l'Épreuve, Plan en pause, Plan proposé, Plan terminé ou arrêté, aucun Plan, chacune avec ses boutons.
- UX-DR31 : Détail Séance avant la Course : puce de type, but, `expected-feel`, `stat-group`, `bloc-row` avec cible, allure « ≈ » pour un Bloc en FC. Le raccourci « Empêchement » n'apparaît que sur la Séance du jour. « Mes notes » est absent.
- UX-DR32 : Sheet Ressenti : 3 options, un tap, non fermable, taps des 500 premières millisecondes ignorés, rappel lu avant les options. « Réessayer » et « Plus tard » seulement si l'envoi échoue.
- UX-DR33 : Sheet Rattachement : non fermable, deux réponses, aucun chiffre de la Course, variante « Course bien plus courte que prévu ».
- UX-DR34 : Carte « Mon avis (IA) » et ses états : analyse en cours (`pulse-dot`, skeleton), prêt en 3 parties, erreur d'analyse, avis indisponible ; l'état survit à une fermeture de l'app.
- UX-DR35 : « Tes données » selon la table par type de Séance (1 + 2 chiffres), mention « tendance », repli sur l'allure moyenne, lien « Voir dans intervals.icu », carte séparée de l'avis.
- UX-DR36 : Verdicts par Bloc en mot et icône, « non jugé » sans icône, `context-line` (température, allure brute), bannière d'analyse globale, ligne « État du jour » avec sa variante « Ressenti seul ».
- UX-DR37 : `chart-card` sans interaction : barres par répétition ou courbe, zone cible, valeur hors cible en contour avec « ✗ » ; deux graphes empilés pour une sortie longue.
- UX-DR38 : `notes-field` après la Course seulement, enregistrement à la sortie du champ, désactivé hors ligne sans brouillon local.
- UX-DR39 : `badge-etat` pour tous les états de Séance ; *manquée* et *annulée* neutres ; Épreuve sans note ; ⚠️ avec l'écart pour une Séance au-dessus du plafond ; Détail d'une Course libre.

**Synchro, Profil et états globaux**

- UX-DR40 : Écran Synchro à trois volets horodatés, cause en clair, messages d'information sans alerte, « Resynchroniser » et « Rafraîchir ».
- UX-DR41 : Tirer pour rafraîchir sur Accueil, Détail Séance et Synchro, toujours doublé d'un moyen visible ; indicateur discret « Synchro… ».
- UX-DR42 : Rappel d'ouvrir HealthFit à trois endroits : après une Publication, sur une Séance en attente de la course, dans Synchro.
- UX-DR43 : Hors ligne et serveur injoignable : cache daté en lecture seule, deux bannières distinctes, actions désactivées, aucune sheet automatique, aucun envoi différé.
- UX-DR44 : Onglet Profil : prénom et coût IA du mois face au budget de 10 €, avertissement au-delà de 80 %.

**Textes et accessibilité**

- UX-DR45 : Appliquer les microcopies d'`EXPERIENCE.md`, au tutoiement et sans flatterie. Les textes de règles viennent des gabarits du backend. Les textes du 13/12 non relus sont validés par Badr avant leurs stories.
- UX-DR46 : Cibles tactiles d'au moins 44 × 44 px, contrastes WCAG AA du tableau de `DESIGN.md`, jamais la couleur seule.
- UX-DR47 : VoiceOver : rôle et libellé sur chaque contrôle, zones `status` et `alert`, textes alternatifs des graphes, états dépliés annoncés, vrais libellés de champ, `aria-invalid` et erreurs reliées.
- UX-DR48 : Gestion du focus à l'ouverture, à l'enchaînement et à la fermeture des sheets ; arrière-plan inerte.
- UX-DR49 : Grand texte vérifié à 200 % : zoom jamais bloqué, stats, tuiles et options de Ressenti en une colonne, hauteurs fixes traitées comme minimales.
- UX-DR50 : « Réduire les animations » respecté : pulsation et skeleton statiques, sheets en fondu.
- UX-DR51 : Reprendre chaque maquette avant ses stories (« Revoir le plan », Plan plus à jour, Révision recommandée, Épreuve, dernière course, plafond dépassé, flèches de semaine, retrait de « Mes notes » avant la Course). D'ici là, les textes priment.

### FR Coverage Map

FR1: Epic 2 - Import de l'historique depuis le vrai compte, en lecture seule

FR2: Epic 2 - Complément et validation du Profil, zones de FC vérifiées

FR3: Epic 2 - Profil consultable et tendances ; Epic 4 - enrichi par chaque Course et son Ressenti ; Epic 5 - enrichi par le Bilan

FR4: Epic 3 - Objectif à date cible, chrono irréaliste ; Epic 5 - choix « Épreuve »

FR5: Epic 3 - Génération, Méthode et garde-fous ; Epic 5 - Épreuve, affûtage et lecture du Bilan ; Epic 7 - Imprévus en cours pris en compte

FR6: Epic 3 - Relecture, Consigne, attente, abandon et revérification ; Epic 7 - Plan révisé

FR7: Epic 3 - Activer, remplacer, arrêter ; Epic 4 - Plan *terminé* ; Epic 5 - attente de l'Épreuve ; Epic 7 - Plan suspendu et date dépassée

FR8: Epic 5 - Bilan de fin de Plan, y compris pour les Plans déjà clos

FR9: Epic 1 - Publication d'une Séance de test ; Epic 3 - Publication du Plan ; Epic 5 - Épreuve et allure de course associée

FR10: Epic 2 - Volet réception ; Epic 3 - volet publication et « Resynchroniser » ; Epic 4 - volet sauvegarde

FR11: Epic 1 - Relecture d'une Course de test ; Epic 4 - Détection et rattachement ; Epic 5 - règle propre à l'Épreuve

FR12: Epic 4 - Ressenti avant les chiffres

FR13: Epic 4 - Conformité bloc par bloc ; Epic 5 - chrono visé et réalisé de l'Épreuve

FR14: Epic 4 - « Mon avis (IA) », « Tes données » et « Mes notes »

FR15: Epic 4 - Matrice respect × ressenti

FR16: Epic 8 - Seuil de surmenage, calibrage et observation seule

FR17: Epic 4 - Annuler une Séance ; Epic 6 - Dernière minute et Malade ; Epic 7 - Blessé et « Reprendre »

FR18: Epic 4 - Séance *manquée* et ⚠️ de plafond ; Epic 6 - réduction proposée ; Epic 7 - révision recommandée et « Revoir le plan »

FR19: Epic 6 - Ajustement proposé et confirmé ; Epic 7 - régénération et modifications non conservées

FR20: Epic 3 - Séance du jour et états du Plan ; Epic 4 - dernier feedback et progression de la semaine ; Epic 5 - attente de l'Épreuve et accès au Bilan ; Epic 6 - proposition en attente ; Epic 7 - Plan en pause

FR21: Epic 3 - Détail d'une Séance

FR22: Epic 6 - Déplacer, modifier à la main, demander à l'IA ; Epic 8 - pas de hausse après un allègement

FR23: Epic 2 - Amorçage et correction ; Epic 3 - Séances recalculées après une correction ; Epic 7 - Mode Reprise et réestimation à sa sortie ; Epic 8 - réestimation automatique

FR24: Epic 3 - Refus de générer après 14 jours sans Course ; Epic 7 - Mode Reprise complet

## Epic List

### Epic 1: Recevoir une Séance sur ma montre et relire ma Course

Une Séance de test part de l'application, arrive sur la montre avec ses allures absolues, puis la Course revient. C'est la porte de la tranche 1 : aucune autre story ne démarre avant.

**FRs covered:** FR9 et FR11, au minimum nécessaire

**Tranche :** T1

**Notes :** Socle du dépôt, CI, VPS, accès iPhone par Tailscale ; OQ-1, OQ-2 (mesuré sur le VPS), OQ-4, OQ-5 et OQ-7 (AR5 à AR9, AR69, AR71, AR72).

**Intervention de Badr requise :** stories 1.2 (louer et relier le serveur), 1.3 (créer le compte de test), 1.5 et 1.6 (montre et Course).

### Epic 2: Retrouver mon Profil coureur complet

Badr retrouve son historique, confirme son Seuil d'allure et consulte un Profil complet, sans rien réexpliquer.

**FRs covered:** FR1, FR2, FR3, FR10 (réception), FR23 (amorçage et correction)

**Tranche :** T1

**Notes :** Vrai compte lu depuis le VPS, sans écriture (AR47) ; la validation faite ici est un essai (AR51).

**Intervention de Badr requise :** stories 2.2 (clé du vrai compte).

### Epic 3: Obtenir un Plan crédible et le publier

Badr saisit un Objectif à date cible, relit le Plan, le refuse avec une Consigne ou l'accepte, et le Plan est publié sans aucune saisie.

**FRs covered:** FR4, FR5, FR6, FR7, FR9, FR10 (publication), FR20, FR21, FR23 (Séances recalculées), FR24 (refus seul)

**Tranche :** T1

**Notes :** Commence par l'essai de génération sans écran (AR70) et la validation des tables (AR11) ; finit par le jugement du Plan (AR48, AR63). Publication sur le compte de test depuis le Mac, désactivée sur le VPS (AR59).

**Intervention de Badr requise :** stories 3.1 (tables d'allures), 3.3 (anciens plans), 3.4 (décision sur l'essai), 3.11 (maquette et textes), 3.18 (jugement du Plan).

### Epic 4: Comprendre chaque Course

Badr donne son Ressenti, puis lit le verdict par Bloc, l'avis de l'IA et ses données. À la fin de cet epic, il lance et court son premier Plan.

**FRs covered:** FR3, FR7 (*terminé*), FR10 (sauvegarde), FR11, FR12, FR13, FR14, FR15, FR17 (annuler), FR18 (*manquée* et ⚠️), FR20 (feedback et semaine)

**Tranche :** T1

**Notes :** Stories indispensables au lancement d'abord, confort ensuite (AR65) ; rejeu du Feedback (AR49, AR66) ; porte de mise en usage (AR43) et procédure de lancement (AR60, AR61, AR64, AR68).

Stories 4.1 à 4.16 : indispensables au lancement. Stories 4.17 à 4.19 : confort, livrables avant ou après.

**Intervention de Badr requise :** stories 4.13 (jugement des avis), 4.14 (stockage et clé de chiffrement), 4.15 et 4.16 (contrôle et lancement).

### Epic 5: Viser une Épreuve, clore un Plan et enchaîner

Badr prépare une Épreuve avec affûtage, lit le Bilan de son Plan, et le Plan suivant part de ce Bilan.

**FRs covered:** FR3, FR4, FR5, FR7, FR8, FR9, FR11, FR13, FR20

**Tranche :** T1

**Notes :** Développable pendant le premier Plan couru ; Bilan calculé aussi pour les Plans déjà clos (AR55) ; test SM-5 complet. Ensuite : pause et revue des epics 6 à 8 (AR52, AR62, AR67).

**Intervention de Badr requise :** stories 5.1 (maquettes), 5.7 (test SM-5), 5.8 (pause).

### Epic 6: Adapter mon Plan sans le refaire

Badr déplace ou modifie une Séance, demande un changement à l'IA, ou déclare un empêchement ou une maladie, sans franchir les garde-fous de sécurité.

**FRs covered:** FR17 (dernière minute, malade), FR18 (réduction proposée), FR19, FR20, FR22

**Tranche :** T2

**Notes :** Introduit les propositions à confirmer (AR21).

**Intervention de Badr requise :** stories 6.1 (maquette), 6.6 (maquette et texte).

### Epic 7: Reprendre après une blessure ou un arrêt

Badr met son Plan en pause, le revoit ou le reprend en douceur, avec des allures et un volume adaptés à l'arrêt.

**FRs covered:** FR5, FR6, FR7, FR17 (blessé, reprendre), FR18 (révision), FR19, FR20, FR23 (Mode Reprise), FR24

**Tranche :** T2

**Notes :** Remplace le refus de génération de l'epic 3 ; contient la réestimation unique à la sortie du Mode Reprise (AR58).

**Intervention de Badr requise :** stories 7.3 (maquette), 7.6 (table de reprise), 7.9 (maquette et textes).

### Epic 8: Laisser l'application suivre ma forme et ma fatigue

L'application propose de nouvelles allures quand Badr progresse, et un allègement quand la fatigue s'installe.

**FRs covered:** FR16, FR22 (pas de hausse après un allègement), FR23 (réestimation automatique)

**Tranche :** T3

**Notes :** OQ-6 d'abord (AR10) ; le détecteur démarre en observation seule (AR45).

**Intervention de Badr requise :** stories 8.1 (vérification du sommeil), 8.3 (épisodes datés), 8.4 (activation).

Les NFR, l'accessibilité (UX-DR46 à UX-DR50) et les textes (UX-DR45) s'appliquent à toutes les stories concernées.

## Epic 1: Recevoir une Séance sur ma montre et relire ma Course

Une Séance de test part de l'application, arrive sur la montre avec ses allures absolues, puis la Course revient. C'est la porte de la tranche 1 : aucune autre story ne démarre avant.

### Story 1.1: Ouvrir l'application sur mon iPhone

As a coureur et développeur,
I want ouvrir une première version de l'application sur mon iPhone, servie par mon Mac,
So that chaque story suivante se vérifie sur l'appareil réel.

**Acceptance Criteria:**

**Given** un dépôt cloné et les outils installés
**When** je lance Docker Compose
**Then** l'API, le front et PostgreSQL démarrent
**And** l'arborescence et les conventions suivent l'architecture (AR1, AR44).

**Given** mon iPhone connecté à Tailscale
**When** j'ouvre l'adresse HTTPS du Mac et j'ajoute l'app à l'écran d'accueil
**Then** elle s'ouvre en plein écran et affiche « Serveur joignable ».

**Given** l'API arrêtée
**When** j'ouvre l'app
**Then** elle affiche « Serveur injoignable — vérifie Tailscale ».

**Given** l'essai comparant `orval`, `@hey-api/openapi-ts` et `openapi-typescript`
**When** le choix est fait
**Then** il est noté avec sa raison (OQ-7, AR9)
**And** le front n'appelle l'API que par le client généré.

**Given** une proposition de code
**When** la CI tourne
**Then** elle échoue si un test échoue, si le client généré diffère du contrat, si le domaine importe un SDK ou si `now()` est appelé hors du port `Clock` (AR12, AR18, AR38).

### Story 1.2: Utiliser l'application sans mon Mac

As a coureur,
I want que l'application tourne sur un serveur privé,
So that je puisse l'ouvrir n'importe où, Mac éteint.

**Acceptance Criteria:**

**Given** un tag dont la CI est verte
**When** je lance le script de déploiement
**Then** les images arm64 ou amd64 sont tirées de GHCR, un `pg_dump` est fait, les migrations passent et l'app répond (AR40).

**Given** un tag dont la CI a échoué
**When** je lance le script
**Then** il refuse de déployer (AR42).

**Given** le VPS en service
**When** on le contacte hors de Tailscale
**Then** aucun port de l'application ne répond (NFR2, AR39).

**Given** le VPS redémarré
**When** j'attends la fin du démarrage
**Then** Tailscale et l'app reviennent sans action de ma part (NFR1).

**Given** le bundle du front et le dépôt
**When** on y cherche les clés intervals.icu et LLM
**Then** aucune n'y figure.

### Story 1.3: Publier, modifier et supprimer une Séance de test

As a coureur,
I want que l'application écrive une Séance structurée dans intervals.icu sans doublon,
So that je n'aie plus jamais à la saisir moi-même.

**Acceptance Criteria:**

**Given** le compte de test et une Séance fixe (échauffement en FC, répétitions en allure absolue, retour au calme en FC)
**When** l'outil la publie
**Then** elle apparaît dans le calendrier
**And** sa relecture est identique : Blocs, durées, cibles (FR9).

**Given** cette Séance publiée
**When** je la republie, la modifie puis la déplace
**Then** il n'en existe toujours qu'une, à jour.

**Given** cette Séance
**When** l'outil la supprime
**Then** elle disparaît
**And** aucun autre événement n'est touché.

**Given** un échec de l'upsert ou de la suppression par `external_id` avec une clé API
**When** les replis d'OQ-1 sont testés dans l'ordre
**Then** le premier qui fonctionne est retenu et AD-5 est mis à jour (OQ-1, AR5).

**Given** une réponse 429 ou 5xx
**When** l'adaptateur réessaie
**Then** l'attente augmente à chaque essai et le plafond local d'environ 8 requêtes par seconde est respecté (NFR7, AR19).

**Given** la CI
**When** les tests de contrat tournent
**Then** ils utilisent des réponses enregistrées sans donnée personnelle.

*Note : cet outil appelle l'adaptateur directement. L'epic 3 le remplacera par l'outbox, seule voie d'écriture ensuite.*

### Story 1.4: Vérifier que le serveur sait traiter mes Courses

As a coureur et développeur,
I want mesurer l'ingestion et le calcul des données sur le VPS,
So that je sache tôt si l'application répondra assez vite.

**Acceptance Criteria:**

**Given** des activités synthétiques
**When** une synchro d'essai tourne sur le VPS
**Then** elles passent de `bronze` à `silver` puis `gold`, lisible depuis Python (AR13).

**Given** un modèle déjà construit
**When** `dbt build` tourne une deuxième fois
**Then** il réussit et le chemin du modèle est correct (OQ-2, AR6).

**Given** les trois rôles Postgres
**When** dbt tente d'écrire dans `app`
**Then** l'écriture est refusée.

**Given** plusieurs exécutions
**When** les mesures sont relevées
**Then** la durée de démarrage de dbt, la durée totale et la mémoire utilisée sont notées face aux 30 s de NFR9 (AR71).

**Given** un blocage, ou une synchro d'une nouvelle Course de plus de 20 s
**When** l'essai se termine
**Then** un repli prévu par OQ-2 est testé, puis la décision est notée.

### Story 1.5: Recevoir la Séance de test sur ma montre

As a coureur,
I want voir la Séance sur ma montre avec ses allures exactes,
So that je puisse courir sans rien régler.

**Acceptance Criteria:**

**Given** AD-19 amendé, la version déployée sur le VPS et mon vrai compte
**When** je publie la Séance de test puis j'ouvre HealthFit
**Then** elle arrive sur la montre avec les bons Blocs et les bonnes allures absolues.

**Given** un jour sans autre séance prévue à la montre
**When** la même Séance est republiée avec le seuil d'allure d'intervals.icu renseigné, vide, puis périmé
**Then** le résultat de chaque cas est noté (AR69).

**Given** ces trois cas terminés
**When** l'essai se clôt
**Then** j'ai remis ma valeur de seuil d'origine et je l'ai vérifiée.

**Given** des cibles perdues dans l'un des cas
**When** la décision est prise
**Then** l'écriture du seuil par l'outbox est rouverte dans l'architecture, jamais une manipulation manuelle.

### Story 1.6: Relire ma Course et ouvrir la suite du projet

As a coureur,
I want que l'application relise la Course que je viens de faire avec cette Séance,
So that je sache que mes futurs Feedbacks reposeront sur des données complètes.

**Acceptance Criteria:**

**Given** la Séance de test courue et envoyée par HealthFit
**When** l'outil lit l'activité
**Then** il liste chaque lap face au Bloc prévu, avec allure et FC (FR11).

**Given** cette Course
**When** l'analyse se termine
**Then** un rapport donne : fréquence de la FC, altitude, stream GAP et GAP par lap, `gap_model`, température, source de la charge (OQ-4, OQ-5, AR7, AR8).

**Given** mon vrai compte, lu sans rien y écrire
**When** l'outil l'inspecte
**Then** il donne le nombre de zones de FC et le nombre de Courses passées dont les laps correspondent à des Blocs (AR72).

**Given** moins de cinq zones de FC, pas de GAP ou des laps décalés
**When** le rapport est lu
**Then** le repli prévu est choisi avec moi et noté dans l'architecture.

**Given** le rapport terminé
**When** l'essai se clôt
**Then** la Séance de test est supprimée de mon vrai compte
**And** aucune donnée réelle n'est dans le dépôt.

**Given** les stories 1.1 à 1.6 terminées
**When** une Séance à allures absolues est arrivée sur la montre et que sa Course est relue
**Then** la porte de la tranche 1 est déclarée ouverte ; sinon, aucun autre epic ne démarre (AR3).

## Epic 2: Retrouver mon Profil coureur complet

Badr retrouve son historique, confirme son Seuil d'allure et consulte un Profil complet, sans rien réexpliquer.

### Story 2.1: Être accueilli et naviguer dans l'application

As a coureur,
I want donner mon prénom et découvrir une application claire et lisible,
So that j'aie envie de l'ouvrir.

**Acceptance Criteria:**

**Given** une première ouverture
**When** l'app se charge
**Then** l'écran Bienvenue demande seulement mon prénom, sans barre d'onglets (FR2, UX-DR10).

**Given** mon prénom saisi
**When** je continue
**Then** il est enregistré pour mon athlète, sans identifiant écrit dans le code (NFR6, AR17)
**And** une réouverture ne le redemande pas.

**Given** les écrans de cet epic
**When** ils s'affichent
**Then** couleurs, typographie, espacements et rayons viennent des tokens de `DESIGN.md` (UX-DR1 à UX-DR3).

**Given** la barre d'onglets
**When** je touche Accueil, Plan, Synchro ou Profil
**Then** l'onglet s'ouvre
**And** un nouveau tap sur l'onglet actif ramène en haut de sa pile (UX-DR5).

**Given** VoiceOver, puis une taille de texte à 200 %
**When** je parcours ces écrans
**Then** chaque contrôle a un rôle et un libellé
**And** rien n'est coupé (UX-DR46, UX-DR47, UX-DR49).

**Given** un bouton désactivé
**When** je le touche
**Then** sa raison est visible au-dessus et je suis mené au champ fautif (UX-DR7).

### Story 2.2: Voir mon historique arriver

As a coureur,
I want importer mon historique depuis intervals.icu en suivant sa progression,
So that l'application me connaisse sans saisie.

**Acceptance Criteria:**

**Given** mon compte réel sur le VPS
**When** l'import démarre
**Then** mes Courses arrivent par lots, du plus récent au plus ancien (FR1, AR14)
**And** rien n'est écrit dans mon compte (AR47).

**Given** les lots des 12 derniers mois terminés, ou tout l'historique s'il est plus court
**When** je regarde l'écran
**Then** « Continuer » devient actif et le reste se poursuit en arrière-plan.

**Given** une clé refusée, un quota atteint ou une panne
**When** un lot échoue
**Then** la cause et « Réessayer » s'affichent sur place
**And** l'import reprend au premier lot non terminé.

**Given** l'app fermée pendant l'import
**When** je la rouvre
**Then** je retrouve la progression exacte.

**Given** la même activité reçue deux fois
**When** elle est traitée
**Then** elle n'existe qu'une fois, dans sa dernière version (AR19).

### Story 2.3: Retrouver ma charge et mes données de repos

As a coureur,
I want importer aussi charge, FC au repos et durée de sommeil,
So that mon Profil dise où j'en suis, pas seulement ce que j'ai couru.

**Acceptance Criteria:**

**Given** l'import de l'historique
**When** un lot est traité
**Then** il apporte aussi charge, CTL, Form, FC au repos et durée de sommeil (FR1).

**Given** des lots déjà importés sans ces données
**When** cette story est déployée
**Then** ils sont complétés, sans dupliquer les Courses.

**Given** puissance, VO2max, VFC, dynamique de foulée, stades et scores de sommeil
**When** les données sont transformées
**Then** ils ne sortent jamais des données brutes, et la CI le vérifie (NFR10, AR20).

**Given** charge, CTL et Form
**When** elles sont mises à disposition
**Then** elles sont marquées descriptives, et aucune règle de décision ne peut les lire (AR20).

**Given** un jour sans mesure de repos ou de sommeil
**When** les données sont lues
**Then** il reste vide, sans valeur inventée.

### Story 2.4: Retrouver mes records

As a coureur,
I want voir mes meilleurs temps calculés depuis mes Courses,
So that l'application parte de mon niveau réel.

**Acceptance Criteria:**

**Given** un lot importé avec ses données détaillées
**When** il est traité
**Then** le meilleur effort par distance et par date est calculé, en temps réel et en GAP.

**Given** une Course sans GAP
**When** la série en GAP est construite
**Then** cette Course n'y entre pas ; si la GAP n'existe nulle part, toute la série passe en allure brute, et l'app le dit (AR15).

**Given** une Course synthétique aux temps connus
**When** ses records sont calculés
**Then** un test les retrouve exactement (NFR3, NFR8).

**Given** un import incomplet
**When** les records s'affichent
**Then** chacun porte la date de début de la période couverte.

**Given** mes records
**When** je les consulte
**Then** ils sont en lecture seule (FR2).

### Story 2.5: Connaître mon Seuil d'allure estimé

As a coureur,
I want que l'application estime mon Seuil d'allure à partir de mes meilleurs efforts,
So that mes futures allures correspondent à mon niveau.

**Acceptance Criteria:**

**Given** les 12 derniers mois importés
**When** l'import devient suffisant
**Then** le seuil est estimé sur les 16 dernières semaines, sinon sur 12 mois (FR2, FR23).

**Given** moins de deux distances exploitables
**When** l'estimation tourne
**Then** aucune valeur n'est inventée et l'app demande une saisie.

**Given** des efforts dont la vitesse critique est connue
**When** la régression tourne
**Then** un test retrouve cette valeur
**And** aucune correction des efforts non maximaux n'est appliquée.

**Given** une estimation
**When** elle est enregistrée
**Then** elle garde sa date, son origine et sa raison en une ligne (NFR5)
**And** les réglages utilisés viennent d'un jeu de paramètres versionné (AR16).

**Given** le seuil d'allure d'intervals.icu
**When** l'import tourne
**Then** il n'est jamais lu.

### Story 2.6: Compléter et valider mon Profil

As a coureur,
I want ajouter ce que l'import ne sait pas et confirmer mon seuil,
So that mes Plans respectent mon corps et mon agenda.

**Acceptance Criteria:**

**Given** l'import suffisant
**When** le formulaire s'ouvre
**Then** il montre mes valeurs importées en lecture seule et me demande blessures actuelles et passées, jours disponibles, jour de la sortie longue et périodes d'indisponibilité (FR2, UX-DR11).

**Given** un seuil estimé
**When** je le confirme ou le corrige puis touche « Valider mon profil »
**Then** Profil et seuil sont enregistrés ensemble
**And** le seuil devient celui en vigueur.

**Given** un seuil vide ou hors de la plage plausible
**When** je veux valider
**Then** le bouton reste désactivé et le message validé s'affiche.

**Given** moins de cinq zones de FC
**When** l'import se termine
**Then** l'app le dit aussitôt et explique quoi corriger dans intervals.icu ; avec plus de cinq, elles sont regroupées en cinq.

**Given** un jour que je rends indisponible
**When** il était mon jour de sortie longue
**Then** je dois en choisir un autre parmi mes jours disponibles.

**Given** le modèle de données
**When** le Profil est créé
**Then** un emplacement nutrition vide existe (FR3).

**Given** les puces de jours
**When** je les touche ou les parcours au VoiceOver
**Then** les jours disponibles acceptent plusieurs choix et la sortie longue un seul, chacun avec un « ✓ » et un rôle annoncé (UX-DR15).

### Story 2.7: Consulter et modifier mon Profil

As a coureur,
I want relire mon Profil et ses tendances quand je veux,
So that je garde mon propre jugement sur ma forme.

**Acceptance Criteria:**

**Given** un Profil validé
**When** j'ouvre Plan › Profil coureur
**Then** je vois records, CTL « indicatif », FC au repos, durée de sommeil et Seuil d'allure daté (FR3, UX-DR12).

**Given** 28 jours de données
**When** une tendance s'affiche
**Then** c'est une ligne de mots comme « 48 bpm · 50 il y a 4 semaines », sans graphe.

**Given** une donnée absente ou trop récente
**When** la ligne s'affiche
**Then** elle le dit au lieu de montrer un chiffre faux.

**Given** mes disponibilités ou mes blessures
**When** je les modifie
**Then** elles sont enregistrées
**And** l'app ne redemande pas de valider tout le Profil.

**Given** le hub Plan
**When** je l'ouvre
**Then** il propose Profil coureur ; les autres entrées arrivent avec leurs epics.

### Story 2.8: Corriger mon Seuil d'allure

As a coureur,
I want corriger mon seuil à tout moment et voir ses changements,
So that mes allures restent justes si l'estimation se trompe.

**Acceptance Criteria:**

**Given** Profil coureur › Seuil d'allure
**When** l'écran s'ouvre
**Then** il montre la valeur en vigueur, sa date et l'historique des changements avec leur raison (FR23, UX-DR13).

**Given** une nouvelle valeur plausible
**When** je touche « Corriger » et confirme
**Then** elle entre en vigueur sans autre proposition, avec la raison « Corrigé par toi ».

**Given** une valeur hors plage
**When** je la saisis
**Then** elle est refusée avec le message validé, et l'ancienne reste.

**Given** deux corrections le même jour
**When** l'app cherche le seuil en vigueur
**Then** elle prend la dernière confirmée.

### Story 2.9: Recevoir mes nouvelles Courses et savoir si tout va bien

As a coureur,
I want que l'application récupère mes nouvelles Courses et me montre l'état de la réception,
So that mon Profil reste à jour sans que je m'en occupe.

**Acceptance Criteria:**

**Given** une nouvelle Course dans intervals.icu
**When** j'ouvre l'app ou tire pour rafraîchir
**Then** elle est récupérée et le Profil en tient compte (FR3, UX-DR41).

**Given** plusieurs rafraîchissements rapprochés
**When** ils sont envoyés
**Then** une seule synchro tourne (AR24).

**Given** l'onglet Synchro
**When** je l'ouvre
**Then** je vois la dernière Course reçue avec son heure, ✅ ou ⚠️, la cause en clair, « Rafraîchir » et le rappel d'ouvrir HealthFit (FR10, UX-DR40, UX-DR42).

**Given** un import ancien encore en cours
**When** une nouvelle Course arrive
**Then** elle passe avant les vieux lots
**And** l'import n'affiche pas ⚠️.

**Given** 03:00, heure locale
**When** la tâche quotidienne démarre
**Then** la même synchro tourne, sans doublon si une autre est en cours (AR25).

**Given** une Course supprimée dans intervals.icu
**When** la synchro passe
**Then** elle est marquée supprimée sans casser le Profil.

### Story 2.10: Consulter l'application hors ligne

As a coureur,
I want relire mes dernières données sans réseau,
So that l'application reste utile partout.

**Acceptance Criteria:**

**Given** des écrans déjà ouverts
**When** je perds le réseau
**Then** ils affichent la dernière version avec sa date
**And** la bannière « Hors ligne » apparaît (UX-DR43).

**Given** le réseau présent mais le serveur muet
**When** j'ouvre l'app
**Then** une bannière distincte renvoie à Tailscale.

**Given** l'un de ces deux états
**When** je veux modifier quelque chose
**Then** les actions sont désactivées avec leur raison
**And** rien n'est mis en attente d'envoi.

**Given** le réseau revenu
**When** l'app le détecte
**Then** les données sont rafraîchies et la bannière disparaît.

## Epic 3: Obtenir un Plan crédible et le publier

Badr saisit un Objectif à date cible, relit le Plan, le refuse avec une Consigne ou l'accepte, et le Plan est publié sans aucune saisie.

### Story 3.1: Obtenir des Séances aux allures justes

As a coureur,
I want que chaque type de Séance soit construit en Blocs avec des cibles tirées de mon Seuil d'allure et de mes zones de FC,
So that je puisse faire confiance à chaque chiffre de mon Plan.

**Acceptance Criteria:**

**Given** des exemples en min/km calculés depuis mon Seuil d'allure
**When** je relis les tables de zones et d'allures Daniels
**Then** je les valide ou les corrige avant tout code qui en dépend (H10, AR11).

**Given** un type de Séance, un volume et une référence d'intensité
**When** le constructeur unique s'exécute
**Then** il produit toujours les mêmes Blocs, avec une seule cible chacun : allure pour fractionné, tempo, seuil et allure de course, FC pour les autres (FR9, AR34).

**Given** une référence d'intensité
**When** elle est résolue
**Then** elle devient une plage absolue en s/km ou en bpm
**And** les réglages utilisés sont conservés avec elle (AR33).

**Given** un chrono et une distance
**When** l'allure de course est calculée
**Then** elle vaut chrono ÷ distance, élargie par un paramètre, sans règle propre à une distance (AR35).

**Given** un Bloc ciblé en FC
**When** sa distance ou sa durée est estimée
**Then** une seule fonction fournit l'allure approximative, et la durée prévue vient du code (FR21).

**Given** une Séance de chaque type
**When** elle est traduite vers intervals.icu puis relue dans un test
**Then** Blocs, durées et cibles sont identiques.

### Story 3.2: Être protégé des hausses trop fortes

As a coureur,
I want que tout Plan soit vérifié par des règles fixes de distance, de volume et de préférences,
So that aucun Plan dangereux ne me soit proposé.

**Acceptance Criteria:**

**Given** un Plan candidat
**When** les garde-fous s'exécutent
**Then** ils couvrent plafond de 115 % par sortie (paramètre, ADR 0005), volume hebdomadaire et préférences du Profil, nombre maximal de Séances compris (FR5, AR36).

**Given** une Séance à 115 % exactement de la plus longue des 30 jours précédents, puis une autre juste au-dessus
**When** elles sont vérifiées
**Then** la première passe et la seconde est refusée, avec le nom du garde-fou et l'écart.

**Given** des Courses passées, une Course aujourd'hui et des Séances à venir
**When** le calendrier est évalué
**Then** le réalisé et le prévu sont combinés par semaine du lundi au dimanche dans mon fuseau, sans les Séances manquées ni annulées.

**Given** un volume hebdomadaire à plus de 10 % de la dernière semaine non allégée
**When** un Plan généré est vérifié
**Then** il est refusé ; la semaine qui suit une semaine allégée n'est donc pas pénalisée.

### Story 3.3: Suivre une Méthode adaptée à mon volume

As a coureur,
I want que l'application choisisse ma Méthode et vérifie sa répartition,
So that mon Plan alterne effort et récupération de façon cohérente.

**Acceptance Criteria:**

**Given** mon volume moyen des 8 dernières semaines non allégées
**When** la Méthode est choisie
**Then** Daniels est retenu par défaut et polarisé au-delà de 70 km (paramètre), avec une raison honnête en une ligne (FR5).

**Given** 2 ou 3 de mes anciens plans
**When** ils passent dans les garde-fous
**Then** chaque écart est relu avec moi, et les bandes sont confirmées ou ajustées (AR11).

**Given** une semaine prévue comme allégée
**When** le Plan est vérifié
**Then** son volume vaut 75 % au plus de celui de la dernière semaine non allégée, et une telle semaine revient toutes les 3 ou 4 semaines (paramètres).

**Given** une semaine hors affûtage
**When** sa répartition est vérifiée
**Then** les temps prévus respectent la bande de la Méthode : en Daniels, T 10 %, I 8 % et R 5 % au plus ; en polarisé, Z1-Z2 75 % au moins, Z3 10 % au plus et Z4-Z5 10 % au moins (paramètres).

**Given** un Plan à générer
**When** la demande est préparée
**Then** le temps d'intensité permis par semaine est calculé avant, pour être donné à l'IA.

### Story 3.4: Vérifier que l'IA sait produire un Plan conforme

As a coureur et développeur,
I want essayer la génération avec un script, avant tout écran,
So that le pari principal du projet soit vérifié au plus tôt.

**Acceptance Criteria:**

**Given** un profil synthétique et plusieurs Objectifs à date cible
**When** le script lance des générations réelles
**Then** le taux de réussite en 3 tentatives, la durée et le coût sont relevés (AR70).

**Given** une réponse du LLM
**When** elle est reçue
**Then** elle ne contient que date, type, volume, référence d'intensité et justification de chaque Séance, plus le récit du Plan (AR34).

**Given** un texte du LLM contenant un nombre absent des faits fournis
**When** le validateur le lit
**Then** la réponse est rejetée et compte comme une tentative (AR32).

**Given** chaque appel, réussi ou non
**When** il se termine
**Then** modèle, tokens, coût, durée et tentative sont journalisés, sans prompt complet dans les logs (NFR4).

**Given** la CI
**When** les tests tournent
**Then** un faux LLM à réponses enregistrées remplace l'appel réel.

**Given** moins de 9 générations réussies sur 10 en 3 tentatives, des premières tentatives de 2 min ou plus, ou un coût mensuel projeté de 10 € ou plus (1 Plan mesuré, 15 Feedbacks et 5 demandes à l'IA estimés, NFR4)
**When** le rapport est lu
**Then** l'approche est corrigée avec moi avant la story suivante.

### Story 3.5: Saisir mon Objectif

As a coureur,
I want indiquer ma distance, mon chrono et ma date cible,
So that l'application sache où je veux aller.

**Acceptance Criteria:**

**Given** un Profil validé
**When** j'ouvre Nouvel Objectif
**Then** je saisis distance, chrono, date cible, nombre maximal de Séances par semaine et Objectifs secondaires, avec les sélecteurs natifs (FR4, UX-DR14).

**Given** un Profil non validé
**When** je touche « Définir un objectif »
**Then** je suis d'abord mené au Profil coureur.

**Given** une date à moins de 4 semaines
**When** je la choisis
**Then** elle est refusée sous le champ avec la première date possible
**And** « Créer mon plan » reste désactivé.

**Given** mes jours disponibles et ma sortie longue, repris du Profil
**When** je les modifie ici
**Then** le Profil est modifié, et l'écran le dit.

**Given** l'Épreuve, livrée à l'epic 5
**When** le formulaire s'affiche
**Then** seule la date cible est proposée.

### Story 3.6: Savoir si mon chrono est réaliste

As a coureur,
I want être averti si mon chrono s'écarte de mon niveau,
So that je puisse ajuster mon ambition en connaissance de cause.

**Acceptance Criteria:**

**Given** une VDOT requise supérieure à ma VDOT actuelle + min(semaines ÷ 5 ; 4)
**When** je saisis mon chrono
**Then** une bannière donne le chrono réaliste, le record utilisé et les limites de la méthode (FR4, AR37).

**Given** cette bannière
**When** je touche « Garder mon chrono »
**Then** elle disparaît et je peux continuer, sans modifier mon Objectif.

**Given** un chrono exactement à la limite
**When** il est vérifié
**Then** aucune alerte ne s'affiche.

**Given** aucun record sur les 6 derniers mois
**When** je saisis un chrono
**Then** aucun chrono réaliste n'est inventé et la saisie reste possible.

### Story 3.7: Générer mon Plan

As a coureur,
I want obtenir un Plan construit depuis mon Profil et mon Objectif,
So that je n'aie plus rien à réexpliquer à une IA.

**Acceptance Criteria:**

**Given** un Objectif valide
**When** je touche « Créer mon plan »
**Then** l'écran montre Profil lu, Méthode choisie et Garde-fous vérifiés, avec « Tu peux fermer l'app. » (UX-DR16).

**Given** une génération en cours
**When** je ferme puis rouvre l'app
**Then** je retrouve la dernière étape faite.

**Given** une réponse qui viole un garde-fou ou place deux Séances le même jour
**When** elle est vérifiée
**Then** elle n'est jamais affichée et une nouvelle tentative démarre, 3 au plus (FR5).

**Given** 3 échecs sur un garde-fou
**When** le cycle se termine
**Then** « Plan impossible » nomme le garde-fou et propose « Modifier l'objectif »
**And** rien n'est publié (UX-DR17).

**Given** une panne ou 5 min écoulées
**When** le cycle se termine
**Then** le message de panne et « Réessayer » s'affichent (NFR9).

**Given** mes blessures et Objectifs secondaires
**When** le Plan est généré
**Then** ils sont transmis au LLM
**And** chaque Séance concernée par une blessure est justifiée, sans diagnostic.

**Given** « Réduire les animations » activé sur l'iPhone
**When** l'attente s'affiche
**Then** la pastille et le chargement sont statiques (UX-DR50).

**Given** un Objectif secondaire qui influence le Plan, comme « ne pas me blesser »
**When** le Plan est généré
**Then** la raison du Plan le cite (FR4).

**Given** une alerte active au moment de générer
**When** l'allure de course est fixée
**Then** elle utilise le chrono réaliste (FR9).

**Given** un Profil jamais validé
**When** une génération de Plan est demandée à l'API
**Then** elle est refusée.

**Given** le Mac relié au compte de test, qui ne contient aucune Course
**When** je charge l'historique synthétique
**Then** des Courses datées par rapport à aujourd'hui, sans arrêt de 14 jours, entrent dans la base locale par le même traitement que les vraies, et une génération devient possible (AR74)
**And** l'opération peut être relancée sans doublon, et aucune Course n'est écrite dans intervals.icu.

### Story 3.8: Ne pas repartir trop fort après un arrêt

As a coureur,
I want être prévenu si je demande un Plan après 14 jours sans courir,
So that je ne reçoive pas un Plan construit sur une forme perdue.

**Acceptance Criteria:**

**Given** un arrêt d'au moins 14 jours, en cours ou suivi d'une première Course datant de moins de 14 jours
**When** je demande une génération
**Then** elle est refusée, et l'app dit qu'il faut attendre 14 jours après la première Course de reprise (FR24, AR54).

**Given** exactement 13 jours sans Course
**When** je demande une génération
**Then** elle est acceptée.

**Given** une première Course de reprise
**When** je redemande une génération
**Then** l'app donne la date à partir de laquelle elle redevient possible.

**Given** ce refus
**When** il s'affiche
**Then** mon Objectif saisi est conservé et aucun appel au LLM n'a eu lieu.

### Story 3.9: Relire le Plan proposé

As a coureur,
I want parcourir tout mon Plan avant de décider,
So that je garde la main sur ce que je vais courir.

**Acceptance Criteria:**

**Given** un Plan généré
**When** il s'affiche
**Then** je vois Méthode et raison, allure de course si elle vient du chrono réaliste, « En savoir plus », puis les semaines avec volume et repère « allégée » (FR5, FR6, UX-DR18).

**Given** une semaine
**When** je la touche
**Then** elle se déplie et montre ses Séances, sans masquer la barre d'action.

**Given** « Décider plus tard »
**When** je le touche
**Then** je reviens à l'Accueil, qui affiche « Plan proposé à relire ».

**Given** un nouvel Objectif alors qu'un Plan est déjà proposé
**When** le nouveau Plan est prêt
**Then** il remplace le précédent : un seul Plan proposé existe.

### Story 3.10: Refuser un Plan avec une Consigne

As a coureur,
I want dire ce qui ne va pas et obtenir une nouvelle version,
So that le Plan me ressemble sans que je le construise.

**Acceptance Criteria:**

**Given** un Plan proposé
**When** je touche « Refuser »
**Then** la sheet Consigne s'ouvre et « Régénérer » reste désactivé tant qu'elle est vide (FR6, UX-DR20).

**Given** la sheet Consigne et « Abandonner ce plan »
**When** je le touche
**Then** le Plan proposé est supprimé sans Consigne.

**Given** « moins de volume en semaine 3 »
**When** je régénère
**Then** une nouvelle version est produite avec la Consigne, les mêmes garde-fous et la même limite de tentatives.

**Given** plusieurs refus successifs
**When** une version est générée
**Then** les Consignes précédentes sont conservées.

**Given** une régénération en échec
**When** le cycle se termine
**Then** la version précédente reste proposée et je peux réessayer.

**Given** une sheet ouverte
**When** je la parcours au VoiceOver puis la ferme
**Then** le focus va à son titre, l'arrière-plan est inerte, puis le focus revient au bouton d'origine (UX-DR8, UX-DR48).

### Story 3.11: Accepter mon Plan

As a coureur,
I want valider le Plan en un tap, s'il est encore à jour,
So that je ne suive jamais un Plan périmé.

**Acceptance Criteria:**

**Given** un Plan proposé à jour
**When** je touche « Valider le plan »
**Then** il devient actif et la version des paramètres et le seuil utilisés sont figés avec lui (FR7, AR16).

**Given** une Séance passée, un garde-fou de sécurité franchi ou un constat d'arrêt changé
**When** j'ouvre ou valide le Plan
**Then** rien n'est activé, la raison s'affiche et « Régénérer » remplace « Valider le plan » (FR6, UX-DR19).

**Given** un Plan périmé
**When** je ne fais rien
**Then** aucune régénération ne part d'office.

**Given** deux validations envoyées en même temps
**When** elles arrivent au serveur
**Then** une seule aboutit et il n'existe qu'un Plan actif (AR21, AR22).

**Given** la maquette du Plan proposé et les textes « plus à jour »
**When** la story démarre
**Then** ils sont repris et validés par Badr (UX-DR45, UX-DR51).

### Story 3.12: Retrouver mon Plan dans intervals.icu

As a coureur,
I want que mon Plan accepté soit publié tout seul,
So that je n'aie rien à saisir.

**Acceptance Criteria:**

**Given** un Plan que j'accepte
**When** la publication s'exécute
**Then** toutes ses Séances arrivent dans intervals.icu avec leurs Blocs et cibles en valeurs absolues (FR9)
**And** la bannière rappelle d'ouvrir HealthFit (UX-DR42).

**Given** une modification du Plan
**When** elle est enregistrée
**Then** sa demande de publication l'est dans la même transaction, seule voie d'écriture vers intervals.icu (AR23).

**Given** un Plan déjà publié
**When** je touche « Resynchroniser »
**Then** aucune Séance n'est en double.

**Given** une panne ou un quota atteint
**When** la publication échoue
**Then** le Plan est conservé et Synchro affiche ⚠️, la cause et la dernière Séance publiée (FR10).

**Given** le VPS avant le lancement
**When** j'accepte un Plan d'essai
**Then** rien n'est écrit dans mon vrai compte et Synchro dit que la publication est désactivée, sans ⚠️ (AR59)
**And** « Resynchroniser » est désactivé, avec la raison.

**Given** AD-5 et l'outil de test de l'epic 1
**When** la story se termine
**Then** le réglage suit AD-5 (`PUBLICATION_ENABLED`, faux par défaut) et l'outil direct est retiré.

### Story 3.13: Voir ma Séance du jour et mon Plan actuel

As a coureur,
I want savoir en un coup d'œil quoi courir aujourd'hui,
So that je parte sans réfléchir.

**Acceptance Criteria:**

**Given** un Plan actif et une Séance aujourd'hui
**When** j'ouvre l'Accueil
**Then** une carte unique montre type, nom, but, chiffres, pourquoi et état « en attente de la course » (FR20).

**Given** un jour sans Séance
**When** j'ouvre l'Accueil
**Then** la carte « Repos » montre la prochaine Séance.

**Given** aucun Plan ou un Plan proposé seul
**When** j'ouvre l'Accueil ou le hub Plan
**Then** la carte correspond à l'état fourni par le serveur (AR38, UX-DR30).

**Given** le bouton calendrier
**When** je le touche
**Then** Plan actuel s'ouvre sur la semaine courante dépliée, avec volumes et repères (UX-DR22).

**Given** un Plan actif
**When** je regarde l'Accueil
**Then** le compte à rebours jusqu'à l'Objectif est affiché.

### Story 3.14: Comprendre une Séance avant de la courir

As a coureur,
I want lire le but, les sensations et les Blocs d'une Séance,
So that je sache quoi faire et pourquoi.

**Acceptance Criteria:**

**Given** une Séance à venir
**When** je l'ouvre
**Then** je vois but, sensations attendues, distance, durée et Blocs avec leur cible (FR21, UX-DR31).

**Given** un Bloc ciblé en FC
**When** il s'affiche
**Then** l'allure approximative figure en indication avec « ≈ ».

**Given** une Séance pas encore courue
**When** je l'ouvre
**Then** ni verdict ni « Mes notes » n'apparaissent.

**Given** VoiceOver
**When** il lit « ≈ 5:40 /km »
**Then** il dit « environ 5 minutes 40 par kilomètre » (UX-DR4).

**Given** la Séance du jour
**When** aucune Course n'est arrivée
**Then** le rappel HealthFit et « Rafraîchir » sont visibles.

### Story 3.15: Remplacer ou arrêter mon Plan

As a coureur,
I want changer d'Objectif ou arrêter proprement,
So that mon calendrier ne garde aucune Séance inutile.

**Acceptance Criteria:**

**Given** un Plan actif
**When** je valide un nouveau Plan
**Then** une confirmation explique que l'ancien sera annulé ; il ne change pas avant (FR7, UX-DR21).

**Given** cette confirmation acceptée
**When** le nouveau Plan s'active
**Then** l'ancien est annulé et ses Séances à venir sont retirées d'intervals.icu.

**Given** un Plan actif
**When** je touche « Arrêter le plan » et confirme
**Then** l'app récupère d'abord mes dernières Courses, puis annule le Plan.

**Given** intervals.icu indisponible
**When** j'arrête le Plan
**Then** l'arrêt a lieu quand même, et les suppressions partent au retour du service.

**Given** une erreur du serveur
**When** je confirme
**Then** l'app dit que rien n'a été enregistré et le Plan reste actif.

**Given** un Plan actif et un nouveau Plan proposé
**When** j'abandonne le Plan proposé
**Then** le Plan actif ne change pas (FR6).

**Given** un Plan arrêté
**When** j'ouvre l'Accueil ou le hub Plan
**Then** la carte « Plan arrêté » propose seulement « Définir un objectif », sans bouton vers un Bilan avant l'epic 5 (AR55).

### Story 3.16: Garder un Plan cohérent avec mon Profil

As a coureur,
I want que corriger mon seuil mette à jour mes allures,
So that mes Séances restent à mon niveau.

**Acceptance Criteria:**

**Given** un Plan actif
**When** je corrige mon Seuil d'allure
**Then** les Séances à partir de demain prennent les nouvelles allures et sont republiées (FR23, AR53).

**Given** cette correction
**When** elle s'applique
**Then** la Séance du jour, les cibles en FC et l'allure de course ne changent pas.

**Given** un Plan proposé en attente
**When** je corrige mon seuil
**Then** ses allures sont mises à jour sans appel au LLM.

**Given** un Plan actif
**When** je modifie mes disponibilités, ma sortie longue ou une indisponibilité
**Then** le Plan ne bouge pas et l'app dit que ce sera pris en compte à la prochaine révision (FR2).

**Given** des zones de FC modifiées dans intervals.icu
**When** la synchro les reçoit
**Then** Synchro l'indique sans alerte et les Séances existantes gardent leurs cibles.

### Story 3.17: Suivre le coût de l'IA

As a coureur,
I want voir ce que l'IA me coûte ce mois-ci,
So that je garde le budget sous contrôle.

**Acceptance Criteria:**

**Given** des appels au LLM ce mois-ci
**When** j'ouvre Profil
**Then** je vois mon prénom et le coût du mois en euros face au budget de 10 € (NFR4, UX-DR44).

**Given** plus de 80 % du budget
**When** j'ouvre Profil
**Then** un avertissement s'affiche, sans rien bloquer.

**Given** des tentatives échouées
**When** le coût est calculé
**Then** elles sont comptées.

**Given** un nouveau mois dans mon fuseau
**When** j'ouvre Profil
**Then** le compteur repart de zéro et l'historique des appels est conservé.

### Story 3.18: Juger la crédibilité du Plan

As a coureur,
I want comparer un Plan généré à l'un de mes anciens plans,
So that je sache s'il mérite que je le suive.

**Acceptance Criteria:**

**Given** aucun des deux plans encore lu
**When** je prépare le jugement
**Then** la grille est écrite d'abord : progressivité, sortie longue, place de l'intensité, récupération, réalisme (AR48).

**Given** mon vrai Profil sur le VPS, en validation d'essai
**When** je génère un Plan à date cible comparable
**Then** je le lis à côté de l'ancien et remplis la grille, sans l'accepter.

**Given** un Plan qui n'atteint pas ce seuil : 4 critères sur 5, sans défaut de sécurité
**When** je note les défauts
**Then** la génération est corrigée puis rejugée, 3 corrections au plus avant de revoir l'approche (AR63).

**Given** un Plan au moins aussi bon que l'ancien sur 4 critères sur 5, sans défaut de sécurité
**When** la story se termine
**Then** la décision est datée et l'epic 4 peut démarrer.

**Given** ce jugement
**When** il est archivé
**Then** aucune donnée réelle n'entre dans le dépôt.

## Epic 4: Comprendre chaque Course

Badr donne son Ressenti, puis lit le verdict par Bloc, l'avis de l'IA et ses données. À la fin de cet epic, il lance et court son premier Plan.

### Story 4.1: Retrouver ma Course sur la bonne Séance

As a coureur,
I want que ma Course soit rattachée toute seule à la Séance prévue,
So that je n'aie rien à relier à la main.

**Acceptance Criteria:**

**Given** une Séance aujourd'hui et une Course du même jour
**When** la synchro se termine
**Then** la Course est rattachée et la Séance devient réalisée (FR11, AR26).

**Given** deux Courses le même jour
**When** elles sont traitées
**Then** la plus longue est rattachée, même si elle arrive en second, et l'autre devient une Course libre.

**Given** une Course commencée à 23 h 30
**When** sa date est calculée
**Then** elle compte pour ce jour-là dans mon fuseau (AR18).

**Given** une Course sans Séance possible
**When** elle arrive
**Then** elle est enregistrée comme Course libre.

**Given** une Course de l'historique ou antérieure à la validation du Profil
**When** elle est traitée
**Then** elle ne demande ni rattachement ni Ressenti (FR12).

**Given** la même synchro lancée deux fois
**When** elle se termine
**Then** un seul rattachement existe.

**Given** une validation d'essai sur le VPS, publication désactivée
**When** je lance l'effacement de l'état d'essai, avant le déploiement de la story 4.2
**Then** la validation du Profil, les seuils, Plans, rattachements et demandes de publication d'essai sont effacés, l'historique importé et les coûts conservés, et le seuil réestimé (AR73)
**And** après une nouvelle validation d'essai, seules les Courses courues ensuite demandent un Ressenti.

**Given** la publication activée
**When** je lance cet effacement
**Then** il est refusé.

### Story 4.2: Donner mon Ressenti avant les chiffres

As a coureur,
I want dire comment j'ai senti ma Course en un tap,
So that les données n'influencent pas mon avis.

**Acceptance Criteria:**

**Given** une Course dont le rattachement est tranché
**When** la synchro se termine ou j'ouvre l'app
**Then** la sheet Ressenti s'ouvre avec 3 options et aucun chiffre (FR12, UX-DR32).

**Given** un Ressenti manquant
**When** n'importe quel écran ou appel lit cette Course
**Then** aucun de ses chiffres n'est renvoyé, et records, volumes et tendances du Profil l'ignorent jusque-là (FR3)
**And** un test couvre tous les accès concernés (AR27).

**Given** la sheet ouverte
**When** je glisse, touche le voile ou tape dans les 500 premières millisecondes
**Then** elle reste ouverte et rien n'est choisi.

**Given** un choix envoyé
**When** il est enregistré
**Then** il ne peut plus être modifié, même par un double envoi.

**Given** un envoi impossible
**When** l'erreur arrive
**Then** « Réessayer » et « Plus tard » apparaissent, et les chiffres restent masqués.

**Given** plusieurs Courses en attente
**When** j'ouvre l'app
**Then** une sheet s'ouvre par Course, de la plus ancienne à la plus récente (UX-DR9).

**Given** un Ressenti déjà posé sur la Course rattachée
**When** une Course plus longue arrive le même jour
**Then** le rattachement ne change plus, et la nouvelle devient une Course libre (FR11).

### Story 4.3: Confirmer un rattachement incertain

As a coureur,
I want répondre à une seule question quand l'app hésite,
So that mes Courses décalées comptent quand même.

**Acceptance Criteria:**

**Given** une Course la veille ou le lendemain d'une Séance non réalisée
**When** elle arrive
**Then** la sheet demande « C'est ta séance de … ? », sans chiffre, avant le Ressenti (FR11, UX-DR33).

**Given** deux Séances possibles
**When** la question est choisie
**Then** seule celle de la veille est proposée.

**Given** une Course du jour de moins de la moitié de la distance prévue
**When** elle arrive
**Then** l'app demande si c'est la Séance, en disant qu'elle est bien plus courte.

**Given** « Oui, c'est elle »
**When** je le touche
**Then** la Séance devient réalisée ; si elle était prévue demain, elle est retirée du calendrier.

**Given** « Non, course libre »
**When** je le touche
**Then** la Séance garde son état
**And** dans les deux cas, le Ressenti s'ouvre ensuite.

### Story 4.4: Voir si j'ai respecté chaque Bloc

As a coureur,
I want comparer le prévu et le réalisé Bloc par Bloc,
So that je sache précisément où j'ai tenu ou lâché.

**Acceptance Criteria:**

**Given** un Bloc en allure cible 4:00–4:10
**When** sa moyenne ajustée à la pente est 4:15
**Then** il est respecté ; à 4:16, il est hors cible (FR13).

**Given** un Bloc en FC
**When** 80 % de sa durée est dans la zone
**Then** il est respecté ; au-delà de 60 min, seuls ses deux premiers tiers comptent.

**Given** un Bloc en FC de moins de 5 min
**When** il est évalué
**Then** il s'affiche « non jugé » et sort de la note.

**Given** 4 Blocs respectés sur 5 jugés
**When** la note est calculée
**Then** elle vaut 80 % et la Séance est « respectée ».

**Given** un nombre de laps différent du nombre de Blocs, ou aucun Bloc jugeable
**When** la Séance s'affiche
**Then** l'analyse est globale, sans verdict par Bloc, et l'app dit pourquoi (UX-DR36).

**Given** une Course sans GAP ou sans température
**When** elle s'affiche
**Then** l'allure brute ou l'absence de température est signalée.

**Given** chaque verdict
**When** il s'affiche
**Then** il porte un mot et une icône, jamais une couleur seule.

**Given** un Bloc en allure cible 4:00–4:10
**When** sa moyenne ajustée est 3:54
**Then** il est hors cible : trop rapide compte aussi.

**Given** une FC qui monte sur le dernier tiers d'une sortie longue
**When** la Séance s'affiche
**Then** cette dérive est indiquée comme normale et ne pénalise pas le verdict.

### Story 4.5: Lire mes données essentielles

As a coureur,
I want voir un chiffre principal et deux secondaires adaptés à la Séance,
So that je me fasse mon propre avis.

**Acceptance Criteria:**

**Given** un type de Séance ou une Course libre
**When** j'ouvre « Tes données »
**Then** les chiffres suivent la table par type (FR14, UX-DR35).

**Given** une tendance pas encore livrée ou impossible à calculer
**When** les chiffres s'affichent
**Then** l'allure moyenne la remplace.

**Given** chaque chiffre affiché
**When** les tests tournent
**Then** un test le recalcule depuis une Course synthétique (NFR3, NFR8).

**Given** l'écran de la Séance
**When** je le parcours
**Then** « Tes données » est séparé de l'avis de l'IA et propose « Voir dans intervals.icu ».

**Given** puissance, VO2max ou VFC présentes dans l'activité
**When** les chiffres sont choisis
**Then** elles n'apparaissent jamais (NFR10).

### Story 4.6: Lire mon état du jour

As a coureur,
I want voir ce que disent ensemble ma Conformité et mon Ressenti,
So that je sache si je progresse ou si je fatigue.

**Acceptance Criteria:**

**Given** un Ressenti posé et une Conformité évaluable
**When** l'état du jour est lu
**Then** il correspond à l'une des 6 cases de la Matrice et il est transmis à l'IA comme un fait (FR15).

**Given** une Course sans Conformité évaluable
**When** l'état s'affiche
**Then** il montre le Ressenti seul, « non comparé au plan ».

**Given** une Séance respectée et un Ressenti 🥵
**When** l'état s'affiche
**Then** il indique « à la limite, à surveiller ».

**Given** l'état du jour
**When** il est calculé
**Then** il ne modifie jamais le Plan.

**Given** un Ressenti manquant
**When** j'ouvre la Course
**Then** aucun état n'est affiché.

### Story 4.7: Lire l'avis de l'IA

As a coureur,
I want recevoir un avis concret sur ma Course,
So that je sache quoi garder et quoi améliorer.

**Acceptance Criteria:**

**Given** un Ressenti posé
**When** l'analyse démarre
**Then** « Analyse en cours… » s'affiche, et les données restent lisibles dessous (UX-DR34).

**Given** une réponse valide
**When** elle s'affiche
**Then** elle contient exactement un point fort, un point à améliorer et une suite, reliés à la Séance, au Plan et à l'Objectif (FR14).

**Given** une Séance non respectée
**When** l'avis s'affiche
**Then** il dit ce qui a manqué et comment faire mieux.

**Given** un nombre absent des faits ou un compliment sans chiffre
**When** la réponse est vérifiée
**Then** elle est rejetée, 3 tentatives au plus et 90 s en tout (NFR9).

**Given** une Course libre ou sans Plan actif
**When** l'avis est généré
**Then** il est global, sans rôle dans le Plan ni Objectif.

### Story 4.8: Relancer ou arrêter une analyse

As a coureur,
I want décider quoi faire quand l'avis échoue,
So that je ne reste jamais bloqué.

**Acceptance Criteria:**

**Given** une panne
**When** le cycle échoue
**Then** l'app affiche l'erreur d'analyse avec « Relancer » et « Arrêter l'analyse » (FR14).

**Given** 3 réponses rejetées
**When** le cycle se termine
**Then** « avis indisponible » s'affiche, et données et Conformité restent visibles.

**Given** un Plan actif et moins de 2 relances
**When** je touche « Relancer »
**Then** un nouveau cycle démarre et son coût est compté.

**Given** 2 relances faites ou aucun Plan actif
**When** l'avis est en échec
**Then** « Relancer » n'apparaît plus.

**Given** « Arrêter l'analyse »
**When** je le touche
**Then** l'état devient « avis indisponible ».

### Story 4.9: Voir mon Plan avancer avec le temps

As a coureur,
I want que les Séances passées et la fin du Plan soient constatées sans reproche,
So that mon Plan reste fidèle à la réalité.

**Acceptance Criteria:**

**Given** une Séance d'hier sans Course
**When** la synchro réussit
**Then** elle devient manquée, en badge neutre, et le Plan ne bouge pas (FR18).

**Given** une synchro en échec
**When** le jour change
**Then** aucune Séance ne devient manquée avant la prochaine synchro réussie (AR25).

**Given** une Séance manquée
**When** sa Course arrive plus tard et je confirme le rattachement
**Then** elle devient réalisée tant que le Plan est actif.

**Given** la dernière Séance passée
**When** le lendemain arrive
**Then** le Plan devient terminé et l'Accueil propose « Définir un objectif » (FR7, AR50, AR55).

**Given** la synchro relancée plusieurs fois
**When** elle se termine
**Then** le résultat est le même.

### Story 4.10: Être averti d'une Séance devenue trop longue

As a coureur,
I want voir quand une Séance proche dépasse mon plafond,
So that je puisse lever le pied moi-même.

**Acceptance Criteria:**

**Given** une sortie longue manquée
**When** une Séance des 7 prochains jours dépasse alors 115 %
**Then** elle porte ⚠️ et l'écart en une ligne, sans proposition (FR18).

**Given** une Séance qui ne dépasse plus le plafond
**When** la synchro passe
**Then** le ⚠️ disparaît.

**Given** une Séance manquée sans plafond franchi
**When** la synchro passe
**Then** aucun avertissement n'apparaît.

**Given** un écart qui dépend d'une Course sans Ressenti
**When** le message s'affiche
**Then** il nomme la règle sans donner le chiffre (AR27).

### Story 4.11: Annuler une Séance

As a coureur,
I want annuler une Séance que je ne peux pas courir,
So that ma montre et mon Plan restent à jour.

**Acceptance Criteria:**

**Given** une Séance à venir sans Course
**When** je touche « Annuler la séance »
**Then** une confirmation simple nomme la Séance (FR17, AR46).

**Given** cette confirmation acceptée
**When** l'annulation s'enregistre
**Then** la Séance est annulée avec sa raison et retirée d'intervals.icu.

**Given** une annulation qui rend une autre Séance trop longue
**When** elle est enregistrée
**Then** seul le ⚠️ s'affiche.

**Given** une Course arrivée entre-temps pour cette Séance
**When** je confirme
**Then** l'annulation est refusée et l'écran se met à jour.

**Given** une Course courue le jour d'une Séance annulée
**When** elle arrive
**Then** elle est traitée comme Course libre.

### Story 4.12: Retrouver mes Courses et ma semaine

As a coureur,
I want revoir mes derniers Feedbacks et ma progression,
So that je suive ma semaine en un coup d'œil.

**Acceptance Criteria:**

**Given** un Feedback disponible
**When** j'ouvre l'Accueil
**Then** « Dernier feedback » mène au détail de la Course (FR20, UX-DR29, AR56).

**Given** une semaine de 4 Séances dont 2 réalisées
**When** j'ouvre l'Accueil
**Then** la progression montre 2 segments allumés sur 4.

**Given** une Course libre cette semaine
**When** j'ouvre Plan actuel
**Then** elle figure à sa date avec son badge, sans compter dans la progression.

**Given** aucun Plan actif
**When** une Course libre arrive
**Then** son détail reste accessible depuis « Dernier feedback ».

**Given** une Course sans Ressenti
**When** elle apparaît dans une liste
**Then** elle affiche « Ressenti à donner », sans chiffre.

**Given** une Séance dans n'importe quel état
**When** elle s'affiche dans une liste ou son détail
**Then** son badge porte le mot de l'état, et « manquée » comme « annulée » restent neutres (UX-DR39).

### Story 4.13: Juger les avis sur mes Courses passées

As a coureur,
I want noter les avis de l'IA sur une dizaine de mes vraies Courses,
So that je sache s'ils m'aident avant de m'en servir.

**Acceptance Criteria:**

**Given** une dizaine de Courses structurées et leur prévu ressaisi
**When** le rejeu tourne sur le VPS
**Then** il utilise les mêmes calculs et le même cycle d'avis que l'app (AR49).

**Given** les Courses rejouées
**When** les avis sont produits
**Then** ils suivent l'ordre chronologique, avec un Ressenti que je donne de mémoire pour l'essai seulement (AR66).

**Given** chaque avis
**When** je le lis
**Then** je note justesse, utilité et répétition, et je vérifie ses chiffres.

**Given** un seul chiffre faux, ou moins de 8 avis sur 10 jugés utiles et non répétitifs
**When** le rapport est lu
**Then** l'avis est corrigé puis rejoué avant le lancement.

**Given** la fin de l'essai
**When** les données sont rangées
**Then** aucune n'entre dans le dépôt ni dans mes vrais Ressentis.

### Story 4.14: Ne jamais perdre mes données

As a coureur,
I want que mes données soient sauvegardées et restaurables,
So that une panne n'efface pas mon histoire.

**Acceptance Criteria:**

**Given** la nuit
**When** la sauvegarde tourne
**Then** état, catalogue et fichiers forment un lot cohérent, chiffré avant l'envoi et gardé 30 jours (AR41, AR57).

**Given** une sauvegarde en échec
**When** j'ouvre Synchro
**Then** le volet sauvegarde affiche ⚠️ et la cause (FR10).

**Given** une sauvegarde récente
**When** je la restaure sur une instance vierge
**Then** mon Profil, mes Plans et mes Courses sont retrouvés à l'identique (AR43).

**Given** la clé de chiffrement
**When** le serveur est perdu
**Then** elle reste disponible hors du serveur et du fournisseur de stockage.

**Given** la maintenance hebdomadaire
**When** elle tourne
**Then** elle ne croise ni synchro ni sauvegarde.

### Story 4.15: Vérifier que tout est prêt pour le lancement

As a coureur,
I want contrôler serveur, sauvegardes et temps de réponse,
So that je ne commence pas mon Plan sur une base fragile.

**Acceptance Criteria:**

**Given** le VPS
**When** je mesure les temps
**Then** Feedback sous 30 s, Plan sous 2 min, question du Ressenti sous 30 s, et échecs affichés à 90 s et 5 min (NFR9, AR43).

**Given** une restauration réussie et une CI verte
**When** je vérifie la porte
**Then** le lancement est autorisé ; sinon, il attend.

**Given** la décision sur DuckDB 2.0, prise au plus tard fin février 2027
**When** je prépare le lancement
**Then** la migration est faite avec une sauvegarde préalable, ou son report est réexaminé et noté avec sa raison et une nouvelle date (AR68).

**Given** un contrôle en échec
**When** le rapport se termine
**Then** il nomme ce qui bloque, et le lancement attend sa correction.

### Story 4.16: Lancer mon premier Plan

As a coureur,
I want passer de l'essai à l'usage réel en sécurité,
So that je coure enfin un Plan créé par mon application.

**Acceptance Criteria:**

**Given** mon vrai compte sur le VPS et le semi-marathon de fin avril 2027 comme Objectif
**When** je lance la procédure
**Then** l'état d'essai, Ressentis et Feedbacks compris, est effacé par l'outil de la story 4.1, l'historique et les coûts conservés, le seuil réestimé, le Profil validé, puis la publication activée (AR51, AR60, AR64, AR73).

**Given** moins de 14 jours depuis ma première Course après un arrêt
**When** je veux lancer
**Then** l'app donne la date à partir de laquelle la génération redevient possible (AR54).

**Given** le premier Plan accepté
**When** il est publié
**Then** sa première Séance arrive sur ma montre
**And** la règle d'usage est affichée (AR61) : « malade : annuler, blessé : arrêter » au lancement, puis, depuis les epics 6 et 7, « Malade ou blessé : passe par « Empêchement », ton plan s'adapte ».

### Story 4.17: Visualiser ma Course

As a coureur,
I want voir un graphe simple de ma Course,
So that je repère d'un regard ce qui s'est passé.

**Acceptance Criteria:**

**Given** un fractionné
**When** j'ouvre son détail
**Then** un graphe montre l'allure de chaque répétition et la zone cible, avec « ✗ » pour celles hors cible (FR14, UX-DR37).

**Given** une sortie longue
**When** j'ouvre son détail
**Then** deux graphes s'empilent, FC puis allure.

**Given** un autre type de Course
**When** j'ouvre son détail
**Then** le graphe suit la table par type.

**Given** VoiceOver
**When** il atteint le graphe
**Then** il lit un résumé avec les bornes, la cible et les écarts (UX-DR47).

**Given** des données manquantes
**When** le graphe se prépare
**Then** un message remplace une courbe trompeuse.

### Story 4.18: Suivre mes tendances de fond

As a coureur,
I want voir ma FC à allure comparable et mon découplage,
So that je mesure mes progrès au-delà d'une Course.

**Acceptance Criteria:**

**Given** un footing et assez d'historique
**When** j'ouvre « Tes données »
**Then** la FC à allure comparable s'affiche avec la mention « tendance » (FR14).

**Given** une sortie longue
**When** j'ouvre « Tes données »
**Then** le découplage allure / FC s'affiche avec la même mention.

**Given** une de ces tendances
**When** un verdict, la Matrice ou un garde-fou est calculé
**Then** elle n'y entre jamais, et la CI le vérifie (AR20).

**Given** un historique insuffisant
**When** la tendance est demandée
**Then** l'allure moyenne la remplace.

### Story 4.19: Garder une note sur ma Course

As a coureur,
I want écrire une note personnelle,
So that je retienne ce que les chiffres ne disent pas.

**Acceptance Criteria:**

**Given** une Course, planifiée ou libre
**When** j'écris dans « Mes notes » et quitte le champ
**Then** la note est enregistrée (FR14, UX-DR38).

**Given** une note
**When** un avis est généré ou un log est écrit
**Then** elle n'y figure jamais (AR32).

**Given** l'app hors ligne
**When** j'ouvre la Course
**Then** la note est lisible et le champ désactivé avec sa raison.

**Given** un enregistrement en échec
**When** l'erreur arrive
**Then** mon texte reste à l'écran et je peux réessayer.

## Epic 5: Viser une Épreuve, clore un Plan et enchaîner

Badr prépare une Épreuve avec affûtage, lit le Bilan de son Plan, et le Plan suivant part de ce Bilan.

### Story 5.1: Viser une Épreuve

As a coureur,
I want choisir une compétition comme Objectif,
So that mon Plan m'amène jusqu'à la ligne de départ.

**Acceptance Criteria:**

**Given** Nouvel Objectif
**When** je l'ouvre
**Then** « C'est une épreuve » est choisi par défaut et « Date cible » reste possible (FR4).

**Given** une Épreuve
**When** le Plan est généré
**Then** l'application pose elle-même une Séance « Épreuve » à sa date, avec sa distance et l'allure de course (FR5, FR9).

**Given** une réponse du LLM qui place une Séance ce jour-là
**When** elle est vérifiée
**Then** elle est rejetée.

**Given** cette Séance
**When** les garde-fous s'exécutent
**Then** elle échappe au plafond, au volume, à la bande, aux jours disponibles et au nombre maximal de Séances
**And** elle ne sert jamais de référence aux suivantes.

**Given** la Séance « Épreuve »
**When** je l'ouvre
**Then** elle porte son badge et ne peut pas être annulée seule.

**Given** une date cible
**When** le Plan est généré
**Then** aucune Séance spéciale ni exemption n'existe.

**Given** les maquettes de l'Épreuve
**When** la story démarre
**Then** elles sont complétées et validées (UX-DR51).

### Story 5.2: Arriver frais le jour J

As a coureur,
I want que mon Plan se termine par un affûtage,
So that je sois reposé sans perdre mon niveau.

**Acceptance Criteria:**

**Given** un Objectif avec Épreuve
**When** le Plan est généré
**Then** son volume baisse de 41 à 60 % sur les 2 dernières semaines, 3 pour la plage de distance du marathon (paramètres), avec intensité et fréquence maintenues (FR5).

**Given** un Plan sans affûtage conforme
**When** il est vérifié
**Then** il est rejeté en nommant ce garde-fou.

**Given** la durée d'affûtage
**When** elle est choisie
**Then** elle vient d'un paramètre par plage de distance, jamais d'une règle propre au marathon (AR35).

**Given** les semaines d'affûtage
**When** elles s'affichent
**Then** elles portent le repère « affûtage » et sont exclues de la bande d'intensités.

### Story 5.3: Courir mon Épreuve

As a coureur,
I want voir mon chrono face à celui que je visais,
So that je sache si j'ai atteint mon but.

**Acceptance Criteria:**

**Given** une Course le jour de l'Épreuve
**When** elle arrive
**Then** elle est rattachée à l'Épreuve ; une Course de la veille ou du lendemain ne l'est jamais (FR11).

**Given** mon Ressenti posé
**When** j'ouvre le détail
**Then** je vois chrono visé et chrono réalisé « à ta montre », sans Conformité ni note (FR13).

**Given** l'Épreuve passée sans Course
**When** j'ouvre l'Accueil
**Then** « J'attends ta dernière course » s'affiche 3 jours au plus, avec « Rafraîchir » et « Définir un objectif » (FR7, FR20, UX-DR30).

**Given** une Course arrivée le jour de l'Épreuve
**When** la synchro du lendemain passe
**Then** le Plan devient terminé.

**Given** une Course arrivée plus tard, ou 3 jours écoulés sans elle
**When** la synchro passe
**Then** le Plan devient terminé aussitôt ; sans Course, l'Épreuve devient manquée.

**Given** un nouveau Plan validé pendant l'attente
**When** il s'active
**Then** l'ancien est terminé, pas annulé.

### Story 5.4: Lire le Bilan de mon Plan

As a coureur,
I want voir tout mon Plan résumé sur un écran,
So that je comprenne ce que j'ai accompli.

**Acceptance Criteria:**

**Given** un Plan terminé ou annulé, dont toutes les Courses ont leur Ressenti
**When** le Bilan est calculé
**Then** il est figé une seule fois, sans IA (FR8, AR28).

**Given** un Ressenti manquant
**When** j'ouvre le Bilan
**Then** il me demande d'abord ce Ressenti.

**Given** le Bilan
**When** je l'ouvre
**Then** je vois chrono, volume, Séances, Conformité, CTL « indicative », records et Ressentis (UX-DR28).

**Given** un Plan arrêté
**When** le volume prévu est calculé
**Then** il s'arrête à la date d'arrêt et exclut les Séances annulées, comptées à part avec leur raison.

**Given** des Courses libres ou non évaluables
**When** le Bilan est calculé
**Then** les premières ont leur ligne, et les secondes sont comptées hors de la moyenne.

**Given** une date cible sans effort sur la distance
**When** le chrono s'affiche
**Then** il indique « pas de chrono ».

**Given** un arrêt pendant une panne d'intervals.icu
**When** le Bilan est calculé
**Then** il porte sur les Courses reçues et le dit.

**Given** aucun Plan proposé, actif ou suspendu
**When** j'ouvre le hub Plan ou l'Accueil
**Then** « Bilan de ton plan » ou « Voir ton bilan » mène au dernier Bilan (UX-DR6).

### Story 5.5: Revoir mes anciens Plans

As a coureur,
I want retrouver chaque Plan et son Bilan,
So that je voie mon histoire d'entraînement.

**Acceptance Criteria:**

**Given** des Plans terminés ou annulés
**When** j'ouvre Plan › Historique
**Then** ils sont listés du plus récent au plus ancien, avec dates, durée et état (FR8, UX-DR28).

**Given** une ligne
**When** je la touche
**Then** son Bilan s'ouvre.

**Given** aucun Plan clos
**When** j'ouvre l'Historique
**Then** l'état vide validé s'affiche.

**Given** des Plans clos avant cette livraison
**When** elle est déployée
**Then** leur Bilan est calculé une fois, avec les paramètres du Plan (AR55).

### Story 5.6: Enchaîner sur un Plan qui se souvient

As a coureur,
I want que mon prochain Plan parte de mon dernier Bilan,
So that chaque Plan prolonge le précédent.

**Acceptance Criteria:**

**Given** un Bilan figé
**When** je génère un nouveau Plan
**Then** ses faits de décision sont lus et la raison les cite en une ligne (FR3, FR5, SM-6).

**Given** un Plan encore actif
**When** je prépare le suivant
**Then** un Bilan provisoire à la date du jour est utilisé, sans être enregistré.

**Given** un Ressenti manquant
**When** je demande la génération
**Then** elle attend ce Ressenti et me le demande.

**Given** la CTL
**When** la génération décide
**Then** elle n'est transmise que comme contexte et n'influence aucune règle (NFR10).

**Given** un premier Plan sans Bilan
**When** il est généré
**Then** sa raison n'invente aucune référence.

### Story 5.7: Comparer l'application à mon ancienne méthode

As a coureur,
I want mesurer honnêtement la qualité d'un Plan avec Épreuve,
So that je sache si l'application remplace ma routine.

**Acceptance Criteria:**

**Given** mon ancien plan de semi-marathon, fait avec l'ancienne méthode
**When** le test est préparé
**Then** la grille est fixée avant de lire les deux plans (SM-5).

**Given** le même Objectif et la date de départ de ce plan
**When** un script génère le Plan de l'application
**Then** il fixe le jour courant à cette date, ignore les Courses suivantes et réutilise les calculs de l'application, sans rien enregistrer
**And** les deux plans sont comparés côte à côte et notés.

**Given** un Plan moins crédible
**When** la grille est lue
**Then** chaque défaut devient une correction de la génération, puis le test est refait.

**Given** le résultat
**When** il est archivé
**Then** il est daté et ne met aucune donnée réelle dans le dépôt.

### Story 5.8: Faire le point après mon premier Plan

As a coureur,
I want dire ce que l'usage m'a appris,
So that la suite réponde à mes vrais besoins.

**Acceptance Criteria:**

**Given** le premier Plan suivi depuis environ 3 semaines, ou arrêté après au moins 2 semaines courues
**When** la pause commence
**Then** j'écris ce qui a servi, agacé et manqué ; sinon, un autre Plan est d'abord lancé (AR52, AR62).

**Given** le premier Plan
**When** je le relis
**Then** chaque recours à une IA externe ou à Strava a été noté et est examiné (AR67).

**Given** mes réponses
**When** les epics 6 à 8 sont relus
**Then** chaque story est gardée, changée ou retirée avant leur développement.

**Given** cette revue faite
**When** la pause se termine
**Then** la décision est écrite et l'epic 6 peut démarrer.

## Epic 6: Adapter mon Plan sans le refaire

Badr déplace ou modifie une Séance, demande un changement à l'IA, ou déclare un empêchement ou une maladie, sans franchir les garde-fous de sécurité.

### Story 6.1: Déplacer une Séance

As a coureur,
I want changer le jour d'une Séance,
So that mon Plan suive ma vraie semaine.

**Acceptance Criteria:**

**Given** une Séance à venir sans Course
**When** j'ouvre Modifier › Déplacer
**Then** je vois les jours possibles fournis par le serveur, et deux flèches changent de semaine (FR22, UX-DR23).

**Given** un jour passé, occupé, aujourd'hui ou à partir de la date de l'Objectif
**When** les jours s'affichent
**Then** il est grisé avec sa raison.

**Given** l'Épreuve, une Séance passée ou déjà rattachée
**When** je choisis quoi déplacer
**Then** elle n'est pas proposée.

**Given** un déplacement qui fait franchir un plafond de sécurité
**When** je le choisis
**Then** « Enregistrer » est désactivé et le garde-fou est nommé avec l'écart (UX-DR24).

**Given** un volume hebdomadaire dépassé ou un jour hors de mes habitudes
**When** je l'enregistre
**Then** un avertissement ou une information s'affiche, sans bloquer
**And** mon Profil ne change pas.

**Given** un déplacement enregistré
**When** la publication passe
**Then** la Séance quitte son ancienne date sans doublon ; en cas d'échec, la modification reste et Synchro affiche ⚠️.

**Given** la maquette de « Déplacer »
**When** la story démarre
**Then** les flèches de semaine y sont ajoutées et validées (UX-DR51).

### Story 6.2: Modifier une Séance à la main

As a coureur,
I want changer distance, type ou intensité,
So that la Séance corresponde à ce que je veux faire.

**Acceptance Criteria:**

**Given** une Séance modifiable
**When** j'ouvre Modifier à la main
**Then** l'intensité se choisit dans une liste nommée, avec la cible obtenue, jamais en valeur libre (FR22).

**Given** une hausse qui franchit un plafond
**When** je la saisis
**Then** elle est refusée en direct, avec l'écart.

**Given** une baisse de distance ou d'intensité
**When** je l'enregistre
**Then** elle n'est jamais refusée.

**Given** un changement de type
**When** je l'enregistre
**Then** les Blocs sont reconstruits par le même constructeur et le but suit le nouveau type.

**Given** un Plan modifié ailleurs entre-temps
**When** j'enregistre
**Then** les garde-fous sont revérifiés et rien n'est enregistré s'ils échouent.

**Given** toute modification de ma part
**When** elle est enregistrée
**Then** elle est comptée à part des Ajustements (SM-C1).

**Given** une modification qui dépasse seulement le volume hebdomadaire
**When** je la saisis
**Then** un avertissement nomme l'écart et la semaine de référence, et « Enregistrer » reste actif.

### Story 6.3: Gérer un empêchement de dernière minute

As a coureur,
I want annuler ou déplacer ma Séance en deux taps,
So that un imprévu ne me coûte pas mon Plan.

**Acceptance Criteria:**

**Given** la Séance du jour non réalisée ou Plan actuel
**When** je touche « Empêchement » puis « Dernière minute »
**Then** la question nomme la Séance visée et propose annuler ou déplacer (FR17, UX-DR25).

**Given** ma réponse
**When** la proposition s'affiche
**Then** elle montre son pourquoi et les Séances touchées, avant et après (FR19, UX-DR26).

**Given** « Confirmer »
**When** je le touche
**Then** le Plan est modifié puis republié.

**Given** « Refuser »
**When** je le touche
**Then** le Plan reste inchangé.

**Given** l'Épreuve comme prochaine Séance
**When** je choisis « Dernière minute »
**Then** rien n'est proposé pour elle.

**Given** cette story livrée
**When** j'ouvre la Séance visée par « Dernière minute »
**Then** ce parcours remplace l'annulation simple de l'epic 4
**And** les autres Séances à venir, hors Épreuve, gardent l'annulation simple de la story 4.11.

### Story 6.4: Décider plus tard d'une proposition

As a coureur,
I want fermer une proposition et y revenir,
So that je ne décide pas dans la précipitation.

**Acceptance Criteria:**

**Given** une proposition ouverte
**When** je touche « Décider plus tard »
**Then** elle ne se rouvre pas seule, et l'Accueil affiche « Proposition en attente » avec son sujet (FR20, UX-DR29).

**Given** un empêchement proposé aujourd'hui
**When** minuit passe dans mon fuseau
**Then** il expire, et confirmer trop tard le dit sans rien changer (FR19).

**Given** un Plan modifié depuis
**When** je confirme
**Then** la proposition recalculée est montrée avant d'être appliquée (AR21).

**Given** plusieurs propositions
**When** j'ouvre l'app
**Then** une seule s'affiche, selon l'ordre de priorité, et jamais pendant une saisie (UX-DR8, UX-DR9).

**Given** un Ressenti ou un rattachement en attente
**When** j'ouvre l'app
**Then** il passe avant toute proposition.

### Story 6.5: Adapter mon Plan quand je suis malade

As a coureur,
I want que l'application allège ou arrête mes Séances,
So that je guérisse sans tout recalculer.

**Acceptance Criteria:**

**Given** « Malade »
**When** je le choisis
**Then** une question porte sur la fièvre ou les symptômes sous le cou, et les signaux d'alarme s'affichent avant les boutons (FR17).

**Given** « Oui » le 14
**When** la proposition s'affiche
**Then** les Séances du 14 au 18 sont annulées, la reprise commence le 19 par paliers d'au moins 48 h, et la normale revient le 24.

**Given** « Non »
**When** la proposition s'affiche
**Then** la Séance du jour est raccourcie d'un tiers en footing ou annulée au choix, puis l'endurance seule dure jusqu'à J5.

**Given** la proposition
**When** je la lis
**Then** sa date de fin est affichée et aucun texte ne pose de diagnostic.

**Given** un protocole en cours
**When** je redéclare « Malade »
**Then** le nouveau remplace l'ancien, sans s'ajouter.

**Given** une maladie qui touche l'Épreuve
**When** la proposition s'affiche
**Then** l'Épreuve peut être annulée.

**Given** une génération pendant la maladie
**When** elle démarre
**Then** elle tient compte du protocole en cours.

### Story 6.6: Raccourcir une sortie devenue trop longue

As a coureur,
I want recevoir une seule proposition de réduction,
So that je reprenne sans risque après une sortie manquée.

**Acceptance Criteria:**

**Given** une Séance des 7 prochains jours au-dessus du plafond
**When** la synchro se termine
**Then** une seule proposition ramène au plafond toutes les Séances suivantes concernées, jamais l'Épreuve (FR18).

**Given** « Confirmer »
**When** je le touche
**Then** les Séances sont réduites et republiées, sans régénération.

**Given** « Refuser »
**When** je le touche
**Then** les Séances gardent ⚠️ et l'écart, et cette proposition ne revient plus.

**Given** une annulation ou un allègement qui provoque le dépassement
**When** il est proposé
**Then** sa proposition contient déjà ces réductions (FR19).

**Given** le plafond de nouveau respecté
**When** j'ouvre la proposition
**Then** elle n'est plus à confirmer.

**Given** la maquette et le texte « plafond dépassé »
**When** la story démarre
**Then** ils sont validés par Badr (UX-DR45, UX-DR51).

**Given** une proposition de réduction laissée en attente
**When** minuit passe
**Then** elle n'expire pas et sera revérifiée à la confirmation (FR19).

### Story 6.7: Demander un changement à l'IA

As a coureur,
I want décrire en une phrase ce que je veux changer,
So that je modifie une semaine sans manipuler chaque Séance.

**Acceptance Criteria:**

**Given** « réduis la semaine 6 »
**When** j'envoie la demande
**Then** « Je regarde ta semaine… » s'affiche, puis une proposition avec son pourquoi (FR22).

**Given** plusieurs semaines, un ajout ou une suppression, un changement d'Objectif ou une phrase ambiguë
**When** la réponse arrive
**Then** un texte propre à ce cas dit où aller, rien ne change et aucune tentative n'est comptée.

**Given** une réponse qui franchit un garde-fou de sécurité
**When** elle est vérifiée
**Then** elle est rejetée ; après 3 échecs, le garde-fou est nommé et « Modifier à la main » proposé.

**Given** la sheet fermée pendant l'attente
**When** la réponse arrive
**Then** elle est en « Proposition en attente » jusqu'à la fin du jour.

**Given** une Séance visée modifiée entre-temps
**When** je confirme
**Then** la demande est à refaire et le Plan ne change pas.

**Given** une panne
**When** elle survient
**Then** ma phrase est conservée et « Réessayer » s'affiche.

## Epic 7: Reprendre après une blessure ou un arrêt

Badr met son Plan en pause, le revoit ou le reprend en douceur, avec des allures et un volume adaptés à l'arrêt.

### Story 7.1: Déclarer une blessure

As a coureur,
I want que l'application réagisse selon ma douleur,
So that je ne m'aggrave pas.

**Acceptance Criteria:**

**Given** « Blessé »
**When** je le choisis
**Then** une seule question propose « Forte ou gênante », « Légère » et « Autre », avec les critères de chacune (FR17).

**Given** « Légère »
**When** la proposition s'affiche
**Then** elle réduit les Séances de 30 %, sans intensité, pendant 7 jours, avec la date de fin.

**Given** « Forte ou gênante »
**When** je confirme
**Then** le Plan est suspendu, ses Séances à venir sont retirées d'intervals.icu et l'app conseille de consulter.

**Given** « Autre »
**When** je choisis
**Then** je peux suspendre ou annuler le Plan.

**Given** une douleur qui dure
**When** je redéclare « Blessé »
**Then** le nouveau protocole remplace l'ancien.

**Given** tous les textes
**When** je les lis
**Then** aucun ne nomme de pathologie.

### Story 7.2: Vivre avec un Plan en pause

As a coureur,
I want voir clairement que mon Plan attend,
So that je me soigne sans pression.

**Acceptance Criteria:**

**Given** un Plan suspendu
**When** j'ouvre l'Accueil ou Plan actuel
**Then** « Plan en pause » et sa raison s'affichent, sans Séance du jour (FR20, UX-DR30).

**Given** un Plan suspendu
**When** j'ouvre ses actions
**Then** seuls « Nouvel objectif » et « Arrêter le plan » sont proposés, puis « Reprendre » dès sa livraison.

**Given** une blessure sérieuse en cours
**When** j'ouvre Nouvel Objectif
**Then** un rappel de consulter s'affiche, sans bloquer.

**Given** une génération pendant la blessure
**When** elle démarre
**Then** elle tient compte de l'Imprévu en cours (FR5).

**Given** la date de l'Objectif dépassée
**When** la synchro passe
**Then** le Plan est annulé, son Bilan est calculé et l'Accueil le dit (FR7).

### Story 7.3: Demander et relire une nouvelle version de mon Plan

As a coureur,
I want demander une nouvelle version de la suite,
So that mon Plan s'adapte à ce que j'ai vraiment fait.

**Acceptance Criteria:**

**Given** un Plan actif
**When** je touche « Revoir le plan »
**Then** une révision est générée et le Plan courant continue (FR18, FR6).

**Given** une révision prête
**When** je la relis
**Then** je peux la refuser avec une Consigne, garder mon Plan actuel ou décider plus tard (UX-DR20).

**Given** des Séances que j'avais modifiées
**When** la révision s'affiche
**Then** elle dit lesquelles ne sont pas conservées (FR19).

**Given** une révision déjà en attente
**When** je redemande « Revoir le plan »
**Then** elle est rouverte, sans appel au LLM.

**Given** moins de 4 semaines avant l'Objectif, sans arrêt
**When** je revois le Plan
**Then** plafonds et affûtage raccourci sont vérifiés, mais ni semaine allégée ni bande d'intensités.

**Given** la maquette du Plan actuel
**When** la story démarre
**Then** le bouton « Revoir le plan » y est ajouté et validé (UX-DR51).

**Given** une génération en échec
**When** le cycle se termine
**Then** la cause s'affiche avec « Revenir au plan », et le Plan courant ne change pas (UX-DR17).

### Story 7.4: Appliquer une révision de mon Plan

As a coureur,
I want que la version validée remplace la suite de mon Plan,
So that je continue sans repartir de zéro.

**Acceptance Criteria:**

**Given** un Imprévu, un Ajustement ou une modification depuis sa génération
**When** je la valide
**Then** elle est signalée plus à jour et « Régénérer » est proposé (FR6).

**Given** une révision acceptée
**When** elle s'applique
**Then** le même Plan continue, les Séances remplacées disparaissent sans être comptées, et la publication suit (FR18).

**Given** une révision acceptée
**When** les changements du Plan sont comptés
**Then** elle est comptée à part des Ajustements (SM-C1).

**Given** une révision refusée
**When** l'écran se ferme
**Then** le Plan courant et ses Séances publiées ne changent pas.

**Given** une Séance déjà réalisée aujourd'hui
**When** une révision en prévoit une autre le même jour
**Then** elle est signalée plus à jour et « Régénérer » est proposé.

**Given** une révision à jour, ouverte en relecture
**When** je touche « Valider le plan »
**Then** elle s'applique après une dernière vérification.

### Story 7.5: Reprendre un Plan en pause

As a coureur,
I want relancer mon Plan quand je suis prêt,
So that je décide moi-même du retour.

**Acceptance Criteria:**

**Given** un Plan suspendu depuis moins de 14 jours sans Course
**When** je touche « Reprendre »
**Then** une nouvelle version du même Plan est générée, puis soumise à ma relecture (FR17).

**Given** cette version acceptée
**When** elle s'applique
**Then** le Plan redevient actif à partir d'aujourd'hui, la blessure est close et les Séances sont publiées.

**Given** « Ne pas reprendre maintenant » ou une génération en échec
**When** l'écran se ferme
**Then** le Plan reste en pause.

**Given** une reprise déjà proposée
**When** je touche « Reprendre »
**Then** elle est rouverte, sans nouvel appel.

**Given** un arrêt d'au moins 14 jours
**When** je touche « Reprendre »
**Then** le refus de l'epic 3 s'applique jusqu'à la story 7.6.

### Story 7.6: Repartir en douceur après un long arrêt

As a coureur,
I want que mon Plan tienne compte de mes semaines sans courir,
So that je retrouve mon niveau sans me blesser.

**Acceptance Criteria:**

**Given** au moins 14 jours sans Course
**When** une génération, une reprise ou une révision est demandée
**Then** elle démarre en Mode Reprise, avec la raison en une ligne, et le refus de l'epic 3 disparaît (FR24, AR4, AR29).

**Given** 14 ou 28 jours d'arrêt
**When** le seuil de reprise est calculé
**Then** il applique le facteur de la table validée, aux allures seulement (FR23).

**Given** ma dernière semaine normale de 40 km avec une sortie de 14 km
**When** la reprise est vérifiée
**Then** la première semaine ne dépasse pas 20 km et la première Séance 14 km.

**Given** des Courses d'avant l'arrêt
**When** le plafond par sortie est calculé
**Then** elles ne comptent pas.

**Given** une seule Course après l'arrêt
**When** je demande un Plan
**Then** le Mode Reprise s'applique quand même.

**Given** un Plan en Mode Reprise
**When** il est généré
**Then** aucune Séance prévue avant la fin estimée du mode ne contient de Bloc à allure de course, et ses semaines portent le repère « reprise »
**And** cette fin est le 31e jour après la dernière Course d'avant l'arrêt, et au plus tôt 14 jours après la reprise ; à partir de ce jour, l'allure de course redevient possible, et l'Épreuve la garde toujours (AD-8, AD-28).

**Given** une Séance à allure de course prévue après cette fin
**When** je veux l'avancer avant cette date
**Then** le déplacement est refusé, avec la raison (AD-12).

**Given** le seuil corrigé pendant qu'une reprise attend
**When** je l'enregistre
**Then** la reprise utilise la valeur saisie multipliée par le facteur.

**Given** une reprise proposée avec un seuil réduit
**When** je l'accepte
**Then** ce seuil est confirmé et devient celui en vigueur ; si je refuse la reprise, il est rejeté et l'ancien reste.

### Story 7.7: Être prévenu quand ma date est trop proche

As a coureur,
I want savoir quand viser ma date n'est plus raisonnable,
So that je change de but au lieu de forcer.

**Acceptance Criteria:**

**Given** au moins 14 jours d'arrêt et moins de 4 semaines avant l'Objectif
**When** je veux reprendre ou revoir le Plan
**Then** aucune génération ne part et l'app donne la durée d'arrêt et la date (FR24).

**Given** ce message
**When** je le lis
**Then** il propose « Nouvel objectif » et « Arrêter le plan ».

**Given** exactement 4 semaines restantes
**When** je demande la reprise
**Then** elle est possible.

**Given** une reprise proposée puis devenue trop tardive
**When** je la valide
**Then** elle est refusée avec la même explication.

### Story 7.8: Sortir du Mode Reprise

As a coureur,
I want retrouver des allures à mon niveau du moment,
So that je progresse de nouveau normalement.

**Acceptance Criteria:**

**Given** plus aucune Course d'avant l'arrêt sur 30 jours et au moins 14 jours de reprise
**When** la synchro passe
**Then** le Mode Reprise se termine sans message (FR24).

**Given** l'une des deux conditions non remplie
**When** la synchro passe
**Then** le Mode Reprise continue.

**Given** cette sortie
**When** elle a lieu
**Then** le Seuil d'allure est réestimé une seule fois, sur les seules Courses de la reprise (FR23, AR58).

**Given** un écart suffisant
**When** la réestimation se termine
**Then** une proposition montre les nouvelles allures et leur raison.

**Given** « Confirmer »
**When** je le touche
**Then** les Séances à partir de demain sont mises à jour et republiées ; « Refuser » garde le seuil actuel.

**Given** trop peu d'efforts depuis la reprise
**When** la réestimation tourne
**Then** le seuil reste inchangé et je peux le corriger à la main.

**Given** une proposition de nouvelles allures laissée en attente
**When** minuit passe
**Then** elle n'expire pas et sera revérifiée à la confirmation (FR19).

### Story 7.9: Recevoir un conseil quand le Plan ne me correspond plus

As a coureur,
I want être invité une fois à revoir mon Plan,
So that je ne suive pas un Plan devenu irréaliste.

**Acceptance Criteria:**

**Given** 14 jours sans Course, la moitié des Séances manquées sur 14 jours avec 3 prévues au moins, ou 3 Séances non respectées d'affilée
**When** la synchro se termine
**Then** la sheet recommande de revoir le Plan avec sa raison chiffrée (FR18, AR31, UX-DR27).

**Given** « Fermer », un glissement ou un tap sur le voile
**When** la sheet se ferme
**Then** le conseil ne revient plus pour cet épisode, et le Plan ne change pas.

**Given** l'app quittée sans répondre
**When** je la rouvre
**Then** le conseil est toujours affiché.

**Given** « Revoir le plan »
**When** je le touche
**Then** une révision démarre ; si elle échoue, le conseil reste ouvert.

**Given** tous les signaux revenus à la normale
**When** un nouveau signal apparaît
**Then** un nouvel épisode peut ouvrir la sheet.

**Given** un Plan en attente de l'Épreuve, ou des faits d'avant sa dernière révision
**When** les signaux sont évalués
**Then** aucun conseil n'est donné sur cette base.

**Given** la maquette et les textes du conseil
**When** la story démarre
**Then** ils sont validés par Badr (UX-DR45, UX-DR51).

**Given** un conseil accepté après 14 jours d'arrêt, à moins de 4 semaines de l'Objectif
**When** je touche « Revoir le plan »
**Then** le message de la story 7.7 s'affiche, sans génération (FR24).

## Epic 8: Laisser l'application suivre ma forme et ma fatigue

L'application propose de nouvelles allures quand Badr progresse, et un allègement quand la fatigue s'installe.

### Story 8.1: Connaître mes valeurs habituelles

As a coureur,
I want que l'application apprenne ma FC au repos et mon sommeil normaux,
So that un écart ait un vrai sens pour moi.

**Acceptance Criteria:**

**Given** mon vrai compte
**When** la durée de sommeil est vérifiée
**Then** le rapport dit si elle arrive bien par HealthFit ; sinon, ce signal est ignoré et l'app le dit (AR10).

**Given** au moins 28 jours de données
**When** la Ligne de base est calculée
**Then** elle donne une moyenne et ma variabilité propre (FR16).

**Given** 12 jours de données
**When** j'ouvre Profil coureur
**Then** le suivi affiche « 12 jours sur 28 » et le signal n'est pas utilisé (UX-DR12).

**Given** VFC, stades ou scores de sommeil
**When** les signaux sont calculés
**Then** ils ne sont jamais lus (NFR10).

**Given** des jours manquants
**When** la moyenne sur 7 jours est calculée
**Then** ils ne sont pas remplacés par des zéros.

### Story 8.2: Observer mes signes de fatigue

As a coureur,
I want voir quand l'application aurait détecté une fatigue,
So that je juge sa fiabilité avant de la laisser agir.

**Acceptance Criteria:**

**Given** 3 Courses 🥵 d'affilée, libres comprises, et un signal objectif dégradé sur 7 jours
**When** un Ressenti est posé ou la synchro se termine
**Then** un épisode est enregistré (FR16).

**Given** 3 🥵 sans signal objectif, ou un signal sans les 3 🥵
**When** l'évaluation tourne
**Then** aucun épisode n'est créé.

**Given** l'observation seule, active par défaut
**When** un épisode est enregistré
**Then** il apparaît seulement dans le suivi du Profil, avec l'écart mesuré, et le Plan ne change pas (AR45).

**Given** un épisode ouvert
**When** l'évaluation tourne de nouveau
**Then** aucun second épisode n'est créé sans fait nouveau.

**Given** les signaux retombés
**When** l'évaluation tourne
**Then** l'épisode se termine.

### Story 8.3: Calibrer la détection sur mon passé

As a coureur,
I want régler la détection avec mes vraies périodes de fatigue,
So that elle me corresponde.

**Acceptance Criteria:**

**Given** mes périodes de maladie ou de fatigue connues
**When** je les saisis en ligne de commande
**Then** elles sont enregistrées et sauvegardées sur le VPS, jamais dans le dépôt (AR30).

**Given** mon historique
**When** l'outil le rejoue
**Then** il utilise exactement les calculs de FC au repos et de sommeil de l'application.

**Given** un réglage testé
**When** le rapport s'affiche
**Then** il donne les épisodes détectés, manqués et les fausses alertes.

**Given** la majorité des épisodes détectée sans fausse alerte
**When** je retiens le réglage
**Then** une nouvelle version des paramètres est créée (FR16).

**Given** un critère non atteint ou aucun épisode daté
**When** le calibrage se termine
**Then** l'observation seule reste active.

### Story 8.4: Alléger mon Plan quand la fatigue s'installe

As a coureur,
I want recevoir une proposition d'allègement justifiée,
So that je récupère avant de craquer.

**Acceptance Criteria:**

**Given** un calibrage réussi
**When** je désactive l'observation seule
**Then** les épisodes suivants créent une proposition.

**Given** un signal objectif, puis deux
**When** la proposition s'affiche
**Then** elle allège de 20 %, puis de 40 %, tout en endurance pendant 7 jours, avec la date de fin.

**Given** son pourquoi
**When** je le lis
**Then** il cite l'écart mesuré, jamais un diagnostic ni un seuil présenté comme un fait.

**Given** « Confirmer », « Refuser » ou « Décider plus tard »
**When** je choisis
**Then** le Plan change seulement après confirmation, et la proposition disparaît si les signaux retombent.

**Given** une Séance allégée il y a moins de 7 jours
**When** je veux l'augmenter
**Then** c'est refusé avec la date à partir de laquelle ce sera possible (FR22).

**Given** un allègement de moins de 7 jours
**When** un nouvel épisode apparaît
**Then** aucune nouvelle proposition n'est faite.

**Given** une proposition d'allègement laissée en attente
**When** minuit passe
**Then** elle n'expire pas et sera revérifiée à la confirmation (FR19).

### Story 8.5: Recevoir des allures à jour

As a coureur,
I want que l'application propose de nouvelles allures quand mon niveau change,
So that mon entraînement reste efficace sans calcul de ma part.

**Acceptance Criteria:**

**Given** une Course qui améliore un meilleur effort des 16 dernières semaines
**When** la synchro se termine
**Then** le Seuil d'allure est réestimé (FR23).

**Given** aucune estimation depuis la période de revue de 4 à 6 semaines
**When** la synchro passe
**Then** il est réestimé, à la hausse comme à la baisse.

**Given** un écart suffisant
**When** l'estimation se termine
**Then** une proposition dit de combien les allures changent et pourquoi ; sous le minimum, rien n'est proposé.

**Given** « Confirmer »
**When** je le touche
**Then** les Séances à partir de demain changent et sont republiées, et l'historique garde la raison.

**Given** « Refuser »
**When** je le touche
**Then** rien ne change, et la prochaine proposition attend un nouveau meilleur effort ou la revue suivante.

**Given** une correction manuelle récente
**When** d'anciens efforts sont relus
**Then** ils ne déclenchent rien ; seul un effort postérieur ou la revue le peut.

**Given** le Mode Reprise en cours ou une reprise en attente
**When** la date de revue passe
**Then** aucune revue périodique ne démarre.

**Given** une proposition de nouvelles allures laissée en attente
**When** minuit passe
**Then** elle n'expire pas et sera revérifiée à la confirmation (FR19).
