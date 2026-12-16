# Branching and releases

```text
feature/* ──PR──► develop ──deploy──► staging
                    │
                    └──PR──► main ──deploy──► production
```

## Branches

| Branch | Purpose |
| --- | --- |
| `develop` | Integration branch. Every push runs CI; a successful CI run deploys to staging (disable with `STAGING_ENABLED=false`). |
| `main` | Production. Accepts PRs from `develop` only. A successful CI run deploys to production (GitHub Environment can require your approval). |

## Protecting the branches

GitHub does not store branch protection in the repository. Apply the recommended rules with:

```bash
./scripts/setup_branch_protection.sh OWNER/REPO
```

Or configure them in the GitHub UI:

- **main**: require a pull request, require the `test` status check, disallow force pushes.
- **develop**: require the `test` status check, disallow force pushes.

## GitHub Environments and secrets

Create environments named `staging` and `production`. Restrict `production` to the `main` branch and optionally require a reviewer.

Per-environment secrets:

| Secret | Meaning |
| --- | --- |
| `SSH_HOST` | Droplet hostname or IP |
| `SSH_USER` | Must be `deploy` (runs `deploy.sh` on the droplet) |
| `SSH_PRIVATE_KEY` | Deploy key (never commit it) |
| `SSH_FINGERPRINT` | Host key fingerprint |

Repository variables:

| Variable | Meaning |
| --- | --- |
| `STAGING_ENABLED` | Set to `false` to pause develop → staging deploys (default: deploy) |
| `APP_NAME` | Defaults to `portfolio` |
| `STAGING_HEALTH_URL` / `PRODUCTION_HEALTH_URL` | Per-host `/healthz` URLs (staging and production use different hostnames on a shared droplet) |

## Local workflow

```bash
git checkout develop
git checkout -b feature/my-change
# …commit…
git push -u origin HEAD
gh pr create --base develop
```

When staging looks good:

```bash
gh pr create --base main --head develop --title "Release"
```
