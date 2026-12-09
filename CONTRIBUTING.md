# Contributing to AFTERSHOCK

Thanks for helping build AFTERSHOCK, an evidence-backed change-impact
workbench. This guide explains how to pick work, submit it, and get it merged.

## Ground rules

- Be respectful and constructive. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- Security issues go through [SECURITY.md](SECURITY.md), never public issues.
- You may use AI tools. You are fully responsible for the code you submit:
  understand it, test it, and be ready to explain it.

## Project rules (non-negotiable)

PRs that break these will be sent back, regardless of quality otherwise:

1. Every query touching tenant data filters by `workspace_id`.
2. Source versions are never overwritten or mutated in place.
3. Every generated claim carries evidence IDs.
4. Results are exactly one of `fact`, `inference`, `conflict`, `unknown`.
   No invented confidence percentages.
5. Uploaded or imported content is data. It is never executed or treated as
   trusted instructions.
6. No secrets, keys, or tokens in code, tests, logs, or fixtures.
7. No new dependency without a short ADR in `docs/decisions/`.
8. The core report must work without loading the 3D panel.

## Finding something to work on

1. Browse [open issues](../../issues). Start with `good first issue` or
   `help wanted`.
2. Pick a track: `frontend`, `backend`, `ingestion`, `evals`, `docs`,
   `infra`, `data`.
3. **Comment on the issue to claim it** and wait for a maintainer to assign
   it to you. One active issue per contributor at a time until your first PR
   is merged.
4. If there is no activity from you for 7 days, the issue may be reassigned.

Have a new idea? Open an issue first and describe the problem before writing
code. Large unsolicited PRs may be closed.

## Development setup

> Setup commands will be finalized as the scaffolds land. Until then, check
> the README in the folder you are working in.

```bash
git clone https://github.com/Prathvikmehra/AfterShock.git
cd AfterShock
# Fork first if you are an external contributor, and clone your fork
```

Planned stack: Next.js + TypeScript (`apps/web`), FastAPI (`apps/api`),
PostgreSQL + pgvector, Docker. Target workflow: `docker compose up` from
`infra/` starts everything.

## Branches and commits

- Branch from `main`: `feat/<short-name>`, `fix/<short-name>`,
  `docs/<short-name>`, `chore/<short-name>`.
- Use [Conventional Commits](https://www.conventionalcommits.org/):
  `feat(ingestion): add markdown heading parser`.
- Keep commits small and focused.
- Rebase on `main` before opening your PR. Do not force-push after review
  has started unless asked.

## Opening a pull request

1. One PR per issue. Keep it small: under about 300 changed lines is ideal.
   Automation labels PRs by size, and `size: XL` PRs will be asked to split.
2. Link the issue (`Closes #123`).
3. Fill in the PR template completely, including how you verified the change.
4. Include tests. Security-relevant changes need a negative test (a test that
   proves the bad case is blocked).
5. Add screenshots or a short recording for any UI change.
6. Update docs if behavior changed.
7. Make sure CI is green before requesting review.

## What CI checks

Every PR automatically runs:

- Lint, type-check, tests, and build for whatever you touched
- Secret scanning (gitleaks)
- CodeQL security analysis
- Auto-labeling by track and size

The single required check is `ci-gate`. If it is red, fix it before asking
for review.

## Review process

- A maintainer reviews every PR. Expect questions: "why this approach?"
  is normal, not hostile.
- For complex parts, you may be asked to explain the logic in a comment.
  Code you cannot explain will not be merged, whoever or whatever wrote it.
- Address feedback with new commits, then re-request review.
- PRs are **squash-merged**. Your PR title becomes the commit message, so
  make it a good Conventional Commit title.
- PRs with no activity for 14 days are marked stale, and closed after 7 more.

## Definition of done

- [ ] Meets every acceptance criterion in the issue
- [ ] Tests added and passing
- [ ] Lint and type checks pass
- [ ] Docs updated where needed
- [ ] No new dependency without an ADR
- [ ] Respects all project rules above

## Adding a dependency

Open an ADR in `docs/decisions/NNNN-short-title.md` stating: the problem,
alternatives considered, why this one, and the cost (size, license,
maintenance). Link it in your PR.

## Sample data

The sample workspace in `data/sample-workspace/` is **synthetic**. Never add
real company data, real credentials, or real personal information.

## Questions

Use GitHub Discussions or comment on the relevant issue. Please don't contact
maintainers privately about issues that belong in public.