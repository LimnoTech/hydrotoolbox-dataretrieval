# Agent workflow

How multi-step work runs in this repo: rounds, task-group gates, review, the
rules earlier rounds taught, and finishing a round. [AGENTS.md](../../AGENTS.md)
says when to read this: before a spec, a plan, or any work longer than one
commit. Everything in AGENTS.md still applies.

## How a round runs

Substantial work runs as a round:
**brainstorm → spec → plan → execute → review → hand back**. The first three
produce documents the maintainer approves before any code is written. Specs and
plans live in `docs/design/specs/` and `docs/design/plans/`; read the
existing ones before starting work in an area they cover. An agent proposes a
round and asks before starting one.

- **Task-groups and gates.** A plan is split into task-groups, each a review
  someone can read in one sitting. Within a group the agent works autonomously;
  at the end it stops, and the maintainer reviews and merges before the next
  group starts. A group is handed back with nothing open, except a finding in a
  file a later group owns by an explicit ruling (name the group) or one that
  needs the maintainer's decision (ask it as a question, with options).
- **Branches.** A multi-group round gets a local integration branch off `main`;
  each group branches off it and merges back, and the round merges to `main`
  once. A single-group round works directly off `main`.
- **Worktrees.** Close every worktree before a hand-back, after moving what a
  person still needs to the primary checkout: `git worktree remove` deletes
  git-ignored files (the ledger, `dist/`, the generated `_version.py`) without
  asking. Say which worktrees were made and that each is closed.
- **Subagents.** One dispatch per unit of judgment, not per file; the brief goes
  in a file, not pasted text. Name the model tier every time: mid tier for
  implementers and per-task reviews, the most capable for the final whole-branch
  review. Subagents never dispatch subagents or their own reviewer. Only the
  controller locks or installs (`pixi lock`, `pixi install`, `pixi update`), one
  at a time; implementers run tasks as `pixi run --as-is <task>`.
- **Review.** Every task is reviewed on two axes, *meets the spec* and
  *is good code*, from a diff file, the brief and the implementer's report. Do
  not pre-judge findings in the reviewer's prompt.
- **The fix loop.** Critical and Important findings get a fix round and a scoped
  re-review of the fix diff only, capped at five rounds. Minor findings are
  queued and fixed in one wave at the group's end. A trivial fix (a rewrap, a
  one-line change) is reviewed by the controller; one that adds or changes a
  claim, number or behaviour gets a re-review.
- **The ledger.** `.agent-workspace/progress.md` (git-ignored, in the primary
  checkout), first line naming the plan. It holds the preflight scan, every
  ruling, every completed task with its commit range, and every queued Minor.
  Conversation memory does not survive compaction.
- **Rule, don't stall.** Decide ambiguities and plan defects yourself, recording
  what you decided, why, and what it costs if wrong. Stop only for an
  irreversible operation, a security-sensitive action, publishing, a plan so
  broken every path forward is a guess, or a change to the approved design.
- **Report failure plainly**, with the command and its output.
- **Hand-back.** Give a PR title and description ready to paste, written for
  GitHub reviewers with **no hard wraps** (GitHub renders a newline in a PR body
  as a line break). List every ruling with its cost if wrong. End by
  recommending the maintainer clear the session, with a short continuation
  prompt naming the repo, the plan, the ledger and what comes next.

## Rules the work itself taught

Each of these cost a real round somewhere.

- **Assert exact output strings, never shape.** A test asserting
  `glob("*.parquet")` let a file named `results.gpkg.parquet` ship. Here that
  means exact file names, header lines and XML responses.
- **When a defect class recurs, fix the contract that permits it.** A second
  guard for the same failure means the guard belongs in the function that
  produced the bad value.
- **Never judge success through a pipe.** `cmd | tail` reports `tail`'s exit
  code. Redirect to a file, append `echo "EXIT=$?"` to it, then read the file.
- **Test what CI has, not what your machine has.** Guard a test by the resource
  it needs, not by whether it fails locally.
- **Green by silently skipping is worse than red.** Read the CI log for the
  collected test count; a green run that collected nothing is a failure.
- **Bisect a CI-only failure mechanically** before guessing: one process per
  test file, with `PYTHONFAULTHANDLER=1`, in one run. Each CI experiment costs
  the maintainer a push.
- **Stage after each verified step.** `git restore --worktree` restores from the
  index, so reverting an experiment also loses anything verified but unstaged.
- **Doc claims are re-measured, not diff-matched**, and every number written
  into a document states the command or run that produced it.
- **Prefer claims that cannot rot.** Cite a commit or a date, or say nothing
  about when.
- **Land a reformat alone**, in a commit with nothing else, after checking
  outstanding branches with
  `git merge-tree --write-tree --name-only <ours> <theirs>`.
- **Write commands for the shell they run in.** In zsh, a colon after `$VAR` can
  start a modifier even in double quotes: `"$ROOT:tests"` is `$ROOT`'s last path
  component plus `ests` (`:t` is the tail modifier). Brace it as
  `${ROOT}:tests`. In PowerShell, `$?` is a true/false flag; a native command's
  exit code is `$LASTEXITCODE`. Inline XML needs `--%` (see
  [gotchas.md](gotchas.md#powershell)).
- **Draft upstream issues in the repo**, one file each under `docs/upstream/`
  (create it with the first), named `YYYY-MM-DD-<project>-<topic>-issue.md`, one
  source line per paragraph. A human files them.

## Finishing a round

Before the final review, update dependencies on the round's last branch:

1. `pixi update`, committed **alone** (only `pixi.lock`), so it can be reverted
   by itself.
2. `pixi upgrade --dry-run`: list what the pins hold back in the PR description,
   each marked as a deliberate cap (keep, with its reason) or a stale one
   (remove). It unpins the manifest while it runs and leaves it unpinned if
   killed (*learned in a sibling repo, not yet verified here*), so run nothing
   else meanwhile, then check `git diff --exit-code pyproject.toml`.
3. Full verification
   ([AGENTS.md, Before handing back](../../AGENTS.md#before-handing-back) and
   [gotchas.md, Packaging and pixi](gotchas.md#packaging-and-pixi)), including
   `pixi install --locked --all`, the PyPI `grep` and a build. Compare the
   package lines of `git diff pixi.lock` for major jumps, downgrades and removed
   packages.
4. A final whole-branch review on the most capable model, over the full
   merge-base diff: it is the only reviewer that sees all groups together. One
   fix wave, one scoped re-review.
5. The hand-back lists every ruling of the round with its cost if wrong.

| pixi | What it changes | Closest conda habit |
| --- | --- | --- |
| `pixi lock` | The lock only, and only as much as the manifest forces; every version already locked is kept | `conda install --freeze-installed` |
| `pixi update [<package>]` | The lock: re-solves to the newest versions the manifest's pins allow; the manifest is untouched | `conda update --all` |
| `pixi upgrade` | The **manifest**: rewrites the pins to admit the newest releases, then locks | none; like deleting the pins in `environment.yml` and writing new versions back |

Never `pixi upgrade` here: this repo's pins are deliberate, and in a sibling
repo's probe (not yet verified here) it removed a cap and pinned every entry to
`>=newest,<next major`. After removing a cap or raising a floor, run
`pixi update <package>`, not `pixi lock`, which keeps a locked version that
still satisfies the edited manifest.
