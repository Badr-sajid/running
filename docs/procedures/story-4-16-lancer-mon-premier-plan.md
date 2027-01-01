# Story 4.16 — Lancer mon premier Plan

Passer de l'essai à l'usage réel, avec le semi-marathon de fin avril 2027 comme
Objectif, sans attendre (AR64). Ordre imposé par AR60 : effacer l'essai, seuil réestimé,
Profil validé, **puis seulement** publication activée.

## Avant

- Le VPS lit le **vrai** compte intervals.icu (`docs/procedures/passage-au-vrai-compte.md`).
- La porte de lancement est verte : `tools/launch_check.py` finit par
  « Lancement autorisé. » (`docs/procedures/story-4-15-porte-de-lancement.md`).
- Une sauvegarde toute fraîche :
  `dc exec worker /app/.venv/bin/python tools/backup_now.py`, puis ✅ sur Synchro.

## Étapes, sur le VPS

**Ne lance pas `reset_trial` si ton vrai Plan existe déjà** : il l'effacerait, avec ton
Profil validé et tes Ressentis. L'outil ne sert qu'à retirer un état d'essai.

```
dc exec worker printenv PUBLICATION_ENABLED          # false : rien ne part encore
dc exec worker /app/.venv/bin/python -m running.bootstrap.reset_trial --yes-trial
# ✓ état d'essai effacé : Profil à valider de nouveau, seuil réestimé
```

L'outil de la story 4.1 efface Profil validé, seuils, Plans, rattachements,
Ressentis, avis et notes d'essai. L'historique importé (le lac) et les coûts des
appels au LLM restent.

## Sur l'iPhone

1. Profil : relis le seuil réestimé (corrige-le si besoin), tes jours et tes
   blessures, puis **valide le Profil**.
2. Ne crée pas encore de Plan.

## Activer la publication

```
nano /opt/running/.env            # PUBLICATION_ENABLED=true
dc up -d worker
dc exec worker printenv PUBLICATION_ENABLED          # true
```

## Le premier Plan

1. Plan → nouvel Objectif, puis « Créer mon plan ».
2. Si tu reprends après un arrêt d'au moins 14 jours, l'app refuse et donne la date
   à partir de laquelle la génération redevient possible (AR54) : attends ce jour.
3. Relis le Plan proposé, puis « Valider le plan ». La règle d'usage s'affiche
   au-dessus du bouton, puis sur le Plan actuel (AR61) :
   **malade ou blessé : passe par « Empêchement », ton plan s'adapte.**
4. Synchro → Publication : ✅ en moins d'une minute ; la première Séance apparaît
   dans le calendrier intervals.icu, puis sur la montre après son envoi par HealthFit (comme en story 1.5).

## Si quelque chose cloche

- Publication ⚠️ : la cause est affichée ; rien n'est perdu, l'envoi reprend seul.
- Mauvais Plan : « Arrêter le plan » retire les Séances à venir de la montre.
- Retour arrière complet : restaurer la sauvegarde d'avant le lancement
  (`docs/procedures/sauvegarde-et-restauration.md`).
