# Public deployment preparation

This profile keeps the API private to the Docker network and exposes only Caddy on TCP 80/443. The application port is not published to the host. Caddy obtains and renews the HTTPS certificate automatically after the chosen FQDN resolves to the VPS and ports 80/443 are approved.

Before deployment, replace `PUBLIC_DOMAIN` with the approved FQDN in a VPS-only `deploy/.env` file. Do not commit that file. Required DNS is:

```text
<chosen-fqdn>  A  89.58.39.50
```

Then validate and start only after explicit approval. Supply the exact reviewed commit being deployed so `/health` and the proof endpoint bind to the same source revision:

```bash
XAGENT_REVIEW_COMMIT=<40-character-reviewed-commit> docker compose --env-file deploy/.env -f deploy/docker-compose.prod.yml config
XAGENT_REVIEW_COMMIT=<40-character-reviewed-commit> docker compose --env-file deploy/.env -f deploy/docker-compose.prod.yml up -d --build powered-site-qualifier
```

The API uses only the seller/pay-to account ID and Blocky402 testnet configuration. The buyer key stays outside the API container and is not required by this service.

The current template provides request-body limits, security headers, automatic HTTP-to-HTTPS redirect, rotated Caddy access logs, Docker log rotation, non-root API execution, read-only filesystems, dropped capabilities, no Docker socket, no host networking, and 1 vCPU/1 GiB API limits. Caddy's standard image is used without third-party rate-limit plugins; rate limiting remains an explicit edge/firewall approval item before public exposure.

## Evidence-first upgrade: stage, release and rollback

Do **not** run this against a live VPS without authorized access and the reviewed
release decision. No production deployment is implied by a green CI run.
Production retains the legacy image tag default for backward compatibility,
but this upgraded release must supply `QUALIFIER_IMAGE_TAG` and
`XAGENT_REVIEW_COMMIT` as the **same exact reviewed 40-character Git commit**.
That keeps the previous tag and image available for rollback.

### 1. Record the previous deployment

From the server's authorized existing deployment, identify the actual Compose
project name, directory, currently active container image ID/tag, current commit
reported by `/health`, Caddy configuration path, and existing private environment
file. Do not log or expose environment values. Confirm the existing project/volume
names; never launch a second Caddy on ports 80/443. Preserve prior source/config
files in a private rollback location and tag the existing image ID with a unique
rollback tag. Example, after verifying the actual old image ID:

```bash
docker tag "$OLD_IMAGE_ID" "powered-site-qualifier:$ROLLBACK_TAG"
```

Do not modify unrelated VPS services, firewall, DNS, certificates, wallets, or
existing payment configuration. Do not use an old image label for the new build.

### 2. Build and stage the exact reviewed commit

Create a separate clean Git worktree from the verified release commit. Run all
local quality gates from the README and check the exact public GitHub CI run
against that commit. Build the new image with a commit-specific tag in the
staging worktree (pick and verify a free loopback port):

```bash
REVIEWED_SHA="$(git rev-parse HEAD)"
test "${#REVIEWED_SHA}" -eq 40
docker build --tag "powered-site-qualifier:$REVIEWED_SHA" .
docker run --detach --rm --name "qualifier-stage-${REVIEWED_SHA:0:12}" \
  --read-only --cap-drop ALL --security-opt no-new-privileges \
  --pids-limit 64 --memory 1g --cpus 1 \
  --tmpfs /tmp:size=16m,noexec,nosuid,nodev \
  --publish 127.0.0.1:18787:8787 \
  -e "XAGENT_REVIEW_COMMIT=$REVIEWED_SHA" -e X402_MODE=disabled \
  "powered-site-qualifier:$REVIEWED_SHA"
curl --fail --silent http://127.0.0.1:18787/health
curl --fail --silent -H 'Content-Type: application/json' \
  -d @examples/site-future-energy.json http://127.0.0.1:18787/v1/qualify \
  | python -c 'import sys,json; r=json.load(sys.stdin); assert r["classification"]=="NEEDS DEVELOPMENT"; assert r["method"]["hard_gates_override_weighted_score"]'
curl --fail --silent http://127.0.0.1:18787/agentic/agent-manifest.json >/dev/null
docker stop "qualifier-stage-${REVIEWED_SHA:0:12}"
```

Compare both synthetic ready/future/conflict scenarios; verify source SHA and
all endpoint behavior, browser workbench, and no paid testnet settlement. Validate
the candidate Caddyfile without binding ports, using the existing official Caddy
image and approved `PUBLIC_DOMAIN`; supply a temporary log directory if needed.
Use `docker compose config --quiet` with the actual private environment file
and new commit/tag. Never print raw interpolated configuration.

### 3. Controlled production promotion

Only after staging succeeds, use the actual existing Compose project and
preserved environment, never a new project. Set:

```bash
export QUALIFIER_IMAGE_TAG="$REVIEWED_SHA"
export XAGENT_REVIEW_COMMIT="$REVIEWED_SHA"
```

Use the reviewed production Compose definition and the approved existing
private environment file in the unchanged project. Confirm the new image
and effective configuration without printing secrets, then update just
`powered-site-qualifier` with `up -d --no-deps --no-build`. Apply the reviewed
Caddy configuration to the **same existing Caddy project** with an isolated
validation/reload appropriate to its actual bind mount; do not recreate or
reload any other reverse-proxy services.

Verify publicly over HTTPS:

- `/health` and `/.well-known/xagent-verification.json` report the same exact
  reviewed commit. The legacy API index remains available.
- `POST /v1/qualify` returns the known ready case and refuses READY for
  `examples/site-future-energy.json` even with future expansion. Evidence
  conflicts, input errors, and unknowns behave as tested.
- Unpaid `POST /v1/paid/qualify` returns 402 with payment requirements; no
  signed transaction or settlement is needed.
- `/agentic/` and its manifest/network/runtime load, public manifests have
  CORS access; `/agentic/bridge/action-bridge.html` can be framed for the
  synthetic-only protocol, while root and other routes retain
  `X-Frame-Options: DENY`.
- Exercise the real browser form and one supported authorized, spend-limited
  model if available. Record precisely what was actually tested. Preserve the
  public source commit and test evidence for any competition submission.

If any required check fails, do not claim success. Restore the saved previous
source/Compose/Caddy configuration, set `QUALIFIER_IMAGE_TAG` to the preserved
rollback tag and `XAGENT_REVIEW_COMMIT` to the actual previous release commit,
and redeploy only these same two services with the existing project. Recheck
health and previous behavior and keep the failed new image for diagnosis. No
unrelated service restarts or secret changes.
