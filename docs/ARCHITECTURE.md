<!-- Path: docs/ARCHITECTURE.md -->

# System Architecture

`gen-desk-admin` isolates administrative database lifecycle and bulk data-loading operations from the core `glnnlhmn/gen-desk` domain library.

---

## Package Topology

    src/gen_desk_admin/
    ├── __init__.py              # Public package exports (create_environment_database, resolve_environment_config)
    ├── _about.py                # Package name and release build version constants
    ├── config.py                # Single-source environment lookup delegating to gen_desk.core.config.AppConfig
    ├── create_dev_database.py   # SQLite provisioning, --reset sidecar cleanup, and SchemaManager migrations
    └── cli/
        ├── __init__.py          # CLI facade exports (LocationLoader, SetupLoader)
        ├── load_locations.py    # Partitioned JSON location intake loader (gd-load-locations)
        └── load_setup.py        # Multi-entity baseline locations & sites loader (gd-load-setup)

---

## Dependency Boundaries Against External `gen_desk`

`gen-desk-admin` depends on `genealogy-digital-archive` (`gen_desk`) as an external installed package and strictly respects `gen_desk`'s unidirectional tier hierarchy:

| `gen-desk-admin` Module | External `gen_desk` Imports | `gen_desk` Tier |
| :--- | :--- | :--- |
| `config.py` | `gen_desk.core.config.AppConfig`, `DatabaseConfig` | Tier 0 (`core`) |
| `create_dev_database.py` | `gen_desk.db.session.DatabaseSessionManager`, `gen_desk.db.schema.manager.SchemaManager` | Tier 4 (`db`) |
| `cli/load_locations.py` | `IntrospectableMixin`, `DatabaseSessionManager`, `Locations`, `import_file`, `save_to_db` | Tiers 0, 4, 5+ |
| `cli/load_setup.py` | `IntrospectableMixin`, `DatabaseSessionManager`, `Locations`, `Sites`, `import_file`, `save_to_db` | Tiers 0, 4, 5+ |

---

## Configuration Ownership

Environment definitions (`DEV`, `TEST`, `STAGING`, `PROD`) remain owned exclusively by `glnnlhmn/gen-desk` inside `gen-desk/pyproject.toml` under `[tool.gen_desk.environments.<ENV>]`.

1. Every `gen-desk-admin` command accepts `--root` (pointing to the target `gen-desk` workspace directory) and `--env` (defaulting to `DEV`).
2. `resolve_environment_config()` reads `<root>/pyproject.toml`, validates the target environment key, delegates parsing to `AppConfig.for_environment()`, normalizes relative or absolute `db_path` values, and returns a frozen `ResolvedEnvironmentConfig` bundle.
3. `LocationLoader` and `SetupLoader` construct an explicit `DatabaseSessionManager(config=resolved.database_config)` and pass `session_manager=...` into `save_to_db()`, guaranteeing writes land in the target workspace database rather than an implicit default connection.