# Parallel worktrees

1. Confirm branch and worker authorization, a clean base and independent file ownership. Freeze shared contracts, dependencies, lockfiles and route exports in one verified coordinator commit. Use sequential execution if isolation is unavailable.
2. Create one worktree per worker at that commit. Antigravity uses `workspace: "branch"`. Claude Code uses `isolation: "worktree"`. For Git use `git worktree add` under the host's approved root. Confirm unique absolute paths and branches, equal starting SHAs, distinct ports, test databases and build output directories. Record these before edits.
3. Give each worker its AC IDs and owned files. Supply only needed development settings and isolated test data. Never copy the full environment. Install or make compatible dependencies available. Only the coordinator edits manifests, shared contracts, lockfiles and barrels.
4. Inspect each diff and verify in its checkout. Merge green branches serially into the coordinator and run the full gate after each merge. If a worker fails, touches shared files or a merge conflicts, stop integration, record the last green commit, preserve branches and resolve ownership before continuing. Verify the combined result again.
5. Stop owned servers. Remove only clean, merged worktrees created by this task when permitted. Preserve unmerged or dirty work and document its location.
