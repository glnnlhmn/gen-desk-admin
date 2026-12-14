"""Path: src/gen_desk_admin/cli/load_locations.py

Operational CLI command for bulk loading and validating location intake archives.

Operational Role:
    Resolves target environment settings from gen-desk's pyproject.toml via
    gen_desk_admin.config.resolve_environment_config(), reads partitioned JSON
    location envelopes in deterministic lexicographical order, delegates
    validation and graph construction to gen_desk.entity.locations.collection.Locations,
    and persists complete records on the resolved environment session.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.entity.locations.collection import Locations
from gen_desk.entity.locations.util import import_file, save_to_db
from gen_desk_admin.config import ResolvedEnvironmentConfig, resolve_environment_config

__version__ = "1.0.0+build.1"

__all__ = [
    "LocationLoader",
    "build_parser",
    "main",
]

logger = logging.getLogger("gen_desk_admin.cli.load_locations")


class LocationLoader(IntrospectableMixin):
    """Orchestrates location intake validation and ingestion via the Locations facade."""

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

    def get_default_setup_dir(self) -> Path:
        """Resolve the configured setup directory for locations in the target environment."""
        resolved = self._resolved_env or self.load_environment_config()
        configured_dir = resolved.raw_env.get(
            "setup_dir", f"data/setup/{self.env_name.lower()}/locations"
        )
        raw_path = Path(configured_dir)
        return raw_path.resolve() if raw_path.is_absolute() else (self.root_dir / raw_path)

    @staticmethod
    def discover_and_sort_files(intake_dir: Path) -> list[Path]:
        """Scan intake directory and sort JSON partitions lexicographically."""
        if not intake_dir.is_dir():
            raise FileNotFoundError(f"Intake directory does not exist: {intake_dir}")

        json_files = sorted(
            [p for p in intake_dir.glob("*.json") if p.is_file()],
            key=lambda p: p.name,
        )
        if not json_files:
            raise ValueError(f"No JSON intake partitions discovered in {intake_dir}")

        return json_files

    def load_partitions(self, intake_dir: str | Path | None = None) -> dict[str, int]:
        """Execute partition discovery, domain collection hydration, and database ingestion."""
        self.load_environment_config()

        if intake_dir is not None:
            candidate = Path(intake_dir)
            target_dir = (
                candidate.resolve() if candidate.is_absolute() else (self.root_dir / candidate)
            )
        else:
            target_dir = self.get_default_setup_dir()

        files = self.discover_and_sort_files(target_dir)
        file_stats: dict[str, int] = {}

        logger.info(
            "Beginning domain intake load for [%s]: %d partition files discovered in %s.",
            self.env_name,
            len(files),
            target_dir,
        )

        collection = Locations()
        for file_path in files:
            count = import_file(collection, file_path)
            file_stats[file_path.name] = count
            logger.info("Imported %s (%d records into domain collection)", file_path.name, count)

        written = save_to_db(collection, session_manager=self._session_manager)
        logger.info(
            "Ingestion completed: %d total entities committed via Locations collection.",
            written,
        )
        file_stats["__TOTAL__"] = written
        return file_stats


def build_parser() -> argparse.ArgumentParser:
    """Construct command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="gd-load-locations",
        description="Load partitioned location intake files into database via Locations collection.",
    )
    parser.add_argument(
        "-e",
        "--env",
        dest="env_name",
        default="DEV",
        help="Target database environment (default: DEV)",
    )
    parser.add_argument(
        "-d",
        "--dir",
        dest="intake_dir",
        default=None,
        help="Directory override containing JSON partition files",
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
        loader = LocationLoader(env_name=args.env_name, root_dir=args.root_dir)
        stats = loader.load_partitions(intake_dir=args.intake_dir)
        total = stats.get("__TOTAL__", 0)
        print(f"[{args.env_name.upper()}] Initial load successful: {total} locations persisted.")
        return 0
    except Exception as exc:
        logger.error("Intake failed: %s", exc)
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
