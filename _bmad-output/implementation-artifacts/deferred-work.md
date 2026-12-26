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
- **[1.3] Non vérifié : un Bloc en durée avec cible d'allure pourrait revenir en distance.** `_read_step` (`adapters/intervals/workout_format.py`) garde la distance dès que `raw["distance"]` est non nul. La fixture n'a aucun Bloc `- 10m 4:30-4:40/km Pace` ; si intervals.icu y ajoute une distance estimée, la relecture n'est plus identique (FR9). Pour trancher : publier ce Bloc sur le compte de test et regarder son `workout_doc`. Gravité si vrai : moyenne.
- **[1.3] `IntervalsCalendar.get()` télécharge tout le calendrier à chaque appel, et le limiteur est propre à chaque instance.** Acceptable pour une seule Séance de test ; à revoir avant que l'outbox de l'epic 3 n'utilise le port (fenêtre de dates autour de `workout.day`, limiteur partagé par processus).
- **[1.3] Le domaine ne porte pas la plage en bpm que l'ADR 0003 désigne comme référence de la Conformité.** `HrZones` ne contient que des numéros de zone intervals.icu ; à ajouter quand le `step` sera stocké, pour que les zones ne deviennent pas la cible FC du domaine.
- **[1.2] Critères 3 et 4 (hors Tailscale, redémarrage du VPS) non vérifiés, mise en place du VPS non documentée (constat D1).** Raison du report (décision de Badr) : pas de VPS loué tant qu'aucune story n'en a besoin ; le déploiement est éprouvé en local (VM OrbStack). À faire à la location : section « Mettre en place le VPS » (Tailscale, `tailscale serve --bg 8080`, Docker au démarrage, `/opt/running/.env`, packages GHCR publics, `jq` sur le Mac) et preuve des deux critères (`nc` hors tailnet, reboot puis `/api/health`).
