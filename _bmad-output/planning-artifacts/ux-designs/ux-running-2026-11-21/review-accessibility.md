# Revue d'accessibilité — running (13/12/2026)

Périmètre : `DESIGN.md`, `EXPERIENCE.md`, `.memlog.md` et les 9 maquettes `mockups/key-*.html`. Référence : WCAG 2.2 AA et conventions iOS. Revue sur texte et code ; les ratios sont calculés par script, rien n'a été testé sur iPhone ni avec VoiceOver. Les hauteurs et durées citées sont des estimations.

## Verdict

**Base solide, à corriger avant de construire les sheets.** Aucun blocage critique. Les ratios annoncés dans `DESIGN.md` sont tous exacts et tous les textes des tokens actifs passent AA. Les verdicts ont un mot, les cibles font 44 px, la santé est traitée avec calme. Les défauts sérieux viennent de trois promesses que les spines ne permettent pas de tenir : suivre la taille de texte iOS, fermer une proposition sans geste, afficher une longue sheet en entier.

| Sévérité | Nombre |
|---|---|
| Critique | 0 |
| Haute | 3 |
| Moyenne | 11 |
| Basse (spines) | 8 |
| Maquettes seules (basse) | 6 |

## Haute

### H1 — `rem` seul ne suit pas la taille de texte iOS
- **Où** : `DESIGN.md:561`, `EXPERIENCE.md:275`.
- **Problème** : dans WebKit iOS, la racine reste à 16 px quel que soit le réglage « Taille du texte ». Des tailles en `rem` ne bougeront donc pas, et une PWA installée n'a pas le menu « aA » de Safari. La promesse « taille de texte iOS respectée » serait fausse tout en paraissant implémentée.
- **Correction** : écrire dans les deux spines : « `html { font: -apple-system-body }`, puis famille et graisses redéfinies ; tailles en `rem` calculées sur **17 px** (taille par défaut de ce style), soit `rem = px / 17` ; ne pas bloquer le zoom dans le `viewport` ». Ajouter les règles de repli : à partir d'une grande taille, `stat-group`, `stat-split-ressentis`, tuiles et options de Ressenti passent en une colonne ; badge et puce passent sous le nom de la Séance (aujourd'hui `nowrap` à droite) ; `tabbar-height` et `action-bar` sont des hauteurs minimales ; les libellés d'onglet peuvent être plafonnés. Vérifier à 200 %.

### H2 — Une proposition ne se ferme que par un geste
- **Où** : `EXPERIENCE.md:169`, `:261` ; `DESIGN.md:632` ; `key-proposition.html:197` et `:207` (légende `:209`).
- **Problème** : « fermable sans répondre » repose sur le glissement vers le bas. Les seuls boutons sont « Confirmer » et « Refuser ». Avec VoiceOver, ou si le geste est difficile, le seul moyen de sortir est de trancher ; refuser un Seuil d'allure le bloque jusqu'à la revue suivante (WCAG 2.5.1 et 2.5.7). Même manque pour la question « Malade », qui n'a ni « Annuler » ni retour (`key-empechement.html:219`), et pour Rattachement (`EXPERIENCE.md:163`, aucune sortie décrite).
- **Correction** : règle générale dans § Interaction Primitives : « toute sheet fermable a un bouton visible qui la ferme ; le glissement et le tap sur le voile sont des raccourcis ; le geste VoiceOver de retour (Échap) ferme aussi ». Libellés : « Décider plus tard » (`button-text`, Proposition), « ‹ Retour » à la deuxième étape d'Empêchement, « Plus tard » pour Rattachement ou mention explicite que la réponse est obligatoire.

### H3 — Aucune règle de hauteur ni de défilement pour les sheets
- **Où** : `DESIGN.md:347-355`, `:622`, `:632-633`.
- **Problème** : la sheet est ancrée en bas sans hauteur maximale. « Voir les 14 autres » (`key-proposition.html:207`) porte la liste à 17 lignes d'environ 32 px, soit une sheet d'environ 860 px pour un écran de 844 : le titre sort par le haut, même à la taille par défaut. Sur la sheet Malade, en grand texte, la bannière d'alarme est ce qui disparaît en premier.
- **Correction** : `max-height: calc(100dvh - zone sûre - 24px)`, contenu défilant, en-tête et titre fixes, boutons **fixes en bas** (ou en fin de défilement en très grand texte, pour laisser de la place au contenu). Le glissement ne ferme que si le contenu est en haut. « Voir les n autres » étend la zone défilante, annonce son état et garde le focus sur la première ligne révélée.

## Moyenne

### M1 — Les messages d'état et d'erreur ne sont pas annoncés, ni reliés aux champs
- **Où** : `EXPERIENCE.md:272` (seule l'analyse est couverte), `:173`, `:217-224`, `:241-243`, `:248` ; `DESIGN.md:628`.
- **Problème** : « Rien n'a été enregistré », hors ligne, garde-fou refusé, volume dépassé, synchro et « Proposition recalculée » apparaissent en silence pour VoiceOver. Le dernier cas est gênant : on confirme, et la sheet change sous les doigts. Le lien champ-erreur n'existe que dans une maquette.
- **Correction** : ajouter à § Accessibility Floor : `role="status"` pour synchro, hors ligne, avertissement de volume, information, réussite (« Plan mis à jour ») ; `role="alert"` pour action en erreur et garde-fou refusé ; proposition recalculée = focus renvoyé au titre. Zones présentes dans la page avant d'être remplies. Champs : vrai `label`, `aria-invalid`, aide et erreur en `aria-describedby`, message commençant par « Erreur » pour VoiceOver.

### M2 — Les listes « avant → après », unités et emojis seront mal lus
- **Où** : `EXPERIENCE.md:272`, `:164` ; `DESIGN.md:633` ; `EXPERIENCE.md:79`, `:124`, `:142` (emojis dans des phrases).
- **Problème** : « 4:05 → 4:01 /km », « ≈ 5:40 /km », « J-131 », « 135–148 bpm » risquent d'être lus comme une heure, une flèche ou des symboles. La spec ne traite les emojis que dans la sheet Ressenti, alors qu'ils figurent aussi dans des textes produits par le backend (« 🥵 ×3 »), et ⚠️ dans les bannières.
- **Correction** : une fonction de formatage unique qui produit le texte visible (`aria-hidden`) et un texte masqué visuellement : « mardi 15, Fractionné 6 fois 800 mètres : de 4 minutes 5 à 4 minutes 1 par kilomètre » ; « jeudi 14, Footing 8 kilomètres : annulée » ; « environ » pour ≈ ; « dur, 3 fois » pour 🥵 ×3 ; « Attention » pour ⚠️. La `change-list` est une vraie liste. Ne pas mettre `aria-label` sur un `span` sans rôle.

### M3 — Focus indéfini pour les sheets ouvertes automatiquement
- **Où** : `EXPERIENCE.md:278`, `:204`, `:262`.
- **Problème** : « rendu au déclencheur » n'a pas de sens quand l'app ouvre la sheet. Après le Ressenti ou une chaîne de sheets, le focus retombe en haut de page ou se perd. La sheet peut aussi s'ouvrir en fin de synchro pendant une saisie dans « Mes notes ».
- **Correction** : préciser : fin du Ressenti → focus sur le titre « Mon avis (IA) » ; entre deux sheets → titre de la suivante ; fin d'une proposition → titre de l'écran, ou ligne « Proposition en attente » si elle est fermée. Arrière-plan `inert`. Ne pas ouvrir de sheet automatique pendant une saisie ou sur une autre sheet : attendre la sortie du champ.

### M4 — Ressenti : irréversible, averti trop tard, sans issue en cas d'erreur
- **Où** : `EXPERIENCE.md:162`, `:224`, `:90` ; `DESIGN.md:623` ; `key-seance-detail.html:206-211`.
- **Problème** : le choix obligatoire et définitif est une décision de Badr, confirmée par FR-12 ; elle n'est pas remise en cause. Mais (a) le rappel « il ne pourra plus être modifié » est lu **après** les trois options ; (b) la sheet surgit seule, un tap en cours peut donc poser un Ressenti faux, qui compte ensuite dans la Matrice et le surmenage ; (c) si Tailscale tombe à ce moment, l'envoi échoue et la sheet non fermable bloque l'app.
- **Correction** : (a) placer le rappel sous le sous-titre, ou le relier au groupe par `aria-describedby` ; (b) ignorer les taps pendant les 500 premières ms et valider au relâchement du doigt ; (c) en cas d'échec réseau, message + « Réessayer », et fermeture autorisée : la sheet revient à la reconnexion, les chiffres restent masqués.

### M5 — Champs et puces presque invisibles
- **Où** : `DESIGN.md:428-470`, `:510`, `:628-629`.
- **Problème** : filet `border` à 1,23:1 sur blanc et 1,14:1 sur `background` ; fond de champ à 1,07:1 du fond de page. Le libellé dit qu'un champ existe, pas où toucher (WCAG 1.4.11, 3:1). En plein soleil après une course, c'est concret. L'état choisi d'une puce ne tient qu'à la couleur, contre la règle « chaque état a un mot » (`EXPERIENCE.md:274`).
- **Correction** : token `border-control: #868D98` (3,35:1 sur blanc, 3,12:1 sur `background`) pour `form-field`, `chip-toggle`, `chip-choice`, `notes-field`. Garder `border` pour les cartes. Ajouter un « ✓ » à la puce active et passer sa bordure en `primary-strong`.

### M6 — Graphes : la barre hors cible s'efface, les deux courbes ne sont pas définies
- **Où** : `DESIGN.md:330-341`, `:620` ; `EXPERIENCE.md:187-192`, `:273`.
- **Problème** : `primary` à 50 % donne 1,80:1 sur blanc et 1,71:1 sur la bande : sous le seuil de 3:1 que `DESIGN.md:524` fixe lui-même, pour la barre la plus importante. La bande cible est à 1,11:1. La sortie longue demande « FC et allure » sur un même graphe, avec un seul orange et sans légende : l'implémenteur devra inventer une couleur. Aucun texte alternatif n'est spécifié pour les courbes.
- **Correction** : barre hors cible = fond blanc, contour 2 px `primary-strong`, « ✗ » près de la valeur. Bornes de la zone en pointillés `ink-secondary`. Sortie longue = deux petits graphes empilés, chacun avec son titre. Gabarits : « FC : de 138 à 156 bpm, 82 % du temps dans la zone 135–150, en hausse sur le dernier tiers ».

### M7 — Boutons désactivés : peu lisibles et sans raison au bon endroit
- **Où** : `DESIGN.md:243-247`, `:608` ; `EXPERIENCE.md:173`, `:175`, `:176`, `:221`, `:276` ; `key-nouvel-objectif.html:262`, `key-seuil-allure.html:207`.
- **Problème** : à 40 %, le libellé tombe à 1,81:1. WCAG l'exempte et l'opacité est validée, mais la raison est souvent un écran plus haut (date refusée, Seuil vide). Hors ligne, seul le **champ** annonce pourquoi. Les états désactivés du bouton secondaire et des puces grisées n'ont aucun token.
- **Correction** : garder les 40 %, et ajouter une ligne `body-sm` au-dessus du bouton (« Corrige la date pour continuer. », « Saisis ton Seuil d'allure pour continuer. », « Disponible une fois reconnecté. »), reliée par `aria-describedby`. Utiliser `aria-disabled` (bouton toujours atteignable) ; le tap mène au champ fautif. Définir `button-secondary-disabled` et `chip-disabled` (raison lue : « occupé », « passé », « pas disponible »).

### M8 — « Tirer pour rafraîchir » n'a pas d'équivalent en bouton
- **Où** : `EXPERIENCE.md:87`, `:260`, `:180`.
- **Problème** : c'est le seul moyen décrit de relancer la détection sans rouvrir l'app, au moment clé du Flux 2. « Resynchroniser » republie le Plan, il ne cherche pas les Courses. Le geste devra être codé à la main en PWA installée, donc sans garantie avec VoiceOver (WCAG 2.5.1).
- **Correction** : `button-text` « Rafraîchir » à côté du rappel HealthFit dans l'état *en attente de la course* et dans Synchro › réception des Courses. Microcopie : « …puis rafraîchis. »

### M9 — Des propositions expirent sans prévenir
- **Où** : `EXPERIENCE.md:169-170` ; maquette `key-proposition.html:215`.
- **Problème** : surmenage et reprise disparaissent à la fin du jour « sans message ». Badr peut fermer « pour décider plus tard » et ne rien retrouver le lendemain. Rien n'est dit non plus si minuit passe sheet ouverte.
- **Correction** : garder l'expiration, mais l'afficher : « À décider aujourd'hui » sous le pourquoi, et « reprise · aujourd'hui » dans la ligne de l'Accueil. Confirmation après expiration : « Cette proposition a expiré. Ton plan n'a pas changé. »

### M10 — Santé : deux formulations à préciser
- **Où** : `EXPERIENCE.md:113-115` ; `key-empechement.html:219`, `:230` ; `key-proposition.html:197`.
- **Problème** : (a) « Poitrine » est cité comme symptôme ordinaire de la question, puis « douleur dans la poitrine » comme signal d'alarme à l'écran suivant : ambigu pour quelqu'un de fiévreux. (b) « Consulte un médecin » ne dit pas quoi faire si c'est grave maintenant. (c) Le PRD précise « un seul critère suffit » (`prd.md:235`) ; cette règle n'est que dans la légende de la maquette, pas à l'écran. L'emplacement et le ton de la bannière sont bons.
- **Correction** : (a) « Toux grasse ou poitrine encombrée, courbatures généralisées, troubles digestifs. » (b) « … : arrête tout effort et consulte un médecin. Si c'est intense ou si ça dure, appelle le 15 ou le 112. » (c) « Forte ou gênante — un seul signe suffit : … ». Textes à faire valider par Badr, et à reporter dans les gabarits backend.

### M11 — Champs à 15 px : zoom automatique d'iOS
- **Où** : `DESIGN.md:435`, `:468` (`input: body`, 15 px).
- **Problème** : iOS agrandit la page quand un champ de moins de 16 px reçoit le focus, et ne revient pas toujours en arrière. Cela touche Consigne, Mes notes, Seuil d'allure, Demander à l'IA. La sheet serait décalée.
- **Correction** : token `input` à 16 px minimum, calculés. Ne pas contourner par `user-scalable=no`.

## Basse (spines)

| # | Où | Constat | Correction |
|---|---|---|---|
| L1 | `DESIGN.md:339`, `:556`, `:620` | Axes à 10 px ; le texte dans un SVG mis à l'échelle ne suit pas la taille iOS. | 11 px minimum, textes du graphe en HTML ou en `rem`. Onglets à 10,5 px : conformes à l'usage iOS. |
| L2 | `DESIGN.md:598`, `EXPERIENCE.md:150` | Point d'alerte de 6 px, seul signe sur l'onglet, sans nom prévu pour VoiceOver. | Nom : « Synchro, erreur de synchro ». Point de 8 px, cerclé de blanc. |
| L3 | `EXPERIENCE.md:172`, `:276` | État déplié annoncé pour « En savoir plus » seulement ; pas pour les semaines ni « Voir les n autres ». | Généraliser `aria-expanded` sur un vrai bouton placé dans un titre. |
| L4 | `DESIGN.md:389` | Colonne jour à 40 px : « jeu. 14 » n'y tient pas sur une ligne ; les maquettes utilisent 52 et 54 px. | Token propre de 56 px minimum, ou largeur automatique. |
| L5 | `EXPERIENCE.md:151` | Carte entière cliquable **et** bouton interne : double arrêt VoiceOver. | Un seul élément interactif (« Voir le détail, Fractionné 6×800 m »), zone étendue en CSS. |
| L6 | `DESIGN.md:431`, `EXPERIENCE.md:277` | Focus `primary` à 2,89:1 sur `background` ; aucun focus pour les boutons ; montée des sheets absente de « Réduire les animations ». | Contour 2 px `primary-strong` (4,56 / 4,25) partout ; fondu à la place du glissement. |
| L7 | `DESIGN.md:509` | `ink-secondary` « jamais plus de 2 lignes », mais aides et pourquoi en font 3 ou plus. Le token échoue aussi sur `primary-soft` (4,36) et `warning-soft` (4,41). | Aides longues en `ink-body` ; noter « jamais sur un fond teinté ». |
| L8 | `EXPERIENCE.md:115`, `:117` | « Autre » ne décrit pas une douleur ; « Ton plan passe en pause » est affirmé avant « Confirmer ». | « Je préfère choisir » ; « Je te propose de mettre ton plan en pause. » |

## Défauts propres aux maquettes

Les spines priment ; à ne pas recopier.

1. `key-plan-actuel.html:270` : jours de « Déplacer » en `button` + `aria-pressed`, alors que la spine demande des radios (`EXPERIENCE.md:175`) ; jours occupés non grisés.
2. `key-seuil-allure.html:192`, `:194`, `:203`, `:205` : `label` sans `for` ; aide non reliée au champ.
3. `key-empechement.html:208`, `:219`, `:230` et `key-proposition.html:197`, `:207` : dialogues sans `aria-labelledby`.
4. `key-plan-propose.html:251` : `role="status"` sur toute la liste, donc relue à chaque étape. Annoncer seulement l'étape qui change (préciser aussi `EXPERIENCE.md:167`).
5. `key-nouvel-objectif.html:248` : date refusée avec la même bordure orange que le focus ; seule la phrase porte l'erreur.
6. Toutes : boutons, onglets et champs en `div` / `span` sans focus clavier. Normal pour une maquette ; en code, éléments natifs.

## Ratios calculés

Seuils : texte 4,5:1 ; composant ou graphique utile 3:1. Les valeurs annoncées dans `DESIGN.md:522-531` sont **toutes confirmées**.

| Paire | Calculé | Annoncé | Verdict |
|---|---|---|---|
| `ink` / blanc | 18,29 | — | ✅ |
| `ink` / `background` | 17,07 | 17,07 | ✅ |
| `ink` / `primary-soft` · `warning-soft` (bannières) | 16,48 · 16,67 | — | ✅ |
| `ink-body` / blanc · `background` | 10,43 · 9,73 | — | ✅ |
| `ink-secondary` / blanc | 4,83 | 4,83 | ✅ |
| `ink-secondary` / `background` | 4,51 | 4,51 | ✅ limite |
| `ink-secondary` / `primary-soft` · `warning-soft` | 4,36 · 4,41 | — | ❌ (paires non prévues par les tokens) |
| blanc / `primary-strong` | 4,56 | 4,56 | ✅ |
| blanc / `primary-ink` (pressé) | 5,13 | 5,13 | ✅ |
| `primary-ink` / blanc | 5,13 | 5,13 | ✅ |
| `primary-ink` / `primary-soft` | 4,62 | 4,62 | ✅ |
| `primary-ink` / `background` (liens retour) | 4,78 | — | ✅ |
| `success` / blanc | 5,32 | 5,32 | ✅ |
| `success` / `success-soft` · `background` | 4,79 · 4,96 | — | ✅ |
| `warning` / blanc | 5,02 | 5,02 | ✅ |
| `warning` / `warning-soft` (badge) | 4,58 | — | ✅ limite |
| `warning` / `background` (erreur sous un champ) | 4,69 | — | ✅ |
| `primary` / blanc (barres, segments, onglet actif, point 6 px) | 3,09 | 3,09 | ✅ graphique |
| `primary` / `background` (bord extérieur du focus) | 2,89 | — | ❌ |
| `primary` / `primary-soft` (puce active, barre sur bande, Ressenti choisi) | 2,79 | — | ❌ si la bordure porte seule l'état |
| `warning` / blanc (point d'alerte 6 px) | 5,02 | — | ✅ contraste ; taille et nom : L2 |
| Barre à 50 % / blanc · bande | 1,80 · 1,71 | — | ❌ |
| Barre à 50 % / barre pleine | 1,72 | — | ❌ |
| Bande cible `primary-soft` / blanc | 1,11 | — | ❌ (valeurs en texte) |
| `border` / blanc · `background` (champs, puces) | 1,23 · 1,14 | — | ❌ champs et puces ; décor pour les cartes |
| Segment éteint, poignée, point « à faire » / blanc | 1,23 | — | doublés par du texte, sauf poignée (H2) |
| Fond de champ / fond de page | 1,07 | — | ❌ |
| Bouton désactivé, texte / fond, sur blanc · `background` | 1,81 · 1,83 | — | exempté ; voir M7 |
| `ink` à 40 % / blanc (puce grisée, hypothèse) | 2,58 | — | exempté ; token absent |
| Sheet / fond voilé | 2,73 | — | ✅ (séparation décorative) |
| `#9AA0A8` / blanc (ancienne couleur) | 2,64 | 2,64 | ❌ déjà remplacé |
| Proposé : `#868D98` / blanc · `background` | 3,35 · 3,12 | — | ✅ contrôle |

## Ce qui est déjà bien

- Verdicts, badges et Ressentis ont toujours un mot ; les segments de semaine sont doublés par « 2 / 4 séances ».
- Cibles ≥ 44 px et 8 px d'écart entre « Confirmer » et « Refuser ».
- Sheet Malade : une question, bannière d'alarme placée avant les boutons et affichée dans les deux cas.
- Cinq lignes au plus par défaut dans les Séances touchées, pourquoi en une ligne, brouillon conservé en cas d'erreur : charge mentale contenue.
- Texte alternatif du graphe de répétitions concret et utile.

## Ordre conseillé

1. H1, M11 et M5 : fondations (typographie, tokens), à fixer avant le premier composant.
2. H2, H3, M3 et M4 : un seul composant Sheet bien spécifié règle l'essentiel.
3. M1, M2 et M7 : règles à ajouter dans § Accessibility Floor.
4. Le reste au fil des écrans.
