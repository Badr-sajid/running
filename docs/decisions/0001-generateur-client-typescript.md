# 0001 — Générateur du client TypeScript (OQ-7)

- Statut : accepté
- Date : 2026-12-18

## Contexte

Le front n'appelle l'API que par un client généré depuis OpenAPI, vérifié sans diff en CI (AD-18).
`openapi-typescript`, prévu par défaut, est en maintenance et ne déclare pas TypeScript 7.
OQ-7 demandait de le comparer à `orval` et `@hey-api/openapi-ts`.

## Essai

Génération depuis `openapi.json` (`GET /health`), appel compilé avec TypeScript 5.9.3 et 7.1.2,
réglages du front (`moduleResolution: bundler`), génération répétée deux fois.

| Critère | openapi-typescript 7.13.0 | @hey-api/openapi-ts 0.99.0 | orval 8.54.0 |
| --- | --- | --- | --- |
| Compile TS 5.9 / TS 7.1 | oui / oui | oui / oui | oui / oui |
| TS 7 déclaré | non (`^5.x`) | oui (`>=6`) | pas de contrainte |
| Maintenance | en maintenance | active | active |
| Dépendance runtime | `openapi-fetch` | aucune | aucune |
| Reproductible | oui | oui | oui |
| Erreurs séparées des données | oui | oui | non : une 500 passe pour un succès |

## Décision

`@hey-api/openapi-ts`, version exacte 0.99.0.

Raison : seul candidat à la fois compatible TypeScript 7, maintenu, et qui sépare `data` et `error`,
ce qui correspond aux erreurs RFC 9457 (AD-18) et à l'écran « Serveur injoignable ».

## Conséquences

- Version exacte dans `package.json`, car l'outil est en 0.x : chaque montée de version se relit.
- Client généré dans `frontend/src/api/` et commité ; la CI régénère et échoue s'il y a un diff.
- `"DOM.Iterable"` ajouté à `lib` dans `tsconfig.app.json`.
- Le passage à TypeScript 7 reste un choix à part, non bloqué par le générateur.
