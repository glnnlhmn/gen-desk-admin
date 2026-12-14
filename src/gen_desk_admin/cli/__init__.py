"""Path: src/gen_desk_admin/cli/__init__.py

Operational CLI orchestrators for bulk loading baseline and intake data into Gen-Desk.
"""

from __future__ import annotations

from gen_desk_admin.cli.load_locations import LocationLoader
from gen_desk_admin.cli.load_setup import SetupLoader

__all__ = [
    "LocationLoader",
    "SetupLoader",
]
