<!-- Path: docs/PROJECT_HISTORY.md -->

# Why I Built `gen-desk-admin`: Scaling a Multi-Repo Ecosystem Without Losing Control

If you look at `gen-desk-admin` on the surface, it is a focused set of Python command-line tools for provisioning SQLite environment databases and bulk-loading baseline genealogical records. Behind the scenes, it is really a story about **scope discipline, multi-repository governance, and knowing when to split a system before complexity outgrows your ability to manage it**.

I wrote this for technical recruiters, hiring managers, and technical project managers who care less about line-by-line syntax and more about how an evolving software ecosystem stays maintainable, predictable, and well-governed as it scales across repositories.

---

## The Spark: Preventing `gen-desk` from Becoming Too Big to Manage

As `gen-desk` grew into a rich genealogical domain library, one architectural tension became increasingly obvious: bundling all of the operational equipment required to administer the system—provisioning environment databases, resetting local instances, and running bulk data-loading pipelines—inside the core library would make `gen-desk` too large and unfocused to manage the way I wanted.

A core domain library should model genealogical concepts, rules, and persistence cleanly. Operational administration is a different concern with a different cadence. Keeping them coupled risked bloating the core repository, muddying dependency boundaries, and making everyday maintenance harder than it needed to be.

Extracting `gen-desk-admin` into its own standalone repository solved that cleanly:

* **`gen-desk` stays pure:** The core library sheds administrative CLI and database-provisioning footprints while remaining the single source of truth for environment definitions (`[tool.gen_desk.environments.*]` in `gen-desk/pyproject.toml`).
* **`gen-desk-admin` owns operations:** Provisioning (`gd-init-db`) and bulk intake (`gd-load-locations`, `gd-load-setup`) live in a dedicated workspace that consumes `gen-desk` as an external dependency rather than duplicating configuration or domain logic.

---

## Fourth Repository, Solidified Standards: Consistency Through Git & GitHub Discipline

Standing up `gen-desk-admin` as the **fourth repository** in the broader ecosystem (`gen-desk`, `gen-desk-tools`, `crisp-ci`, and `gen-desk-admin`) forced a critical maturity step: I could no longer rely on ad-hoc setup or informal habits to keep repositories aligned.

Managing four distinct repositories meant solidifying my Git and GitHub practices so every project behaves consistently:

* **Standardized repository scaffolding:** Shared templates, branch protections, `.githooks/` pre-commit and pre-push checks, and `crisp.toml` quality gates ensure `gen-desk-admin` enforces the exact same formatting, type-checking, complexity, and coverage bars as every other repo.
* **Small-batch, issue-driven delivery:** Rather than dumping an entire migration into one giant commit, the extraction was broken into four focused, verifiable pull requests—dependency wiring, database provisioning, CLI loaders, and release lock/documentation—each tied directly to tracked GitHub issues and project milestones.
* **Repeatable intake and verification:** Standardized Line-1 routing headers, automated file ingestion (`gsi`), and cross-platform CI workflows remove manual guesswork from everyday changes.

---

## Looking Ahead: Watching the Next Architectural Tipping Point

While `gen-desk-admin` launches at `1.0.0` with foundational database and bulk-loading utilities, I expect its capabilities to expand considerably as my genealogical research deepens.

More importantly, building this repository reinforced a habit of watching proactively for **architectural tipping points**. As new research workflows emerge—such as deeper genealogical data validation or **FAN (Friends, Associates, and Neighbors) network analysis**—an important design question will be whether those capabilities belong here alongside functional operational tools like database creation and bulk data loading, or whether analytical research workflows represent a separate concern that warrants its own dedicated tool.

Treating repository boundaries as deliberate product and architecture decisions—rather than letting everything pile into one place by default—is how a growing technical project stays manageable over the long haul.