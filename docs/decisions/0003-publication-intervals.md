# 0003 — Publication dans intervals.icu avec une clé API (OQ-1)

- Statut : accepté
- Date : 2026-12-26

## Contexte

La Publication écrit les Séances dans le calendrier intervals.icu (FR-9, AD-5).
Les pages de l'API réservent deux opérations aux événements créés par **la même application OAuth** :

- l'upsert par `external_id` (`POST /events/bulk?upsert=true`) ;
- la suppression par `external_id` (`PUT /events/bulk-delete`).

L'application utilise une clé API personnelle. OQ-1 demandait de vérifier ces deux opérations,
et prévoyait trois replis : `upsertOnUid`, une application OAuth personnelle, ou stocker `icu_event_id`.

AD-8 demandait aussi de publier les cibles **en valeurs absolues**, en s/km et en bpm.
La documentation ne montre aucun exemple de FC en bpm absolus.

## Essai

L'essai a eu lieu le 26/12/2026, sur le compte de test, avec une clé API, en authentification Basic `API_KEY:<clé>`.
Il porte sur `https://intervals.icu/api/v1/athlete/0/…`.
Un événement témoin, créé à la main, est resté dans le calendrier pendant tout l'essai.
Les fichiers FIT produits par `GET /events/{id}/download.fit` ont été décodés avec le SDK FIT de Garmin.

### Upsert et suppression

| Test | Résultat |
| --- | --- |
| Publier, puis republier à l'identique, même `external_id` | Un seul événement, même `id` |
| Modifier le nom et le contenu | Un seul événement, à jour |
| Déplacer à un autre jour | Un seul événement, même `id`, nouvelle date |
| `PUT /events/bulk-delete` avec `[{"external_id": …}]` | `eventsDeleted: 1` ; le témoin est intact |

La réponse porte `oauth_client_id: null` : la restriction OAuth ne s'applique pas aux événements créés avec une clé API.

### Cibles

| Écriture | Relue dans `workout_doc` | Dans le FIT |
| --- | --- | --- |
| `- 1km 4:30-4:40/km Pace` | `pace {start: 270, end: 280, units: "secs/km"}` | Vitesse 3,571–3,704 m/s si un seuil d'allure est réglé ; **sans cible** (`open`) sinon |
| `- 10m Z2 HR` | `hr {value: 2, units: "hr_zone"}` | Les bpm de la zone **au moment de l'export** |
| `- 10m Z2-Z3 HR` | `hr {start: 2, end: 3, units: "hr_zone"}` | De la borne basse de Z2 à la borne haute de Z3 |
| `130-145bpm` et 11 autres écritures en bpm | Aucune cible | — |
| `workout_doc` envoyé avec `hr.units: "bpm"` | Stocké tel quel | Traité comme un % de la FC max : 130 donne 252 bpm |

Pendant l'essai, les zones FC de la course sont passées de 7 à 5 zones. Les mêmes Séances ont alors produit d'autres bpm dans le FIT :
Z2 valait 148–157 bpm, elle a ensuite valu 120–149 bpm.

Dans la `description`, une ligne de titre comme « Échauffement » n'est pas un Bloc :
la première devient la description du `workout_doc`, les suivantes disparaissent.
Le type de Bloc s'écrit avec `intensity=warmup|active|recovery|cooldown`, et une répétition avec une ligne `5x`.

## Décision

1. **Mécanisme.** Upsert par `POST /events/bulk?upsert=true`, et suppression par `PUT /events/bulk-delete` avec `external_id`.
   L'`external_id` est l'UUID de la Séance. Aucun repli d'OQ-1 n'est retenu, et `icu_event_id` n'est pas stocké.
2. **Format.** La Séance est envoyée en texte `description` (`category: WORKOUT`, `type: Run`), sans ligne de titre.
   La relecture se fait par `workout_doc`.
3. **Allure.** Elle est publiée en valeurs absolues : `m:ss-m:ss/km Pace`, à partir de la plage résolue du `step`.
4. **FC.** Elle est publiée **en zone d'intervals.icu**, `Zn HR`, ou `Zn-Zm HR` quand le regroupement d'AD-8 fusionne plusieurs zones.
   La plage en bpm stockée sur le `step` reste la seule référence de la Conformité.

## Conséquences

- AD-5, AD-8, OQ-1 et OQ-4 de l'architecture sont mis à jour.
- La montre suit les zones FC **en vigueur** dans intervals.icu, et non la plage figée sur le `step`.
  Un changement de zones change donc la cible affichée sur la montre, sans changer la Conformité.
  Ce cas est déjà signalé dans `sync_status` (AD-8).
- Sans seuil d'allure dans intervals.icu, la montre recevrait les Blocs d'allure sans cible.
  Le seuil n'influe pas sur la valeur, qui reste absolue, mais sa présence est nécessaire.
  OQ-4 le vérifie sur la montre, via HealthFit. L'application n'écrit jamais ce seuil (AD-27).
  Vérifié le 28/12/2026 : la montre garde les mêmes allures, avec ou sans seuil (voir plus bas).
- La traduction vers `description` et la lecture du `workout_doc` sont deux fonctions déterministes, testées ensemble par un aller-retour (AD-9).

## Essai sur la montre (story 1.5, AR69, 28/12/2026)

La Séance de test a été publiée depuis la version 0.3.0 déployée sur le VPS. Le compte était le compte de test, sur lequel la montre de Badr est branchée (le vrai compte n'est pas encore utilisé). Elle a été envoyée par HealthFit, pour un même jour, dans trois cas :

| Seuil d'allure dans intervals.icu | Sur la montre |
| --- | --- |
| Renseigné | Bons Blocs, bonnes allures absolues |
| Vide | Les mêmes allures |
| Périmé (6:00/km) | Les mêmes allures |

Aucune cible ne se perd. HealthFit garde les allures absolues même sans seuil, alors que le FIT exporté par intervals.icu est `open` dans ce cas (essai du 26/12). L'application continue donc de ne jamais écrire le seuil (AD-27), et l'écriture du seuil par l'outbox n'est pas rouverte. Le seuil d'origine a été remis et vérifié avec `trial account`.

À refaire sur le vrai compte, au moment de basculer : la story 1.5 reste `review` d'ici là.
