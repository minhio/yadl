# Safe inspection

Keep all checkout access in the confirmed read-only environment. Use `git --no-optional-locks --no-replace-objects -c core.fsmonitor=false -c core.untrackedCache=false` for each Git read. Set `GIT_NO_LAZY_FETCH=1` and `GIT_TERMINAL_PROMPT=0` for the process. Inspect local objects only. Active replacement refs, missing objects or unavailable isolation require a separate verified snapshot or a blocked result.

- For commit pairs and cached changes only, use `diff --no-ext-diff --no-textconv --ignore-submodules=none` with both pinned endpoints or `--cached`. Check both intent-to-add states.
- Avoid Git status and unstaged Git diffs. They can invoke configured clean filters. Compare the working bytes and modes directly with index entries from `ls-files --stage -z`. Read the stored blob with `cat-file blob <object-id>`. Read symlink targets without following them. Use direct file reads or a safe in-memory comparison. Treat missing indexed files as deletions and inspect non-ignored new files separately.
- Avoid configured helpers, filters and external diff drivers. Use the same precautions for capture, inspection and confirmation.
- Check exact directory-entry spelling for each path component. Stop before descending through a symlink, Windows junction or other directory reparse point. For `--from-empty` include the full HEAD tree and all local layers.

Check content and modes separately, even with `core.filemode` disabled. Include POSIX permissions differing from 0644 or 0755, gitlinks, additions, deletions and file/directory replacements. For historical ranges search unchanged callers at the pinned end commit. Never substitute current files.
