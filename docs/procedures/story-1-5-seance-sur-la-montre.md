# Story 1.5 — Recevoir la Séance de test sur la montre

> **Archivé.** Story validée le 01/01/2027 avec le vrai Plan publié par l'outbox. L'outil `tools/trial_workout.py` a été retiré (story 3.12, AD-5) : cette procédure ne peut plus être rejouée.

Ce qu'il faut faire à la main, sur **ton vrai compte** intervals.icu, depuis la version déployée sur le VPS (AD-19 amendé). L'outil n'écrit qu'**une** Séance, toujours la même, et refuse d'écrire si la clé n'est pas celle du compte nommé par `--athlete`.

## Avant

1. Un tag à CI verte est déployé sur le VPS (`deploy/deploy.sh`).
2. Dans `/opt/running/.env`, ajoute la clé API de ton vrai compte : `INTERVALS_API_KEY=…`.
3. Choisis **un jour sans autre séance prévue à la montre**, et note-le : `JOUR=AAAA-MM-JJ`.
4. Sur le VPS, dans `/opt/running` :
   ```bash
   alias trial='dc --profile trial run --rm intervals-trial tools/trial_workout.py'
   trial account
   ```
   Note l'identifiant du compte (`i…`) et **ton seuil d'allure d'origine**.

## Les trois cas (AR69)

Pour chaque cas :
1. règle le seuil d'allure dans intervals.icu (*Settings → Run*) ;
2. lance les commandes ;
3. ouvre HealthFit, envoie la Séance sur la montre, et regarde la Séance sur la montre ;
4. remplis le tableau.

```bash
trial publish --athlete i… --day $JOUR
trial fit      # ce que le fichier contient, Bloc par Bloc
```

| Cas | Seuil dans intervals.icu | `trial fit` : cibles d'allure | Sur la montre : Blocs et allures | Verdict |
| --- | --- | --- | --- | --- |
| Renseigné | ta valeur d'origine | | | |
| Vide | effacé | attendu : `none` (essai OQ-1) | | |
| Périmé | une valeur fausse, par exemple 6:00/km | attendu : inchangé (valeurs absolues) | | |

## Après

1. Remets **ta valeur de seuil d'origine**, puis vérifie-la avec `trial account`.
2. Laisse la Séance en place si tu la cours pour la story 1.6. Sinon : `trial delete --athlete i…`.
3. Garde `INTERVALS_API_KEY` dans `/opt/running/.env` : l'import et la synchro s'en servent aussi.

## Si des cibles se perdent

On rouvre dans l'architecture l'écriture du seuil **par l'outbox** (AD-5). On ne le règle jamais à la main pendant l'usage.
