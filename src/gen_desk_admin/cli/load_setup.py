"""Path: src/gen_desk_admin/cli/load_setup.py

Operational CLI command for bulk loading baseline setup data into an environment database.

Operational Role:
    Resolves target environment settings from gen-desk's pyproject.toml via
    gen_desk_admin.config.resolve_environment_config(), discovers partitioned JSON
    setup files for locations and sites in lexicographical order, and delegates
    validation and persistence to gen_desk's authoritative Locations and Sites
    collection facades on the resolved environment session.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.entity.locations.collection import Locations
from gen_desk.entity.locations.util import import_file as import_locations_file
from gen_desk.entity.locations.util import save_to_db as save_locations_to_db
from gen_desk.entity.sites.collection import Sites
from gen_desk.entity.sites.util import import_file as import_sites_file
from gen_desk.entity.sites.util import save_to_db as save_sites_to_db
from gen_desk_admin.config import ResolvedEnvironmentConfig, resolve_environment_config

__version__ = "1.0.0+build.2"

__all__ = [
    "SetupLoader",
    "build_parser",
    "main",
]

logger = logging.getLogger("gen_desk_admin.cli.load_setup")


class SetupLoader(IntrospectableMixin):
    """Orchestrates initial baseline setup loading across locations and sites."""

    def __init__(
        self,
        env_name: str = "DEV",
        root_dir: str | Path = ".",
    ) -> None:
        """Initialize loader settings, resolving workspace paths relative to root."""
        self.root_dir = Path(root_dir).resolve()
        self.env_name = env_name.strip().upper()
        self._resolved_env: ResolvedEnvironmentConfig | None = None
        self._session_manager: DatabaseSessionManager | None = None

    def load_environment_config(self) -> ResolvedEnvironmentConfig:
        """Resolve target database configuration from gen-desk's pyproject.toml."""
        resolved = resolve_environment_config(env_name=self.env_name, root_dir=self.root_dir)
        self._resolved_env = resolved
        self._session_manager = DatabaseSessionManager(config=resolved.database_config)
        return resolved

    def get_default_setup_dir(self, entity_type: str) -> Path:
        """Derive the canonical baseline setup directory for a given entity type."""
        env_slug = self.env_name.lower()
        if entity_type in ("locations", "sites"):
            return self.root_dir / "data" / "setup" / env_slug / entity_type
        raise ValueError(f"Unsupported entity type: {entity_type}")

    @staticmethod
    def discover_and_sort_files(source_dir: Path) -> list[Path]:
        """Scan directory and sort partition files lexicographically."""
        if not source_dir.is_dir():
            raise FileNotFoundError(f"Setup directory does not exist: {source_dir}")

        json_files = sorted(
            [p for p in source_dir.glob("*.json") if p.is_file()],
            key=lambda p: p.name,
        )
        if not json_files:
            raise ValueError(f"No JSON setup partitions discovered in {source_dir}")

        return json_files

    def load_locations(self, source_dir: Path | None = None) -> int:
        """Load baseline location partitions using the authoritative Locations facade."""
        target_dir = source_dir or self.get_default_setup_dir("locations")
        files = self.discover_and_sort_files(target_dir)

        logger.info(
            "Loading setup locations for [%s] via Locations facade: %d files in %s",
            self.env_name,
            len(files),
            target_dir,
        )

        collection = Locations()
        for file_path in files:
            count = import_locations_file(collection, file_path)
            logger.info("Imported %s (%d location entities)", file_path.name, count)

        written = int(save_locations_to_db(collection, session_manager=self._session_manager))
        logger.info("Persisted %d total location records via LocationRowMapper.", written)
        return written

    def load_sites(self, source_dir: Path | None = None) -> int:
        """Load baseline site partitions using the authoritative Sites facade."""
        target_dir = source_dir or self.get_default_setup_dir("sites")
        files = self.discover_and_sort_files(target_dir)

        logger.info(
            "Loading setup sites for [%s] via Sites facade: %d files discovered in %s",
            self.env_name,
            len(files),
            target_dir,
        )

        collection = Sites()
        for file_path in files:
            count = import_sites_file(collection, file_path)
            logger.info("Imported %s (%d site entities)", file_path.name, count)

        written = int(save_sites_to_db(collection, session_manager=self._session_manager))
        logger.info("Persisted %d total site records via SiteRowMapper.", written)
        return written

    def run_setup(
        self,
        entity: str = "both",
        source_dir: str | Path | None = None,
    ) -> dict[str, int]:
        """Execute baseline setup loading pipeline for requested entities."""
        self.load_environment_config()
        results: dict[str, int] = {}
        target_path = Path(source_dir) if source_dir else None

        if entity in ("locations", "both"):
            results["locations"] = self.load_locations(
                target_path if entity == "locations" else None
            )

        if entity in ("sites", "both"):
            results["sites"] = self.load_sites(target_path if entity == "sites" else None)

        return results


def build_parser() -> argparse.ArgumentParser:
    """Construct command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="gd-load-setup",
        description="Load initial baseline locations and/or sites into the target database.",
    )
    parser.add_argument(
        "-e",
        "--env",
        dest="env_name",
        default="DEV",
        help="Target database environment (default: DEV)",
    )
    parser.add_argument(
        "--entity",
        dest="entity",
        choices=["locations", "sites", "both"],
        default="both",
        help="Entity types to load: locations, sites, or both (default: both)",
    )
    parser.add_argument(
        "-d",
        "--dir",
        dest="source_dir",
        default=None,
        help="Explicit directory override containing JSON setup partition files",
    )
    parser.add_argument(
        "--root",
        dest="root_dir",
        default=".",
        help="Target gen-desk workspace root path (default: .)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose output logging",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable full debug traces and verbose diagnostic output",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI execution entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    log_level = logging.INFO
    if args.debug:
        log_level = logging.DEBUG
    elif not args.verbose:
        log_level = logging.WARNING

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )

    try:
        loader = SetupLoader(env_name=args.env_name, root_dir=args.root_dir)
        stats = loader.run_setup(entity=args.entity, source_dir=args.source_dir)
        msg_parts = [f"{count} {ent}" for ent, count in stats.items()]
        print(f"[{args.env_name.upper()}] Setup successful: {', '.join(msg_parts)} persisted.")
        return 0
    except Exception as exc:
        logger.error("Setup load failed: %s", exc)
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
