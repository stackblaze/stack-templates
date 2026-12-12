# AGENTS.md — stack-templates

## What this repo is

The StackBlaze template catalog (forked from `kubero-dev/templates`): `index.json`,
`index-frameworks.json` and one `services/<name>/app.yaml` per app (about 300).
There is no build step. kubero-server reads the catalog anonymously from
`raw.githubusercontent.com/stackblaze/stack-templates/<branch>/...`:
**dev** (`dashboard-dev.stackblaze.com`) reads **`staging`**
(`helm-charts/kubero/values-dev.yaml`), **prod** reads **`main`**
(`values.yaml`). A merge to `staging` is live on dev, and a merge to `main`
is live on prod, on the next catalog fetch (each API pod caches it for
10 minutes).

## Build / test / lint

No package build and no CI runs on pull requests. Check templates locally with
the repo's scripts before committing (Python 3 + PyYAML):

```sh
python3 scripts/migrate-to-communal-db-env.py --check   # DB env contract lint, exit 1 on literal hosts/users/passwords
python3 scripts/lint-template-addons.py                 # fails on retired add-on kinds
python3 scripts/sync-index-addons.py                    # must report 0 updated for your entry
```

The `--check` lint already reports a few pre-existing failures on `staging`
(5 on 2026-12-12); do not add new ones. If `sync-index-addons.py` updates your
entry it has re-serialised the whole of `index.json`: discard that, fix the
entry's `addons` by hand and rerun. Don't run `generate-qa-table.py` (rewrites
unrelated README rows).

Screenshot/demo tooling lives in `scripts/package.json` (`npm run capture`,
`capture:batch`, `capture:install`, `upload:video`, run from `scripts/`).

Workflows in `.github/workflows` (none gate PRs):

- Image builds for templates without a usable upstream image (`build-<slug>.yaml`:
  Excalidraw, Payload, PocketBase, Strapi, Supabase Postgres, Temporal, …) run on a
  push to **any branch** touching `services/<slug>/...` and publish
  `ghcr.io/stackblaze/stack-templates/<slug>:<version>-<short sha>`; pushes to
  `staging`/`main` also publish `<version>`. Templates pin the `<version>-<sha>` tag,
  so push the branch, wait for the build, then pin its tag in `app.yaml`.
- `Build Hermes image`, `Build PrestaShop Kubero image`, `Build Stackblaze Workspace
  image`: on push to `main` touching that service's folder (or manual dispatch).
- `Mirror upstream dependencies to ghcr.io/stackblaze` (`mirror-deps.yaml`):
  manual dispatch only; copies listed Docker Hub images to
  `ghcr.io/stackblaze/stack-templates/<name>:<same tag>`.

## Branch and ship flow

- Integration branch is **`staging`** (the dev catalog). `main` is prod. The
  `dev` branch is retired; do not branch from or PR into it.
- `git fetch`, then branch from the latest **`origin/staging`** as
  `dean/<topic>` (a worktree under `wt/` is fine), and open the PR **into
  `staging`**. Test the exact `app.yaml` on dev before asking for a merge
  (`prompts/template-pipeline-agent.md`, Stage 2).
- Dean merges PRs into `staging`; agents never merge them.
- `main` changes only through the **promotion flow**: when Dean asks, a branch
  from `origin/main` carrying only the promoted template
  (`git checkout origin/staging -- services/<slug>` plus that one `index.json`
  entry), PR into `main`, merged by Dean or Adam. Never open a promotion
  unasked, never push to `main` or `staging` directly.
- To update a PR branch that conflicts, merge the base into it; never rebase
  or force-push a pushed branch.

## House rules

- Never print or commit secrets; read secret files by key name only; never pipe
  secrets into a heredoc script.
- No production changes, deletions or teardowns without an explicit human OK
  (stop and ask). Removing a template from `index.json` or `services/` removes it
  from the live catalog.
- Commit as **Dean Kamali <dean@stackblaze.com>**: the repo's local git config
  has it, so use a plain `git commit` (no `-c user.*` flags, no email on the
  command line). Agent-made commits end with the trailers
  `Agent: claude-code (<host>)` and
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` (or the model that
  made them); PR bodies end with
  `🤖 Generated with [Claude Code](https://claude.com/claude-code)`.
- Own branch (`dean/<topic>`); never push to someone else's branch; never
  force-push.
- Dev is not shared state you need to announce: test in your own
  `qa-<slug>-*` projects on dev and delete them when done (the dev test org has
  a 10-database limit shared by every agent).
- Never create backup schedules unless the customer turned backups on: templates
  must not ship backup `Schedule` resources.

## Repo-specific gotchas

- **Communal DB contract** (README "Database connection contract"): never
  hard-code `{{STACKBLAZE_APP_NAME}}-postgresql-rw`, `-mysql`, `rfr-...-valkey`, or a
  literal DB user/password; compose from injected `PGHOST`/`PGUSER`/...,
  `MYSQL_*`, `REDISHOST`/`REDISPORT`/`REDIS_URL` via `$(NAME)`. Never define a
  variable with an injected name, it overrides the real credentials. Keep the
  add-on CR (fallback on dedicated / non-communal zones).
- **Email add-on** (README "Email contract"): email variables go in the `Smtp`
  add-on entry's `env`, never in `spec.envVars`; then run `sync-index-addons.py`.
- **Images**: reference Docker Hub images as `docker.io/...` (zone nodes pull
  them through the regional zot mirror). `registry.stackblaze.cloud` is retired
  and returns 503 (commit 59507e5, #131); never point a template at it. Pin a
  tag, not `:latest` (see comments in `services/n8n`, `wordpress`, `focalboard`).
  The `mirror-deps` workflow is for Docker Hub 429 rate-limit cases only.
- **Shell-less images**: do not wrap a container in `/bin/sh -c` / `bash -c` or
  rely on `wget` unless the pinned image has them; mattermost crash-looped on a
  fresh pull for this (#33). Prefer the image's default entrypoint.
- **Runtime fetch from `main`**: some templates (e.g. n8n) download
  `services/<name>/kubero-entrypoint.sh` from raw `main` at container start, so
  editing it changes running apps on their next restart.
- **One template per app**: HA variants (`app.ha.yaml`) were removed 2026-09-02;
  do not add them. Template volumes are `storageClass: shared` + ReadWriteMany.
  `scripts/normalize-deployment-variants.py` predates this (writes HA variants
  and `lite` volumes); do not run it.
- **Index files**: there is no full regeneration script. Edit `index.json` /
  `index-frameworks.json` entries by hand and use `sync-index-addons.py` for the
  `addons` arrays; keep `template` URLs on `stackblaze/stack-templates/main`.

## Where work is tracked

- Handoff tracker: https://github.com/stackblaze/kubero-server/issues/1227
- GitHub issues labelled `handoff` (read the issue's Constraints section first)
- Wiki handover page: https://wiki.stackblaze.cloud/doc/developer-handover-ZRwIWfoPPv
