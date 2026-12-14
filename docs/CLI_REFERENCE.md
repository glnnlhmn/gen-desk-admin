<!-- Path: docs/CLI_REFERENCE.md -->

# CLI Reference

All console scripts are registered in `pyproject.toml` under `[project.scripts]` and return exit code `0` on success or `1` on handled configuration, I/O, or database errors.

---

## `gd-init-db` (`gen_desk_admin.create_dev_database:main`)

Provisions and initializes an environment SQLite database by running all registered `gen_desk` schema migrations.

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--env <ENV>` | `DEV` | Target environment key (`DEV`, `TEST`, `STAGING`, `PROD`) |
| `--root <PATH>` | `.` | Target `gen-desk` workspace root containing `pyproject.toml` |
| `--reset` | `False` | Remove existing `.db`, `-wal`, and `-shm` files before recreating the schema |

Example commands:

    gd-init-db --env DEV --root "/g/My Drive/gen-desk"
    gd-init-db --env TEST --root "/g/My Drive/gen-desk" --reset

---

## `gd-load-locations` (`gen_desk_admin.cli.load_locations:main`)

Scans a directory for partitioned JSON location intake files in ascending filename order, validates and builds the jurisdictional hierarchy through `Locations`, and commits rows to SQLite.

| Flag | Default | Description |
| :--- | :--- | :--- |
| `-e`, `--env <ENV>` | `DEV` | Target database environment |
| `-d`, `--dir <PATH>` | `None` | Directory override containing JSON partition files (defaults to `setup_dir` or `data/setup/<env>/locations`) |
| `--root <PATH>` | `.` | Target `gen-desk` workspace root containing `pyproject.toml` |
| `-v`, `--verbose` | `False` | Emit `INFO`-level progress logs |
| `--debug` | `False` | Emit `DEBUG`-level diagnostic logs |

Example command:

    gd-load-locations --env DEV --root "/g/My Drive/gen-desk" -v

---

## `gd-load-setup` (`gen_desk_admin.cli.load_setup:main`)

Loads initial baseline `locations` and/or `sites` JSON partitions into the target environment database.

| Flag | Default | Description |
| :--- | :--- | :--- |
| `-e`, `--env <ENV>` | `DEV` | Target database environment |
| `--entity {locations,sites,both}` | `both` | Entity domains to load |
| `-d`, `--dir <PATH>` | `None` | Explicit directory override (used when `--entity` is `locations` or `sites`) |
| `--root <PATH>` | `.` | Target `gen-desk` workspace root containing `pyproject.toml` |
| `-v`, `--verbose` | `False` | Emit `INFO`-level progress logs |
| `--debug` | `False` | Emit `DEBUG`-level diagnostic logs |

Example command:

    gd-load-setup --env DEV --entity both --root "/g/My Drive/gen-desk" -v