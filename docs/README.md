# Documentation

Guides for running, customising, and extending this portfolio product.

## Start here

| Guide | Contents |
| --- | --- |
| [overview.md](overview.md) | Public site structure: home, sections, search, pages, theme, artifacts |
| [admin.md](admin.md) | Django admin as CMS: models, languages, typical workflows |
| [agent.md](agent.md) | AI assistant: tools, routing “skills”, providers, safety |

## Operate

| Guide | Contents |
| --- | --- |
| [installation.md](installation.md) | Local setup |
| [configuration.md](configuration.md) | Environment variables and models |
| [deployment.md](deployment.md) | Droplet / nginx / systemd |
| [branching.md](branching.md) | `develop` → staging, `main` → production |

## Extend

| Guide | Contents |
| --- | --- |
| [artifacts.md](artifacts.md) | Chart / table / resources blocks |
| [adding-a-connector.md](adding-a-connector.md) | New open-data or MCP tools |

The public **/docs/** page on a running site is a visitor-facing tour of the same ideas (seeded from `apps/core/seed/docs_*.md`). Keep that page product-oriented; keep this folder the engineering handbook.
