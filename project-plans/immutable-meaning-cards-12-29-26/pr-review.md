# pr-review

## Round 1 — 01-01-27

```
verdict: tentative
next: proceed
blocking: 0
non-blocking: 3
base: e09926620dcdcf9e17eb320ecad143237d5a32dc
head: c498c1de9de832ab8f17fec3c3310002039497af
```

Scope: `origin/main...c498c1de` (37 commits, 46 files). Severity profile: none.

Tests: cited `ran: uv run --offline --group dev --with playwright==1.66.0 python -m pytest -q <32 affected test files, 4 parts> @ d98539bf -> pass`. d98539bf is an ancestor of HEAD and `git diff --name-only d98539bf..HEAD` lists only files under `docs/` and `project-plans/`, so no test was rerun. Lint was not rerun.

Checked in this round:

- Saved word text against `asks/`: for 136 words the two tables match the approved TSVs; the only differences are the approval date, " / " for commas, and the five approved case labels. The other seven (`в / во`, `за`, `до`, `несмотря на`, `и`, `ведь`, `просто (particle)`) have no approved TSV and were compared by eye with the approved pilot pictures; they match, apart from " / ".
- `approved-note-changes.tsv` against the old-note tables: 63 rows, 42 emptied, 21 shortened, `толком` emptied per the later answer.
- A scratch copy of the live collection (the live file was only copied and is byte-identical to the copy): dry run reports 63 old, 0 edited, full upload needed; a run without `--allow-full-upload` writes nothing; the real run saves 2 note types and 143 notes; a second run changes nothing; a backup is written.
- `anki-source-drift` on that copy, before and after: the only change is that the 63 `Additional Info` lines are gone.
- `tests/check_meaning_draft.py` with the saved tables on the updated copy (live translations, cues and notes): exit 0, no hits. Control: a seeded repeat on `несмотря на` is reported five times.
- `check-diff-hygiene.sh` OK; `verify-run-scope.sh` OK, 46 of 46 files claimed or harness-owned.

Completeness: all 20 subphases shipped. S1 to S16 are `met` and the diff or the copy run supports each. S11 and S12 are proven on copies only; the live run is in Post-landing checks. S7 was checked for a recorded reference, not for what the linked pages say.

### Doc files outside the docs root

- WARNING: real doc file outside the docs root (not blocking): libs/python/anki-tools/anki_tools/data/russian-vocabulary/README.md

### Unfinished items

- none

`check-unfinished.sh`: `OK: 0 dropped, 0 saved, 0 declined`. The one ask with no spec row, dark mode for the coding cards (12-31-26), is recorded in the progress log as applied live and synced that day; it is outside this diff and was not checked here.

Two defects in `meaning_cards.py` from the code gate are already in `docs/known-issues.md` and are not counted again.

### Findings

- [non-blocking] project-plans/immutable-meaning-cards-12-29-26/plan.md:462 — the live upload step names no command, and the repo's only upload stage would refuse. `anki_sync_and_restore.py --stage push` compares the collection with `~/anki-backups/review-state.json` (`anki_sync_and_restore.py:404`). That snapshot holds revlog 326328, studied 8153, suspended 7; the current copy gives 367238, 9749, 123. It therefore answers "run --stage rebuild again" (line 302), after the live collection has already been changed. `--stage rebuild` and the default `all` must not run: they import old packages and can add back deleted words. No repo code uses a "saved login" either; `push` asks for `ANKI_SYNC_USER` / `ANKI_SYNC_PASS` or prompts. Before go-live, write down the exact upload call (for example `anki_sync_and_restore.push` with a login) and that the rebuild stages are not to be run. The stale snapshot was read and the code traced; no sync was run.
- [non-blocking] project-plans/immutable-meaning-cards-12-29-26/plan.md:457 — the copy rehearsal does not work as written. The real run on the copy needs `--collection <copy>` (the default is the live collection) and `--allow-full-upload`, which only the live step names; without the flag the tool exits 1 (reproduced). The dry-run and drift steps need `--collection` too. Line 463 compares the review log, card count and due dates with "the values taken before the run", and no step takes them.
- [non-blocking] project-plans/immutable-meaning-cards-12-29-26/plan.md:459 — "compare them with the approved preview" depends on files that post-merge cleanup deletes. The preview script and pictures (`.artifacts/notes/l3/preview/`) and the approved text that `spec.md` points to (`asks/...`) are gitignored run-dir files, removed with the worktree. Copy `.artifacts/asks` and `.artifacts/notes/l3/preview` out before `cleanup-merged`.

### Open questions

- Should `прежде (adverb)` get a "first" use later? Its front keeps the cue "In earlier times, or first", while its one use and core idea cover only "earlier". Carried from the code gate; the cue is frozen and the text was approved, so it does not bar the merge.

## Round 2 — 01-02-27

```
verdict: tentative
next: proceed
blocking: 0
non-blocking: 2
base: e09926620dcdcf9e17eb320ecad143237d5a32dc
head: 44ebf33ba479227811d9c50ea4bf6c550cb99832
```

Scope: `c498c1de..44ebf33b` is `plan.md` (Post-landing checks), one Rounds row in `spec.md` and `pr-review.md`. Code, text and docs are unchanged since round 1 (`git diff --stat`), so that work was not repeated. Severity profile: none. `44ebf33b` is not yet on the remote branch (`c498c1de` is).

Tests: cited the green `ran:` record @ d98539bf; `git diff --name-only d98539bf..HEAD` lists only `docs/` and `project-plans/`. No test or lint rerun.

Round 1 findings, all fixed:

- Upload step: the calls are now written out, and the rebuild and push stages are ruled out.
- Rehearsal: `--collection` and `--allow-full-upload` are in place, and the before values are taken as file copies.
- Approved pictures: `asks` and `preview` are copied to `$KEEP` first, and `cleanup-merged` runs last.

The steps were run end to end with the three scripts taken from `plan.md`, on a copy of the collection, against a local sync server, with no external network (`unshare -rn`). The live file was only copied and its checksum is unchanged.

- Pull: `NO_CHANGES`, and it brought in a review made on a second client. `--upload` with nothing to upload stops.
- Rehearsal and live run: 143 notes updated, 63 of 63 old notes, `no other difference`, 367239 reviews before and after.
- Drift: 63 `Additional Info` lines gone and the count line changed, nothing else.
- Pictures: 84 rendered. They were not compared by eye again.
- A plain sync after the live run stops at `FULL_SYNC`. Restoring `before-live.anki2` after a clean run syncs with `NO_CHANGES`.
- `--upload`: `FULL_SYNC`, then `NO_CHANGES`; 0 pending; the second client is then asked for a full sync.
- The real `prefs21.db` loads with the script's method and holds the two keys it reads (values not printed).
- Not checked: the process name that `pgrep -x anki` must match, since Anki was not started.

`check-diff-hygiene.sh` OK; `verify-run-scope.sh` OK, 47 of 47 files.

### Doc files outside the docs root

- WARNING: real doc file outside the docs root (not blocking): libs/python/anki-tools/anki_tools/data/russian-vocabulary/README.md

### Unfinished items

- none

`check-unfinished.sh`: `OK: 0 dropped, 0 saved, 0 declined`.

### Findings

- [non-blocking] project-plans/immutable-meaning-cards-12-29-26/plan.md:450 — the restore step does not remove `"$LIVE-wal"`. If the tool is killed after writing, the log stays and is replayed over the restored file. Reproduced on a copy: a process added a field and exited without closing, leaving a 45352-byte `-wal`; after copying the backup over, the field was still there and `quick_check` said ok. No reviews are lost, the backup stays intact and a normal sync would not upload, but the restore silently does nothing. A clean exit leaves no `-wal` (seen in the run above). Add: with Anki closed, `rm -f "$LIVE-wal" "$LIVE-shm"` before the copy.
- [non-blocking] project-plans/immutable-meaning-cards-12-29-26/plan.md:488 — the second phone sync is requested but not confirmed before the desktop sync runs. The first one says "Confirm that it has finished" (Prepare). If the desktop pulls before the phone has finished, those reviews are lost at the full upload. Add the same "wait for the user to confirm" here.

### Open questions

- none new. The `прежде` question from round 1 still stands and does not bar the merge.
