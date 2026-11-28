# Contributing

Thanks for helping people practice Kubernetes by doing. The easiest and most valuable contribution is **a new mission**: one YAML file, no Python.

## Ways to help

- **New missions or harder variants** (troubleshooting scenarios are the most requested: 30% of the real exam).
- **Linux / WSL2 bootstrap** (`cluster/bootstrap.sh` assumes `podman machine`).
- **Better coaching**: sharper `coach:` questions and tier-1 nudges.
- **Bug reports**: include `cka cluster status`, OS, `podman --version`, `kind --version`, and the failing output.
- Docs, typos, screenshots.

## Dev setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
(cd web && npm install && npm run build)
pytest -q                      # no cluster needed
```

A live cluster (`cka cluster up`) is only needed for `cka selftest`.

## Adding a mission

1. Read [docs/writing-missions.md](docs/writing-missions.md), especially the **design rules**.
2. Copy a similar mission into `missions/<NN-chapter>/<NN-slug>.yaml`; keep IDs, namespaces and check references aligned (kebab-case, chapter-number prefix).
3. Declare everything that leaks: `cluster_resources`, `cleanup_workspace`, idempotent node `cleanup_command`s.
4. Write a real `solution_script` and a learner-facing `solution_md`.
5. Place it before the chapter's checkpoint (`order`), add its two-question micro-check in `cka_labs/microchecks.py`, and regenerate the docs with `python scripts/gen_curriculum.py` (see [Fit it into the chapter](docs/writing-missions.md#fit-it-into-the-chapter)).
6. Run:
   ```bash
   pytest -q
   cka selftest <your-mission-id>        # fails before, passes after, baseline restored
   cka selftest --chapter <N>            # catches ordering/leak bugs
   ```
7. If you touched the dashboard, run `cd web && npm run build` (strict TypeScript) and attach a screenshot.

## Pull request checklist

- [ ] `pytest -q` passes
- [ ] `cka selftest` passes for every mission you added or changed (paste the summary line)
- [ ] `npm run build` passes (if `web/` changed)
- [ ] The mission `story` states every name/path the grader checks
- [ ] New practice missions have a micro-check and sit before the checkpoint; `python scripts/gen_curriculum.py --check` passes
- [ ] No secrets, no host-specific paths, images pinned
- [ ] Cluster-affecting behavior (node faults, cluster-scoped objects) is called out in the PR description
- [ ] No content copied from third-party courses or books. Original scenarios only. If you were inspired by a source, credit it in [CREDITS.md](CREDITS.md)

## Code style

Python: 4 spaces, type annotations, `snake_case`, keep presentation (Rich/FastAPI) out of `runner`/`verifier`/`mentor`. TypeScript: strict mode, PascalCase components, state only in `App.tsx`. See [AGENTS.md](AGENTS.md) for the full repository guidelines.

Commit messages: short, imperative subject (`Fix reset cleanup for PriorityClass`).

## Safety

Missions mutate a **dedicated** `kind-cka` cluster. Never write checks or cleanups that touch other kube contexts. Mission `solution_script`s and node commands run on contributors' machines, so keep them minimal, reviewable and free of network downloads of executables.

## License

By contributing you agree your work is licensed under the repository's [MIT License](LICENSE).
