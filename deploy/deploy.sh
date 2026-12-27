#!/usr/bin/env bash
# Deploy a released version to the server, from the Mac:
#   DEPLOY_HOST=user@host deploy/deploy.sh 0.1.0
# The server only needs Docker and /opt/running/.env (POSTGRES_PASSWORD), created once by hand.
# Written for the Mac's bash 3.2: no associative arrays, no ${var,,}.
set -euo pipefail

REPO="Badr-sajid/running"
IMAGE_PREFIX="ghcr.io/badr-sajid"
REMOTE_DIR="/opt/running"

fail() { echo "✗ $*" >&2; exit 1; }
step() { echo "→ $*"; }

version="${1:-}"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || fail "usage : DEPLOY_HOST=user@host $0 X.Y.Z"
host="${DEPLOY_HOST:-}"
[ -n "$host" ] || fail "DEPLOY_HOST manquant, par exemple DEPLOY_HOST=vps-test@orb"
tag="v$version"
here="$(cd "$(dirname "$0")" && pwd)"

step "Tag $tag sur GitHub"
# "^{}" resolves an annotated tag to its commit; a lightweight tag has no such line.
tag_sha=$(git -C "$here" ls-remote origin "refs/tags/$tag^{}" | cut -f1)
[ -n "$tag_sha" ] || tag_sha=$(git -C "$here" ls-remote origin "refs/tags/$tag" | cut -f1)
[ -n "$tag_sha" ] || fail "le tag $tag n'existe pas sur GitHub"

step "CI du tag (workflow Release)"
runs=$(curl -fsS "https://api.github.com/repos/$REPO/actions/workflows/release.yml/runs?branch=$tag&event=push&per_page=1") \
  || fail "API GitHub injoignable"
run_sha=$(echo "$runs" | jq -r '.workflow_runs[0].head_sha // ""')
status=$(echo "$runs" | jq -r '.workflow_runs[0].status // "absent"')
conclusion=$(echo "$runs" | jq -r '.workflow_runs[0].conclusion // "absent"')
# Comparing the commit guards against a tag moved after its CI ran.
[ "$run_sha" = "$tag_sha" ] || fail "aucun run Release pour le commit du tag $tag : déploiement refusé"
if [ "$status" != "completed" ] || [ "$conclusion" != "success" ]; then
  fail "la CI du tag $tag n'est pas verte ($status, $conclusion) : déploiement refusé"
fi

step "Images sur GHCR"
for image in running-api running-web; do
  docker manifest inspect "$IMAGE_PREFIX/$image:$version" > /dev/null 2>&1 \
    || fail "image $IMAGE_PREFIX/$image:$version introuvable (publique ?)"
done

step "Fichiers vers $host:$REMOTE_DIR"
scp -q "$here/compose.yaml" "$here/compose.prod.yaml" "$here/Caddyfile" "$here/postgres-roles.sql" "$host:$REMOTE_DIR/"

step "Déploiement sur $host"
# The quoted heredoc runs as-is on the server; only APP_VERSION and REMOTE_DIR come from here,
# expanded on the Mac on purpose (the version was validated above).
# shellcheck disable=SC2029
ssh "$host" "APP_VERSION=$version REMOTE_DIR=$REMOTE_DIR bash -s" <<'REMOTE'
set -euo pipefail
umask 077 # backups will hold personal data: readable by the deploy user only
cd "$REMOTE_DIR"
[ -f .env ] || { echo "✗ $REMOTE_DIR/.env manquant" >&2; exit 1; }
mkdir -p backups # absent on a fresh server; created 0700 by the umask above
export APP_VERSION
compose() { docker compose -f compose.yaml -f compose.prod.yaml "$@"; }

# Pull first: if it fails, the running version is left untouched.
echo "  pull des images $APP_VERSION"
compose pull --quiet

echo "  PostgreSQL"
compose up -d --wait postgres

dump="backups/app-$(date -u +%Y%m%dT%H%M%SZ)-before-$APP_VERSION.dump"
echo "  pg_dump → $dump"
# </dev/null: this script reaches bash on stdin, and exec would otherwise swallow the rest of it.
compose exec -T postgres pg_dump -U running -d app --format=custom < /dev/null > "$dump"
[ -s "$dump" ] || { echo "✗ sauvegarde vide : déploiement arrêté" >&2; exit 1; }

echo "  migrations, API et front"
if ! compose up -d --wait --remove-orphans; then
  compose ps -a
  compose logs --tail 50 migrate api worker
  echo "✗ démarrage en échec ; sauvegarde : $dump" >&2
  exit 1
fi

health=$(curl -fsS --retry 10 --retry-connrefused --retry-delay 1 http://127.0.0.1:8080/api/health || true)
[ "$health" = '{"status":"ok"}' ] || { echo "✗ /api/health répond : ${health:-rien}" >&2; exit 1; }

echo "$APP_VERSION" > DEPLOYED_VERSION
REMOTE

echo "✓ $version déployée sur $host"
