<!--Path: src/gen_desk_admin/cli/README.md-->
# Package Documentation (src/gen_desk_admin/cli)

## Architectural Role
Operational CLI orchestrators for bulk loading baseline and intake data into Gen-Desk.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk_admin/test_cli/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module              | Version         | Canonical Description                                                                      |
| :------------------ | :-------------- | :----------------------------------------------------------------------------------------- |
| `load_locations.py` | `1.0.0+build.1` | Operational CLI command for bulk loading and validating location intake archives.          |
| `load_setup.py`     | `1.0.0+build.2` | Operational CLI command for bulk loading baseline setup data into an environment database. |

## Public Exports & Consumption Contract
Exports: `LocationLoader`, `SetupLoader`.

---
<!-- Generated dynamically by `gd-readme` -->
<!-- gd-readme-hash: 8f101629063ece8f -->
