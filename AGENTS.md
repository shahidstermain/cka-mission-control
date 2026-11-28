# Repository Guidelines

## Project Structure

`cka_labs/` contains the Python CLI, FastAPI server, Kubernetes helpers, mission loader, runner, verifier, and progress database. Keep course content in `missions/`, grouped by chapter; name files with an ordered prefix such as `02-taints-affinity.yaml`. Cluster configuration and bootstrap scripts live in `cluster/`. Python tests are in `tests/`. User documentation is in `docs/` (see also `README.md`, `CONTRIBUTING.md`, `CREDITS.md`); regenerate `docs/curriculum.md` when missions change. The React, TypeScript, and Vite dashboard lives in `web/src/`; its production build is `web/dist/`. The diagrams in `docs/images/*.svg` are hand-written SVG (no build step): edit them directly, keep numbers in sync with the code (exam weights in `cka_labs/readiness.py`, hint penalties in `cka_labs/db.py`, Mentor thresholds in `cka_labs/mentor.py`, mission counts per chapter and domain), and check them with `xmllint --noout` plus a headless-Chrome screenshot.

## Build, Test, and Development

- `python -m pip install -e '.[dev]'` installs the CLI and development dependencies into the active Python environment.
- `.venv/bin/pytest -v` runs the Python/API and mission validation suite.
- `cd web && npm install && npm run dev` starts the dashboard development server.
- `cd web && npm run build` type-checks and builds the dashboard.
- `cka ui` starts the local Mission Control server; `cka cluster status` checks the lab cluster.

Cluster lifecycle commands can change local Kubernetes resources. Use the project’s `cka` commands and explicit `kind-cka` context; do not target a user's default cluster.

## Style and Naming

Use four spaces for Python indentation, descriptive `snake_case` names, and type annotations consistent with nearby modules. Keep mission YAML IDs, filenames, namespaces, and check references aligned; use kebab-case IDs and chapter-number prefixes. Use TypeScript/TSX conventions already present in `web/src` and keep components in PascalCase. Preserve the established mission schema and validate mission changes with the loader tests.

## Testing

Add or update focused pytest coverage in `tests/` for engine, API, database, verifier, and mission-schema changes. Name tests `test_*.py` and test functions `test_*`. For frontend changes, run `npm run build`. For mission behavior that depends on cluster state, verify safely on the dedicated local Kind cluster and reset lab resources afterward.

## Changes and Pull Requests

Use concise, imperative commit subjects (for example, `Fix mission reset cleanup`). Pull requests should explain the learner-facing change, list test/build results, identify any cluster-affecting behavior, and include a dashboard screenshot when UI changes are visible.

## Configuration and Safety

Keep secrets and local progress data out of version control. Review bootstrap, reset, and node-fault changes carefully: missions may alter cluster-wide objects or node state. Document prerequisites and cleanup for any new lab operation.
