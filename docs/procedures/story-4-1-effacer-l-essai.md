# Story 4.1 — Effacer l'état d'essai avant la story 4.2 (AR73)

Le Profil a été validé une première fois pour les essais. Une fois la story 4.2 déployée, chaque Course courue depuis cette validation demanderait un Ressenti. L'effacement remet l'app au moment qui suit l'import. Sur le VPS, il se lance **une fois, avant de déployer la 4.2**.

| Effacé | Gardé |
| --- | --- |
| La validation du Profil et ses indisponibilités | L'historique importé et le lake |
| Les Seuils d'allure (un nouveau est estimé aussitôt) | Les coûts de l'IA (`llm_call`) |
| Les Objectifs, Plans, Séances et rattachements | Les jeux de paramètres |
| Les demandes de publication (outbox) | Le statut de synchro |

L'effacement est **refusé tant que `PUBLICATION_ENABLED=true`**, car le calendrier d'intervals.icu contiendrait alors de vraies Séances. Il n'écrit rien dans intervals.icu.

## Sur le VPS

```bash
cd /opt/running
dc exec worker printenv PUBLICATION_ENABLED                                   # false
dc exec worker /app/.venv/bin/python -m running.bootstrap.reset_trial --yes-trial
# ✓ état d'essai effacé : Profil à valider de nouveau, seuil réestimé
```

Ensuite, déploie la 4.2. Dans l'app, valide de nouveau ton Profil et ton Seuil d'allure. Seules les Courses courues après cette validation demanderont un Ressenti.

## Vérifier

| Contrôle | Attendu |
| --- | --- |
| L'app | L'écran « Ton profil coureur », avec un seuil proposé |
| L'onglet Plan | « Aucun Plan » |
| Le Profil, section Coût de l'IA | Le même montant qu'avant l'effacement |
