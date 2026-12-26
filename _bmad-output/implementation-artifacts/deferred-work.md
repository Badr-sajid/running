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
