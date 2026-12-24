# ADR-1060: The read cache is bounded by bytes and saved at most once in a while

- Status: Proposed
- Date: 2026-12-23
- Deciders: maintainers (brief #2609, filed on the owner's word in the steward chat, 2026-12-23)
- Related: brief #1251 (ADR-0548), brief #1314 (ADR-0555), brief #1336 (ADR-0566), plan #661
- Amends: ADR-0548 (decision 1)
- Requirements: REQ-071

Protected classes: `scripts/agk/`, `tests/kit/`, `docs/`, `config/` (its signal row)

## Context

On 2026-12-11 the guarded merge of #2478 stalled 20 minutes inside `merge_cleared.py` with no output, rewriting a
112 MB read cache file; it ended only when the run was restarted with the cache off (the steward's `Tell:` on #204).
The read cache of `session.py` was capped by entry count only (`CACHE_KEPT = 4000`), and one comment page of a long
issue holds about half a megabyte, so the cap allowed about 2 GB. Each GET that returned an ETag re-read, parsed,
merged and rewrote the whole file, and the comment store was rewritten whole the same way. A folder named by
`AGK_READ_CACHE` that could not be used turned the cache off silently.

## Decision

1. **One bounded writer.** `cache_write` in `session.py` writes both the read cache and the comment store: the newest
   items (an entry by its read time `at`, a brief of the store by its newest comment id) that fit within
   `CACHE_BYTES` (32 MiB of serialized JSON per file) and `CACHE_KEPT` items, by a temp file and an atomic rename.
   `cache_read` is the one reader of both files.
2. **No oversized body.** A body whose serialized size is over `ENTRY_BYTES` (2 MiB) is never kept, as a body
   without an ETag is never kept.
3. **A save gap.** `keep` and `set_meta` save at most once each `CACHE_SAVE_GAP` (30 seconds, by the monotonic
   clock); the exit save writes the rest. A run that ends by a signal before it loses only reads.
4. **A size read before any parse.** A file over twice `CACHE_BYTES` is never parsed: it reads as empty and the next
   save replaces it with the bounded set, with one line `read cache: a file over its bound was dropped
   (AGK_READ_CACHE names the folder, or off)`.
5. **A time bound.** A save whose read, merge and write took longer than `CACHE_SAVE_SECONDS` (10 seconds) turns the
   cache off for the rest of the process with one line `read cache: off for this run, a save took too long
   (AGK_READ_CACHE)`; the next run starts it again.
6. **A folder that cannot be used says so.** A cache folder that is a file or a link, is open to others, belongs to
   another user or cannot be made turns the cache off with one line `read cache: off (AGK_READ_CACHE: the folder
   cannot be used)`; `off`, in any case, stays silent. Each line goes to standard error once per process and names
   the setting, never the folder or a size.
7. **No setting.** The four bounds are constants beside `CACHE_KEPT` (Q-1211b-1).
8. **The class stays closed.** `tests/kit/test_read_cache_bound.py` reads `session.py` by `ast` and fails when
   `ReadCache` or `CommentStore` reads or writes its file other than through the pair, and runs the eight-writer
   script and asserts every file left is within `CACHE_BYTES`.

## Consequences

The conductor's merge, plan and waits, which read through the cache (ADR-0566), never stall minutes on a cache file;
a run of many reads rewrites the file a few times, not once per read. An entry dropped by the bound is read again in
full once. The one file per repository, the merge over another run's writes, the ETag reuse and `AGK_READ_CACHE` are
unchanged; `github_reads`, `github_transport` and personal mode keep their behaviour.

## Residual

- 2026-12-23: Q-1211b-2: whether `os.replace` on Windows fails while another process holds the file open (verify);
  a failed replace is skipped as before, with no retry and no line.
- 2026-12-23: the brief names `docs/` among this ADR's classes; `docs/` is not a protected class
  (`config/protected-paths.txt` names `docs/requirements.md` alone). `config/` is added for the signal row that
  ADR-1018 asks of every ADR, in the shared-mechanical `config/signals.toml` (ADR-1054); the brief's `Touches:` does
  not name it.
