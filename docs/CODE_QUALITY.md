<!-- Path: docs/CODE_QUALITY.md -->

# Code Quality & Engineering Standards

Quality thresholds for `gen-desk-admin` are declared in `crisp.toml` (v1.0) and enforced automatically by `.githooks/` locally and `.github/workflows/ci.yml` on Ubuntu and Windows.

---

## Automated Quality Gates

| Tool | Command | Gate |
| :--- | :--- | :--- |
| **Ruff Format** | `ruff format --check src/ tests/` | 0 formatting diffs (100-char line length, LF endings) |
| **Ruff Lint** | `ruff check src/ tests/` | 0 lint violations (`E`, `W`, `F`, `I`, `UP`, `B`, max McCabe complexity 10) |
| **Mypy** | `mypy src/ tests/` | 0 type errors on Python 3.13 with Pydantic plugin |
| **Radon CC** | `radon cc src/gen_desk_admin -s -a -n C` | 0 Grade C+ blocks (`CC <= 10`) |
| **Pytest Coverage** | `pytest --cov=gen_desk_admin --cov-branch --cov-fail-under=95` | `>= 95.00%` statement and branch coverage |
| **Telemetry** | `gd-metrics --project gen-desk-admin --no-sheets` | Tracks `Admin-Core` and `Admin-CLI` batches (`config/metrics.toml`) |

---

## Module & File Conventions

- **Line-1 Routing Headers:** Every tracked file starts with its repository-relative `Path:` header (`"""Path: ...` for `.py`, `# Path: ...` for `.toml`/`.yml`, `<!-- Path: ... -->` for `.md`) for `gsi` intake and `pre-commit` hook compliance.
- **Versioning (`X.X.X+build.#`):** Every Python source and test module defines `__version__ = "X.X.X+build.#"`, incrementing `+build.#` whenever modified.
- **Explicit Exports:** Public modules declare sorted `__all__` lists.
- **Test Markers:** All tests carry explicit `@pytest.mark.<marker>` annotations (`smoke`, `unit`, `integration`, `regression`, `integrity`).