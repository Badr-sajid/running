# Sauvegarde et restauration (story 4.14)

Chaque nuit à 01:30 (heure du serveur), le worker sauvegarde en un lot : la base `app`
(Profil, Plans, Ressentis…), le catalogue du lac (base `lake`) et ses fichiers Parquet.
Il le fait sous le verrou du lac : aucune synchro ni maintenance n'écrit pendant ce
temps, donc le catalogue et les fichiers concordent. restic chiffre sur le serveur
avant l'envoi ; les sauvegardes de plus de 30 jours sont oubliées.

Chaque dimanche à 02:30, la maintenance du lac (fusion des petits fichiers, snapshots
de plus de 7 jours expirés, fichiers inutiles supprimés) prend le même verrou.

L'écran Synchro montre le volet **Sauvegarde** : ✅ avec l'heure de la dernière, ou ⚠️
avec la cause (non configurée, copie impossible, envoi impossible, nettoyage
impossible, aucune sauvegarde depuis plus de 36 h).

## 1. Mettre en place (une fois)

1. Choisis un stockage compatible S3 **chez un autre fournisseur que le VPS** (un
   bucket privé, une clé d'accès limitée à ce bucket).
2. Génère le mot de passe de chiffrement : `openssl rand -hex 32`.
   **Range-le hors du serveur et hors du fournisseur** : gestionnaire de mots de
   passe, et une copie papier. Sans lui, aucune sauvegarde n'est lisible.
3. Sur le VPS, ajoute à `/opt/running/.env` avec `nano` (jamais avec `echo`) :
   `RESTIC_REPOSITORY`, `RESTIC_PASSWORD`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`
   (voir `deploy/.env.example`). Vérifie sans afficher :
   `awk -F= '/^RESTIC|^AWS/ {print $1, "→", length($2), "caractères"}' /opt/running/.env`
4. Redémarre le worker pour qu'il lise ces variables, puis crée le dépôt :
   ```
   dc up -d worker
   dc exec worker restic init
   ```
5. Lance une première sauvegarde et regarde l'écran Synchro une minute après :
   ```
   dc exec worker /app/.venv/bin/python tools/backup_now.py
   dc exec worker restic snapshots
   ```

## 2. Restaurer sur une instance vierge (essai obligatoire avant le lancement, AR43)

Sur une machine neuve (ou un VPS de test), avec le même `.env` et la même version :

```
dc up -d postgres
dc run --rm db-init                 # rôles et bases vides, sans migration
dc run --rm --no-deps worker /app/.venv/bin/python tools/restore_backup.py
dc up -d                            # migrate ne trouve rien à faire
```

L'outil refuse une base qui contient déjà des tables. Il récupère la dernière
sauvegarde (`--snapshot ID` pour une autre, liste avec `dc run --rm --no-deps worker
restic snapshots`), recharge les deux bases et les fichiers du lac, puis compte :
Profil, Plans, Séances, Courses rattachées, Ressentis, Courses du lac. Compare avec
l'ancienne instance, puis ouvre l'app : Profil, Plans et Courses doivent être
identiques. Note la date de l'essai réussi : la porte de lancement (story 4.15) la
demande.

## 3. Si le volet affiche ⚠️

- *non configurée* : une variable `RESTIC_*` manque dans `.env` (étape 1.3).
- *copie impossible* : `dc logs --tail 50 worker` (pg_dump) ; souvent la base.
- *envoi impossible* : stockage injoignable, clé refusée ou bucket plein.
- *nettoyage impossible* : la sauvegarde est faite, l'oubli des anciennes a échoué.
- *aucune depuis 36 h* : le worker était arrêté la nuit ; `dc ps`, puis
  `tools/backup_now.py`.
