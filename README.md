# newsmth-items

The seeder half of a two-stage ArchiveTeam-style project for
[newsmth.net](https://www.newsmth.net/) (水木社区/"Shuimu Community").
[`newsmth-grab`](https://github.com/snavorious/newsmth-grab)'s
`pipeline.py` is stage two: it consumes `thread:<board>/<id>`/
`board:<name>` items a tracker hands it. This is stage one.

## Discovery vector

newsmth.net publishes its own full board directory across 10 top-level
"section" pages (`/nForum/section/0` through `/9`) -- confirmed live,
2026-12-02: **348 distinct real boards** found across all 10 combined,
from small meta/admin boards (`BBSHelp`, `Announce`) to large content
boards (`AI` alone reports 16,870 threads in its own listing). This
discovery path is explicitly named as allowed for several real crawlers
in the site's own `robots.txt` -- see `newsmth-grab`'s `smthcore.py`
module docstring for the full confirmation.

Each board's own thread listing (`/nForum/board/<name>?p=<n>`) is
paginated and states a real thread count (confirmed live via its own
"主题数:<N>" marker) and a real last-page number -- a clean, reliable walk
with no self-referential-link risk, the same kind of numbered-page
pagination this warrior family's piapro-items sibling already uses.

```
python3 newsmth_items.py --survey
python3 newsmth_items.py --boards AI,Programming --mode full \
    --out items.txt --state state.json
python3 newsmth_items.py --out items.txt --state state.json --limit 5000
```

`--boards` scopes a run to specific boards (comma-separated); without it,
every board found via the real section pages is walked. `--state` tracks
the newest thread id seen per board, so a re-run only emits what's
genuinely new; hitting `--limit` mid-walk deliberately does NOT advance
that mark (same convention this warrior family's tstorage-items sibling
uses) -- stopping early must never cause the next run to silently skip
whatever was between the old mark and wherever this run happened to stop.

**What this is not**: a claim that every one of the (likely several
hundred thousand to low millions, given individual boards in the tens of
thousands) threads across all 348 boards has been walked in any one run
of this tool -- a full walk of a 16,870-thread, 563-page board alone is a
real, substantial crawl, and `newsmth-grab`'s own `smthcore.py` documents
a real, confirmed guest-read rate limit that makes a long, unpaced run
impractical (see that repo's README/SUBMISSION.md).

**What this is not, second item**: a guarantee every seeded thread stays
reachable by the time a warrior gets to it -- a thread can always be
deleted or edited after it was seeded, same as any other seeder's output
going briefly stale. The grab pipeline discovers and records that
outcome, not a failure of this seeder.

## Tests

```
python3 tests/test_items.py
```

Fully offline -- mocks every HTTP call.

## License

MIT.
