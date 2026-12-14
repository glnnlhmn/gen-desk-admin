<!-- Path: README.md -->

# Gen-Desk Admin (`gen-desk-admin`)

[![CI Quality Gates](https://github.com/glnnlhmn/gen-desk-admin/actions/workflows/ci.yml/badge.svg)](https://github.com/glnnlhmn/gen-desk-admin/actions/workflows/ci.yml)

Standalone Python 3.13 administrative database provisioning and bulk record-loading suite for the Gen-Desk platform (`glnnlhmn/gen-desk`). Consumes `genealogy-digital-archive` (`gen_desk`) as an external dependency and resolves target workspace environments directly from `gen-desk`'s `pyproject.toml`. Changes are detailed in [CHANGELOG.md](CHANGELOG.md).

---

## CLI Entrypoints

| Command | Module | Purpose |
| :--- | :--- | :--- |
| `gd-init-db` | `gen_desk_admin.create_dev_database` | Provision and migrate SQLite environment databases (`DEV`, `TEST`, `STAGING`, `PROD`) |
| `gd-load-locations` | `gen_desk_admin.cli.load_locations` | Validate and bulk load partitioned JSON location intake files |
| `gd-load-setup` | `gen_desk_admin.cli.load_setup` | Bulk load baseline location and site setup partitions into SQLite |

---

## Quick Start

Install in editable mode inside `C:\venvs\gen-desk-admin` and run commands targeting a `gen-desk` workspace root (`--root`):

```bash
pip install --no-build-isolation --no-deps -e .
gd-init-db --env DEV --root "/g/My Drive/gen-desk"
gd-load-locations --env DEV --root "/g/My Drive/gen-desk" -v
gd-load-setup --env DEV --entity both --root "/g/My Drive/gen-desk" -v
```

---

## Documentation Index

Guides and project notes live in `docs/` (with the changelog at the repository root):

| Guide | What It Covers |
| :--- | :--- |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Package boundaries against external `gen_desk`, configuration ownership, and data flow |
| [CHANGELOG](CHANGELOG.md) | Release-by-release history starting with the `1.0.0` extraction from `gen-desk` |
| [CLI_REFERENCE](docs/CLI_REFERENCE.md) | Console commands, flags, exit codes, and environment resolution |
| [CODE_QUALITY](docs/CODE_QUALITY.md) | `crisp.toml` v1.0 quality gates, `Path:` headers, versioning, and test taxonomy |
| [PROJECT_HISTORY](docs/PROJECT_HISTORY.md) | Why `gen-desk-admin` was split out, multi-repo Git discipline, and future research tipping points |
| [WORKFLOW_AND_GIT_PRACTICES](docs/WORKFLOW_AND_GIT_PRACTICES.md) | Issue-to-PR workflow, Hunger Games branch naming, `gsi` intake, and Drive hygiene |

---

## Package Index

Subpackage guides live under `src/gen_desk_admin/` and are synchronized via `gd-readme`:

| Package | Role |
| :--- | :--- |
| [gen_desk_admin](src/gen_desk_admin/README.md) | Top-level environment config resolution (`config.py`) and SQLite provisioning (`create_dev_database.py`) |
| [cli](src/gen_desk_admin/cli/README.md) | Bulk location and baseline setup CLI loaders (`load_locations.py`, `load_setup.py`) |

---

## Quality Gates (`v1.0.0`)

Automated checks run locally via `.githooks/` and in GitHub Actions CI (`ubuntu-latest` and `windows-latest`):

| Gate | Requirement |
| :--- | :--- |
| **Statement & Branch Coverage** | **>= 95.00%** across `src/gen_desk_admin` |
| **Cyclomatic Complexity** | **0 Grade C+ blocks** (`CC <= 10`) |
| **Lint & Formatting** | **0 errors** (`ruff check` and `ruff format --check`) |
| **Static Type Safety** | **0 errors** (`mypy`) |
| **Routing Headers** | Line-1 `Path:` headers enforced across all tracked source, test, config, and doc files |