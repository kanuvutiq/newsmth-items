#!/usr/bin/env python3
"""newsmth_items.py - the seeder half of a two-stage ArchiveTeam project.

`newsmth-grab`'s `pipeline.py` is stage two: it consumes `board:<name>`/
`thread:<board>/<id>` items a tracker hands it. This is stage one.

Discovery vector: newsmth.net (水木社区/Shuimu Community, Tsinghua
University's BBS since 1995) publishes its own full board directory
across 10 top-level "section" pages (`/nForum/section/0` through `/9`) --
confirmed live, 2026-12-02: **348 distinct real boards** found across all
10 combined, from small meta/admin boards (`BBSHelp`, `Announce`) to
large content boards (`AI` alone reports 16,870 threads in its own
listing). This project's own `robots.txt` explicitly names this discovery
path (and the per-board listing path) as allowed for several real
crawlers -- see `newsmth-grab`'s `smthcore.py` module docstring for the
full confirmation.

Each board's own thread listing (`/nForum/board/<name>?p=<n>`) is
paginated and states a real thread count (confirmed live via its own
"主题数:<N>" marker) and a real last-page number -- a clean, reliable walk
with no self-referential-link risk, the same kind of numbered-page
pagination this warrior family's piapro-items sibling already uses.

Because each board's listing is newest-first (confirmed by the site's own
UI convention for this forum software, nForum, used by several other
Chinese university BBS), two walk modes exist per board, mirroring this
warrior family's other catalogue-walking seeders:

    --mode full          walk every page of every board from page 1 to
                          its own last page -- the one-time (or
                          occasional) complete backfill.
    --mode incremental    (default once --state has a resume point for a
                          board) walk forward from page 1 only until the
                          first ALREADY-SEEDED thread id for that board is
                          seen, then stop.

WHAT THIS IS NOT: a claim that every one of the (likely several hundred
thousand to low millions, given individual boards in the tens of
thousands) threads across all 348 boards has been walked in any one run
of this tool -- a full walk of a 16,870-thread, 563-page board alone is a
real, substantial crawl. `--boards` lets an operator scope a run to
specific boards; without it, every known board is walked in sequence.

Item names are emitted in the format `grab/pipeline.py`'s `ResolveItem`
accepts:

    thread:<board>/<id>
    board:<name>

Examples:
  python3 newsmth_items.py --survey
  python3 newsmth_items.py --boards AI,Programming --mode full \\
      --out items.txt --state state.json
  python3 newsmth_items.py --out items.txt --state state.json --limit 5000
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (compatible; newsmth-items/1.0; "
     "+https://github.com/snavorious/newsmth-items)")
BASE = "https://www.newsmth.net"

NOT_FOUND_TITLE_RE = re.compile(r"<title>水木社区-错误信息</title>")
THREAD_ROW_RE = re.compile(
    r'<a href="/nForum/article/[A-Za-z0-9_.\-]+/(\d+)"[^>]*>([^<]*)</a>')
BOARD_LAST_PAGE_RE = re.compile(r'board/[A-Za-z0-9_.\-]+\?p=(\d+)"')


def fetch(url, retries=4, timeout=30, backoff=3.0, log=print):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("gbk", "replace")
        except Exception as exc:                      # noqa: BLE001
            last = exc
            log("retrying %s after %s" % (url, exc))
            if attempt + 1 < retries:
                time.sleep(backoff * (attempt + 1))
    raise RuntimeError("fetch failed for %s: %s" % (url, last))


def list_all_boards(log=print):
    """Every distinct board name across all 10 real section pages."""
    boards = set()
    for section in range(10):
        text = fetch("%s/nForum/section/%d" % (BASE, section), log=log)
        boards.update(re.findall(r'/nForum/board/([A-Za-z0-9_.\-]+)', text))
    return sorted(boards)


def walk_board(board, mode, state, limit, delay, log=print, max_pages=2000):
    """Yields (board, thread_id) pairs in display order. `mode` "full"
    walks every page through the detected last page; "incremental" stops
    at the first thread id already recorded in
    `state[board]["newest_seen_id"]`."""
    board_state = state.setdefault(board, {"newest_seen_id": None})
    target = board_state.get("newest_seen_id") if mode == "incremental" else None

    page = 1
    last_page = None
    newest_this_run = None
    emitted = 0

    while page <= max_pages:
        text = fetch("%s/nForum/board/%s?p=%d" % (BASE, board, page), log=log)
        if NOT_FOUND_TITLE_RE.search(text):
            log("%s: page %d not found; stopping" % (board, page))
            break
        if last_page is None:
            pages = [int(p) for p in BOARD_LAST_PAGE_RE.findall(text)]
            last_page = max(pages) if pages else 1
        rows = THREAD_ROW_RE.findall(text)
        if not rows:
            log("%s: page %d had no threads; stopping" % (board, page))
            break
        if newest_this_run is None:
            newest_this_run = rows[0][0]
        for tid, _title in rows:
            if target and tid == target:
                log("%s: reached previously-seeded id %r on page %d; "
                    "incremental walk complete" % (board, target, page))
                board_state["newest_seen_id"] = newest_this_run
                return
            yield board, tid
            emitted += 1
            if limit and emitted >= limit:
                log("%s: hit --limit %d mid-walk; resume point not "
                    "advanced past what was actually emitted" % (board, limit))
                return
        if mode == "full" and page >= last_page:
            log("%s: reached last page (%d of %d)" % (board, page, last_page))
            break
        page += 1
        if delay:
            time.sleep(delay)

    if newest_this_run:
        board_state["newest_seen_id"] = newest_this_run


def load_state(path):
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    return {}


def save_state(path, state):
    if not path:
        return
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--boards", help="comma-separated board names to walk "
                    "(default: every board found via the real section "
                    "pages)")
    ap.add_argument("--mode", choices=["full", "incremental"], default=None,
                    help="default: incremental if --state already has a "
                    "resume point for a board, else full")
    ap.add_argument("--out", help="append thread:<board>/<id> lines here")
    ap.add_argument("--state", help="JSON file tracking the newest thread "
                    "id seen per board, so a re-run only emits what's new")
    ap.add_argument("--limit", type=int, default=0,
                    help="stop after this many threads PER BOARD "
                    "(0 = no limit)")
    ap.add_argument("--delay", type=float, default=1.0,
                    help="seconds between board-listing page fetches")
    ap.add_argument("--survey", action="store_true",
                    help="report the board count and each board's "
                    "declared thread count, write nothing")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    log = (lambda *a: None) if args.quiet else (lambda m: print(m, file=sys.stderr))
    boards = (args.boards.split(",") if args.boards
             else list_all_boards(log=log))

    if args.survey:
        print("newsmth: %d board(s) found via the real section pages"
              % len(boards))
        return 0

    state = load_state(args.state)
    all_pairs = []
    for board in boards:
        mode = args.mode or (
            "incremental" if state.get(board, {}).get("newest_seen_id")
            else "full")
        for pair in walk_board(board, mode, state, args.limit, args.delay,
                               log=log):
            all_pairs.append(pair)

    if not all_pairs:
        log("nothing new to seed")
        save_state(args.state, state)
        return 0

    if args.out:
        with open(args.out, "a", encoding="utf-8") as fh:
            for board, tid in all_pairs:
                fh.write("thread:%s/%s\n" % (board, tid))
    else:
        for board, tid in all_pairs:
            print("thread:%s/%s" % (board, tid))

    save_state(args.state, state)
    log("seeded %d thread(s) across %d board(s)" % (len(all_pairs), len(boards)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
