# Passer du compte de test au vrai compte intervals.icu

Depuis le 28/12/2026, le VPS lit le **compte de test** (i868657). Ce compte contient des Courses synthétiques et les essais de la montre. Au passage au vrai compte, l'app repart de zéro, sinon les données de test se mélangent aux vraies.

L'architecture ne change pas. Seuls trois éléments changent : la clé dans `/opt/running/.env` et les deux volumes Docker. Le premier contient la base `app` et le catalogue `lake`, le second les fichiers Parquet du lake.

## Ce qui est effacé, ce qui reste

| Effacé | Reste |
| --- | --- |
| Base `app` : athlète, historique importé, Profil, Seuil d'allure, Objectif, Plans, Séances, outbox, appels LLM, jobs | `/opt/running/.env`, sauf `INTERVALS_API_KEY`, qui change |
| Catalogue `lake` et volume `lakedata` : `bronze`, `silver`, `gold` | Les fichiers de déploiement, Tailscale, le pare-feu |
| Le cache hors ligne de l'app sur l'iPhone | Les sauvegardes `backups/`, à supprimer à la main (étape 6) |

Rien n'est écrit dans intervals.icu, ni sur le compte de test ni sur le vrai compte.

## Avant

1. Les stories 1.5 et 1.6 sont faites sur le compte de test, et la Séance de test est supprimée de ce compte (`trial delete --athlete i868657`).
2. Ton seuil d'allure est réglé dans *Settings → Run* sur ton **vrai** compte. L'app ne l'écrit jamais (AD-27).
3. Tu as ta clé API du vrai compte (*Settings → Developer Settings*).

## Étapes, sur le VPS

```bash
ssh running-vps
cd /opt/running
```

**1. Dernière sauvegarde du compte de test.** C'est un filet, au cas où tu voudrais relire un état d'avant.
```bash
dc exec -T postgres pg_dump -U running -d app --format=custom < /dev/null > backups/app-$(date -u +%Y%m%dT%H%M%SZ)-compte-de-test.dump
ls -l backups | tail -2          # le fichier n'est pas vide
```

**2. Arrêter la stack.**
```bash
dc down
dc ps -a                         # aucun conteneur
```

**3. Effacer les deux volumes.** Repère d'abord leurs noms exacts : le préfixe est celui du projet Compose, `running` par défaut.
```bash
docker volume ls | grep -E 'pgdata|lakedata'
docker volume rm running_pgdata running_lakedata      # les noms affichés juste au-dessus
docker volume ls | grep -E 'pgdata|lakedata'          # plus rien
```

**4. Changer la clé.** Colle-la à la main, jamais avec `echo`.
```bash
nano .env                        # remplacer la valeur de INTERVALS_API_KEY
awk -F= '/^[A-Z]/ {print $1, "→", length($2), "caractères"}' .env
```
Garde `PUBLICATION_ENABLED=false` jusqu'au premier Plan accepté.

**5. Relancer.** `db-init` recrée les rôles et la base `lake`, `migrate` recrée les tables, puis l'API, le worker et le front démarrent.
```bash
dc up -d --wait
dc ps                            # api, worker, web : Up (healthy) ; migrate et db-init : Exited (0)
dc --profile trial run --rm intervals-trial tools/trial_workout.py account   # doit afficher ton vrai identifiant, pas i868657
```

**6. Supprimer les sauvegardes du compte de test,** une fois le vrai import terminé et vérifié.
```bash
ls backups/
rm backups/<fichiers du compte de test>
```

## Sur l'iPhone

1. Supprime l'app de l'écran d'accueil (appui long → *Supprimer l'app*). iOS efface alors son stockage, donc le cache hors ligne qui contient des données de test.
2. Ouvre `https://running-vps.<tailnet>.ts.net` dans Safari, puis *Partager → Sur l'écran d'accueil*.
3. L'accueil s'affiche : l'onboarding repart du début.

## Vérifier

| Contrôle | Attendu |
| --- | --- |
| `curl -fsS https://running-vps.<tailnet>.ts.net/api/health` | `{"status":"ok"}` |
| L'app | Écran d'accueil, puis Import de l'historique |
| Après l'import | Tes vraies Courses, sans aucune date `synthetic-…` ; le seuil proposé est ton vrai seuil |
| `dc logs --tail 50 worker` | Pas de Traceback |

Ensuite :
- la story 2.2 peut passer à `done` ;
- les essais 1.5 et 1.6 sont refaits sur le vrai compte ;
- le jugement 3.18 peut avoir lieu avec ton vrai Profil.

## Revenir en arrière

Pour retrouver le compte de test, le plus sûr est de refaire la même procédure en sens inverse :
1. refais les étapes 2 et 3 ;
2. remets la clé du compte de test ;
3. relance avec `dc up -d --wait`, puis refais l'onboarding.

L'import reconstruit l'historique et le lake depuis intervals.icu. La sauvegarde de l'étape 1 n'est qu'un filet. Restaurer la base `app` seule laisserait un lake vide.
