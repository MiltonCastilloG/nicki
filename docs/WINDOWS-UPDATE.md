# Updating Nicki on a Windows machine

Applies to an existing Nicki clone (version in `nicki_version.yaml`, currently 0.3.0). Run everything from the repo root in PowerShell or Git Bash.

## 0. Before you start (on the source machine)

Push what you want the Windows machine to receive. `git pull` only sees pushed commits.

```bash
git status            # uncommitted edits are NOT transferred
git push origin main
```

## 1. Check for in-flight work

Update between tasks, not in the middle of one.

```powershell
git status
Get-Content global-status.json
```

- `git status` should show nothing under `workflow-runtime/`. If it does, commit or stash it first.
- If `global-status.json` lists active tasks, finish or close them first. Their worktrees live under `worktrees/` and `projects/*/worktrees/`.

## 2. Pull

```powershell
git fetch origin
git pull --ff-only origin main
```

If `--ff-only` refuses, local commits diverge from the remote. Stop and resolve that on purpose; don't force it.

## 3. Re-run the installer

```powershell
python install.py        # or: py -3 install.py
```

It is safe to repeat. It:

- keeps your existing `nicki-workspace.yaml` ("registry skipped")
- repairs `.cursor/agents`, `.cursor/skills`, `.claude/agents` and `.claude/skills`
- regenerates `.cursor/rules/nicki-default.mdc` and `CLAUDE.md`

### Symlinks vs copies (the Windows catch)

Look at the installer's last lines:

| Output | Meaning | What to do on every later update |
| ------ | ------- | -------------------------------- |
| `... (links)` | Symlinks work. Runtime edits are live. | Nothing extra. |
| `warning: directory symlinks unavailable ... copied agents/skills` | `.claude/` and/or `.cursor/` hold stale **copies**. | Re-run `python install.py` after every pull or runtime edit. |

To get real links, turn on **Developer Mode** (Settings → System → For developers), or run the shell as Administrator. Then:

```powershell
git config core.symlinks true
python install.py
```

If a link ever shows up as a plain text file containing `../workflow-runtime/agents`, that is the git checkout placeholder. `install.py` detects and replaces it.

## 4. Verify

```powershell
python test.py
```

Expect it to pass. A `rule_drift` failure means the `.mdc` is out of date; re-run `python install.py`.

Also confirm the runtime is current:

```powershell
git log -1 --oneline
Get-Content nicki_version.yaml
Get-Content .claude\agents\sheep-execute.md -TotalCount 6
```

The last command reads through the link or copy, so it shows what Claude Code will actually load.

## 5. Restart the host

Close and reopen Claude Code or Cursor on the repo folder so it reloads agents, skills and `CLAUDE.md`. Then try `nicki what's next`.

## Troubleshooting

| Symptom | Fix |
| ------- | --- |
| `python` not found | Use `py -3 install.py`, or install Python 3 and tick "Add to PATH". |
| `git` not found | Install Git for Windows and reopen the terminal. |
| Agents behave like the old version | You have copies. Re-run `python install.py`, then restart the host. |
| Line-ending noise in `git status` | `git config core.autocrlf input`, then `git status` again. |
| `git pull` blocked by local changes in `workflow-runtime/` | `git stash`, pull, then `git stash pop`. Check the result by hand. |

## Never touch during an update

These are local state and gitignored, so a pull leaves them alone. Don't delete or recreate them:

- `global-status.json`, `nicki-workspace.yaml`
- `projects/*` (managed clones) and `worktrees/*`
- `current-task/` contents
