#!/usr/bin/env python3
"""Unit tests for newsmth_items.py (no network needed)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
import newsmth_items as NI

FAKE_NOT_FOUND_PAGE = "<html><head><title>水木社区-错误信息</title></head><body></body></html>"


def _fake_board_page(rows, board="Test", last_page=1):
    links = "".join('<a href="/nForum/article/%s/%s">%s</a>' % (board, tid, title)
                    for tid, title in rows)
    pager = "".join('<a href="/nForum/board/%s?p=%d">%d</a>' % (board, n, n)
                    for n in range(2, last_page + 1))
    return links + pager


def _fake_section_page(boards):
    return "".join('<a href="/nForum/board/%s">%s</a>' % (b, b) for b in boards)


def test_list_all_boards_dedupes_across_sections():
    real = NI.fetch
    pages = {0: _fake_section_page(["A", "B"]), 1: _fake_section_page(["B", "C"])}
    NI.fetch = lambda url, **kw: pages.get(
        int(url.rsplit("/", 1)[-1]) if url.rsplit("/", 1)[-1].isdigit() else -1, "")
    try:
        boards = NI.list_all_boards(log=lambda *_: None)
    finally:
        NI.fetch = real
    assert boards == ["A", "B", "C"]
    print("test_items: list_all_boards dedupes a board appearing in more "
          "than one section page")


def test_walk_board_full_mode_stops_at_last_page():
    pages = {
        1: _fake_board_page([("10", "a"), ("9", "b")], last_page=2),
        2: _fake_board_page([("8", "c")], last_page=2),
    }
    real = NI.fetch
    NI.fetch = lambda url, **kw: pages.get(
        int(url.rsplit("p=", 1)[-1]) if "p=" in url else 1, "")
    try:
        state = {}
        pairs = list(NI.walk_board("Test", "full", state, limit=0, delay=0,
                                   log=lambda *_: None))
        assert pairs == [("Test", "10"), ("Test", "9"), ("Test", "8")]
        assert state["Test"]["newest_seen_id"] == "10"
    finally:
        NI.fetch = real
    print("test_items: walk_board (full mode) walks every page of a "
          "board to its own last page")


def test_walk_board_incremental_mode_stops_at_known_id():
    pages = {
        1: _fake_board_page([("20", "new1"), ("19", "new2")], last_page=2),
        2: _fake_board_page([("18", "old"), ("17", "older")], last_page=2),
    }
    real = NI.fetch
    NI.fetch = lambda url, **kw: pages.get(
        int(url.rsplit("p=", 1)[-1]) if "p=" in url else 1, "")
    try:
        state = {"Test": {"newest_seen_id": "18"}}
        pairs = list(NI.walk_board("Test", "incremental", state, limit=0,
                                   delay=0, log=lambda *_: None))
        assert pairs == [("Test", "20"), ("Test", "19")]
        assert state["Test"]["newest_seen_id"] == "20"
    finally:
        NI.fetch = real
    print("test_items: walk_board (incremental mode) stops at the first "
          "previously-seeded thread id")


def test_walk_board_not_found_stops_cleanly():
    real = NI.fetch
    NI.fetch = lambda url, **kw: FAKE_NOT_FOUND_PAGE
    try:
        pairs = list(NI.walk_board("NoSuchBoard", "full", {}, limit=0,
                                   delay=0, log=lambda *_: None))
    finally:
        NI.fetch = real
    assert pairs == []
    print("test_items: walk_board recognizes the real always-200 error "
          "title and stops cleanly for a nonexistent board")


def test_main_seeds_across_multiple_boards():
    real = NI.fetch

    def fake_fetch(url, **kw):
        if "board/A" in url:
            return _fake_board_page([("1", "x")], board="A")
        if "board/B" in url:
            return _fake_board_page([("2", "y")], board="B")
        return ""

    NI.fetch = fake_fetch
    tmp = tempfile.mkdtemp()
    out_path = os.path.join(tmp, "items.txt")
    state_path = os.path.join(tmp, "state.json")
    try:
        rc = NI.main(["--boards", "A,B", "--out", out_path,
                     "--state", state_path, "--quiet"])
        assert rc == 0
        with open(out_path) as fh:
            lines = fh.read().splitlines()
        assert lines == ["thread:A/1", "thread:B/2"]

        # A second run against unchanged data seeds nothing new.
        rc = NI.main(["--boards", "A,B", "--out", out_path,
                     "--state", state_path, "--quiet"])
        assert rc == 0
        with open(out_path) as fh:
            lines = fh.read().splitlines()
        assert lines == ["thread:A/1", "thread:B/2"]
    finally:
        NI.fetch = real
    print("test_items: main() seeds thread:<board>/<id> items across "
          "multiple boards, and a re-run against unchanged data seeds "
          "nothing new via --state")


def main():
    test_list_all_boards_dedupes_across_sections()
    test_walk_board_full_mode_stops_at_last_page()
    test_walk_board_incremental_mode_stops_at_known_id()
    test_walk_board_not_found_stops_cleanly()
    test_main_seeds_across_multiple_boards()
    print("test_items: all passed")


if __name__ == "__main__":
    main()
