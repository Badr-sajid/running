# Mettre en place le VPS (story 1.2)

Ce qu'il faut faire une fois, à la main, pour qu'un serveur neuf fasse tourner l'application. Seul Tailscale y donne accès (AD-17), et aucun port n'est ouvert sur Internet. Fait le 27/12/2026 sur un Hetzner CAX11, puis comptes séparés le 02/01/2027.

Le serveur héberge aussi une autre application, chacune avec son compte, son Docker et sa clé SSH :

| Compte | Rôle | Droits |
| --- | --- | --- |
| `admin` | Administrer le serveur | `sudo`, avec mot de passe |
| `running` | Faire tourner cette application | Aucun droit d'administration, son propre Docker |

`running` ne doit jamais rejoindre les groupes `sudo` ou `docker` : le second donne aussi les droits de root, donc l'accès à l'autre application.

## Le serveur

Console Hetzner, **Add Server** :

| Réglage | Valeur |
| --- | --- |
| Location | Falkenstein ou Nuremberg (le CAX n'existe qu'en Allemagne et en Finlande) |
| Image | Ubuntu 24.04 |
| Type | Shared vCPU, Arm64 (Ampere), **CAX11** : 2 vCPU, 4 Go, 40 Go. À défaut, un CX23 x86 : les images sont aussi construites en amd64 |
| Networking | IPv4 et IPv6 publiques. Sans IPv4, GHCR passe mal |
| SSH keys | La clé publique `id_ed25519_admin` du Mac (voir ci-dessous) |
| Firewalls | `running-fw` : une seule règle entrante, TCP 22, depuis l'IP du Mac (`curl -4 ifconfig.me`, suffixe `/32`). Aucune règle sortante |
| Backups | Activés, en attendant les sauvegardes chiffrées (AR43) |
| Name | `running-vps` |

## 1. Le Mac

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_admin -C "admin-vps"       # avec une passphrase
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_running -C "running-vps"   # avec une autre passphrase
ssh-add --apple-use-keychain ~/.ssh/id_ed25519_admin ~/.ssh/id_ed25519_running
pbcopy < ~/.ssh/id_ed25519_admin.pub                                  # à coller chez Hetzner
command -v jq                                                         # deploy.sh en a besoin
```

À la fin de `~/.ssh/config` :

```
Host running-vps
  User running
  IdentityFile ~/.ssh/id_ed25519_running
  IdentitiesOnly yes
  AddKeysToAgent yes
  UseKeychain yes

Host admin-vps
  HostName running-vps
  User admin
  IdentityFile ~/.ssh/id_ed25519_admin
  IdentitiesOnly yes
  AddKeysToAgent yes
  UseKeychain yes
```

Sans ces blocs, `ssh running-vps` utilise l'utilisateur et la clé par défaut du Mac, et le serveur répond `Permission denied (publickey)`.

## 2. Les comptes `admin` et `running`

Depuis le Mac :

```bash
scp -i ~/.ssh/id_ed25519_admin ~/.ssh/id_ed25519_running.pub root@<IPv4>:
ssh -i ~/.ssh/id_ed25519_admin root@<IPv4>
```

Sur le serveur, en root :

```bash
apt update && apt -y upgrade
adduser --gecos "" admin                          # mot de passe à garder : seul accès à sudo
usermod -aG sudo admin
rsync --archive --chown=admin:admin ~/.ssh /home/admin
adduser --disabled-password --gecos "" running    # ni mot de passe, ni sudo
install -d -o running -g running -m 700 /home/running/.ssh
install -o running -g running -m 600 id_ed25519_running.pub /home/running/.ssh/authorized_keys
printf 'PermitRootLogin no\nPasswordAuthentication no\n' > /etc/ssh/sshd_config.d/90-running.conf
sshd -t && systemctl restart ssh
```

Garde la session root ouverte et vérifie dans un second terminal : `ssh -i … admin@<IPv4>` marche et `sudo whoami` y affiche `root` ; `ssh -i … running@<IPv4>` marche et `sudo whoami` y est refusé ; `ssh … root@<IPv4>` est refusé.

## 3. Docker

Chaque application a son Docker sans droits d'administration (« rootless »). Celui du système ne sert pas.

Avec le compte `admin` :

```bash
curl -fsSL https://get.docker.com -o get-docker.sh && sudo sh get-docker.sh && rm get-docker.sh
sudo apt-get install -y uidmap
sudo systemctl disable --now docker.service docker.socket
sudo loginctl enable-linger running      # Docker reste en marche sans session ouverte
```

Puis, connecté en SSH avec le compte `running` :

```bash
dockerd-rootless-setuptool.sh install
docker context use rootless
docker run --rm hello-world && docker compose version
docker info --format '{{.SecurityOptions}}'      # doit contenir « rootless »
```

## 4. Tailscale

Avec le compte `admin` :

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo systemctl enable --now tailscaled
sudo tailscale up --hostname running-vps      # ouvrir le lien affiché dans le navigateur du Mac
sudo tailscale serve --bg 8080                 # jamais « funnel »
tailscale serve status                         # https://running-vps.<tailnet>.ts.net (tailnet only)
```

Dans la console d'administration Tailscale :
- sur la machine, **Disable key expiry**, sinon elle sort du tailnet au bout de 180 jours ;
- dans **DNS**, **MagicDNS** et **HTTPS Certificates** activés.

Depuis le Mac, `ssh running-vps` doit ouvrir `running@running-vps`, et `ssh admin-vps` doit ouvrir `admin@running-vps`.

## 5. Fermer le port 22 public

Une fois `ssh running-vps` et `ssh admin-vps` vérifiés par le tailnet, supprime la règle TCP 22 de `running-fw`. Le pare-feu reste attaché, sans règle entrante. Tailscale n'a besoin d'aucun port entrant.

En cas de problème, le bouton **Console** de la page du serveur, chez Hetzner, ouvre un terminal sans passer par le réseau.

## 6. Les secrets : `/opt/running/.env`

Avec le compte `admin` :

```bash
sudo install -d -o running -g running -m 700 /opt/running
```

Puis avec le compte `running` :

```bash
cd /opt/running && umask 077
cat > .env <<EOF
POSTGRES_PASSWORD=$(openssl rand -hex 24)
APP_DB_PASSWORD=$(openssl rand -hex 24)
DBT_DB_PASSWORD=$(openssl rand -hex 24)
LAKE_DB_PASSWORD=$(openssl rand -hex 24)
INTERVALS_API_KEY=
EOF
nano .env     # coller la clé du vrai compte intervals.icu, jamais avec echo
awk -F= '/^[A-Z]/ {print $1, "→", length($2), "caractères"}' .env   # vérifier sans afficher
```

Le fichier doit être en `-rw------- running running`, avec les quatre mots de passe à 48 caractères.

## 7. Le raccourci `dc`

`compose.prod.yaml` exige `APP_VERSION`. `deploy.sh` la définit lui-même, mais une commande tapée à la main ne la connaît pas. Ajoute au `~/.bashrc` du compte `running` :

```bash
dc() {
  (cd /opt/running && APP_VERSION="$(cat DEPLOYED_VERSION)" \
    docker compose -f compose.yaml -f compose.prod.yaml "$@")
}
```

Exemples : `dc ps`, `dc logs --tail 50 worker`, `dc --profile trial run --rm lake-trial /app/.venv/bin/python tools/trial_sync.py`.

## 8. Déployer

Les paquets `running-api` et `running-web` de GHCR doivent être publics (*Package settings → Change visibility*). Ils ne contiennent aucun secret, et la CI le vérifie. Ensuite, depuis le Mac :

```bash
git tag -a vX.Y.Z -m "…" && git push origin vX.Y.Z   # attendre le workflow Release vert
DEPLOY_HOST=running-vps deploy/deploy.sh X.Y.Z        # → ✓ X.Y.Z déployée sur running-vps
```

Sur l'iPhone, avec Tailscale : `https://running-vps.<tailnet>.ts.net`, puis **Partager → Sur l'écran d'accueil**.

## 9. Preuves de la story 1.2

| Critère | Commande | Attendu |
| --- | --- | --- |
| Rien n'écoute hors boucle locale (NFR2) | `sudo ss -tlnp` sur le VPS, avec `admin` | Pour cette application, `127.0.0.1:8080` seulement, pas de `5432` |
| Aucun port joignable hors tailnet (NFR2, AR39) | Sur le Mac, `tailscale down`, puis `for p in 22 80 443 8080 5432; do nc -vz -G 5 <IPv4> $p; done` | Tous en échec ; l'iPhone en 4G sans Tailscale n'ouvre pas l'app |
| L'app tourne Mac éteint | L'iPhone en 4G, avec Tailscale | L'écran d'accueil s'affiche |
| Retour après redémarrage (NFR1) | `ssh -t admin-vps sudo reboot`, puis `curl -fsS --retry 20 --retry-connrefused --retry-delay 5 https://running-vps.<tailnet>.ts.net/api/health` | `{"status":"ok"}` sans rien relancer ; `tailscale serve status` et `dc ps` sont intacts |

Résultat du 27/12/2026 : les quatre critères sont vérifiés. Le retour après redémarrage reste à revérifier depuis la séparation des comptes du 02/01/2027.
