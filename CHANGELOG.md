<!-- Path: CHANGELOG.md -->

# Changelog

All notable changes to `gen-desk-admin` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to Semantic Versioning for release versions.

## [1.0.0] - 2026-12-13

### Added
- Initial standalone `1.0.0` release of `gen-desk-admin` extracted from `glnnlhmn/gen-desk` (`Sonic Screwdriver` workstream, GitHub Project #3).
- Added centralized `gen_desk_admin.config.resolve_environment_config()` delegating `[tool.gen_desk.environments.*]` resolution to `gen_desk.core.config.AppConfig.for_environment()`.
- Ported and refactored `gen_desk_admin.create_dev_database` (`gd-init-db`) for SQLite environment provisioning, WAL/SHM sidecar cleanup on `--reset`, and `SchemaManager` migrations.
- Ported and refactored `gen_desk_admin.cli.load_locations` (`gd-load-locations`) and `gen_desk_admin.cli.load_setup` (`gd-load-setup`) with deterministic session forwarding to `DatabaseSessionManager`.
- Registered `[project.scripts]` console entrypoints (`gd-init-db`, `gd-load-locations`, `gd-load-setup`), contract tests, and the `docs/` architecture, CLI reference, quality, history, and workflow documentation suite.