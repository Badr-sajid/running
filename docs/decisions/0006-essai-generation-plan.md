# 0006 — Essai de génération du Plan par le LLM (AR70, story 3.4)

- Statut : accepté (effort `medium`, environ 3 minutes acceptées pour un Plan long)
- Date : 2026-12-28

## Contexte

AD-7 donne au LLM le squelette du Plan (date, type, volume, référence d'intensité, justification). Le domaine construit les Blocs et vérifie tout : format, nombres cités, garde-fous, bande de la Méthode, semaines allégées. Il fait 3 tentatives au plus, dans un cycle de 5 minutes. AR70 fixe trois seuils avant d'aller plus loin :

- au moins 9 Plans conformes sur 10 en 3 tentatives ;
- une première tentative de moins de 120 s (NFR9 : « Plan < 2 min ») ;
- un coût mensuel projeté de moins de 10 € (NFR4).

## Essai

L'outil est [`backend/tools/trial_generation.py`](../../backend/tools/trial_generation.py). Il génère pour un coureur synthétique : 12 semaines autour de 40 km, mardi, jeudi, samedi et dimanche, sortie longue le dimanche, au plus 4 Séances par semaine, seuil 4:25 /km. Les 5 Objectifs sont à date cible :

- 10 km en 8 semaines ;
- semi en 12 semaines ;
- marathon en 16 semaines ;
- 5 km en 6 semaines ;
- 10 km en 10 semaines.

Les appels sont réels : modèle `claude-opus-5-5`, réflexion adaptative, sortie en JSON schema, repli serveur `fallbacks: "default"`. Aucune donnée personnelle n'est utilisée.

### 10 générations, effort `medium` (réglage par défaut)

| Mesure | Résultat | Seuil |
|---|---|---|
| Plans conformes en 3 tentatives | **10/10** | 9/10 ✅ |
| Première tentative la plus longue | **173 s** (marathon 16 semaines) | 120 s ❌ |
| Coût moyen d'un Plan | 0,22 € | — |
| Coût mensuel projeté | **1,35 €** | 10 € ✅ |

Les premières tentatives :
- 76 à 113 s jusqu'à 12 semaines ;
- 143 et 173 s pour les deux marathons de 16 semaines (environ 64 Séances à écrire).

Sur 15 appels, 5 refus par les garde-fous ont été corrigés à la tentative suivante :
- part de T ou de I dans une semaine ;
- volume d'une semaine à +10,4 % pour 10 % max.

Un cycle a duré 321 s, au-delà des 5 minutes. Le délai du SDK borne chaque lecture, pas la réponse entière. L'adaptateur vérifie maintenant l'échéance à chaque événement du flux.

### Corrections faites après l'essai

- **Échéance stricte du cycle.** Un dépassement des 5 minutes donne `TIMEOUT`, et « Réessayer » s'affiche.
- **Messages des garde-fous.** Un écart affiché « +10 % au lieu de 10 % max » prend une décimale (« +10,4 % »), et le message donne le maximum permis (« 53,2 km au plus »). Même règle pour les bandes de la Méthode.
- **Nombres des erreurs précédentes.** Une justification peut citer un nombre d'une erreur précédente : il compte comme un fait donné.

### Effort `low`, sur les Plans longs

4 générations (2 marathons de 16 semaines, 2 semis de 12 semaines), réponses non enregistrées :

| Mesure | `low` | `medium` |
|---|---|---|
| Plans conformes en 3 tentatives | **2/4** | 10/10 |
| Première tentative la plus longue | **110 s** | 173 s |
| Coût moyen d'un Plan | 0,27 € | 0,22 € |

En `low`, la latence passe sous les 120 s, mais le LLM respecte mal la bande de la Méthode. Les deux semis échouent après 3 tentatives : T à 11-18 % du temps pour 10 % max, I à 9 % pour 8 % max. Les tentatives en plus coûtent plus cher que l'effort gagné. Le réglage `low` est écarté.

Depuis, un refus sur la bande donne les minutes de la semaine et le maximum permis (« T à 16 % du temps (25 min), 10 % max, soit 15 min au plus »). Cette correction n'a pas été remesurée.

### Remesure en `medium` avec les refus en minutes (28/12/2026)

Remesure interrompue : le crédit Anthropic du compte a été épuisé après 3 Plans. Les appels suivants ont reçu une erreur 400, « credit balance too low ».

| Plan | Tentatives | 1re tentative |
|---|---|---|
| 10 km, 8 semaines | 1 | 80 s |
| Semi, 12 semaines | 2 (bande T à la 1re, corrigée à la 2e) | 100 s |
| Marathon, 16 semaines | 1 | 155 s |

Les 3 Plans terminés sont conformes. Une mesure sur 3 Plans ne permet pas de conclure : à refaire sur 10 Plans quand le crédit sera rechargé.

## Rejeu en CI

Les 10 réponses conformes sont enregistrées dans [`backend/tests/fixtures/llm/plan_replies.json`](../../backend/tests/fixtures/llm/plan_replies.json). [`tests/contract/test_recorded_plans.py`](../../backend/tests/contract/test_recorded_plans.py) les rejoue, sans appel au LLM, à travers tous les contrôles du domaine. Ces données sont synthétiques (AR30).

## Décision

- Effort `medium` gardé : 10/10 conformes, 1,35 € par mois.
- Le seuil de 120 s n'est pas tenu sur les Plans de 16 semaines (143 et 173 s). Il l'est jusqu'à 12 semaines (76 à 113 s).
- **Décision de Badr (2026-12-28) :** l'écart à NFR9 est accepté. Un Plan long peut prendre environ 3 minutes ; l'écran « Génération » suit déjà l'avancée. Le cycle de 3 tentatives reste borné à 5 minutes (AD-7).
