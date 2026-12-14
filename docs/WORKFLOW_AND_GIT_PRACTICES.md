<!-- Path: docs/WORKFLOW_AND_GIT_PRACTICES.md -->

# Workflow & Git Practices

`gen-desk-admin` follows the organization's standardized Issue-to-PR lifecycle across `gen-desk`, `gen-desk-admin`, `gen-desk-tools`, and `crisp-ci`.

---

## Branch Naming Convention

- Never commit directly to `main` (protected by `.githooks/pre-commit` and `.githooks/pre-push`).
- Create single-word lowercase feature branches drawn from the **Hunger Games characters** theme (`katniss`, `peeta`, `haymitch`, `gale`, `effie`, `cinna`, `finnick`, `primrose`, `johanna`, `beetee`).

---

## File Intake & Formatting Pipeline

1. Stage generated files with Line-1 `Path:` headers in the shared download directory.
2. Ingest into the repository using `gsi --project gen-desk-admin -v`.
3. Run `rfmt` immediately after ingestion to normalize Ruff formatting and import sorting.

---

## Google Drive Sync Hygiene

Because the canonical workspace lives on Google Drive (`G:/My Drive/gen-desk-admin`):

- Pause Google Drive sync before `git checkout` or `git fetch` operations and resume afterward.
- Keep `core.trustctime = false` and `core.fscache = false` configured in Git to avoid metadata-driven stat drift.