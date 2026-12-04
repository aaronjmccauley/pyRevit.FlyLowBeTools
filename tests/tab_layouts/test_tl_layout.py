# -*- coding: utf-8 -*-
from flylow_tablayouts import layout as L


def _sample():
    docked = L.group(L.HORIZONTAL, [
        L.pane(["a", "b"], "b", {"w": [1.0, "Star"]}),
        L.group(L.VERTICAL, [L.pane(["c"]), L.pane(["d", "e"], "e")],
                {"w": [2.0, "Star"]}),
    ])
    return {
        "views": [{"uid": u, "title": u"View " + u.upper()}
                  for u in "abcdefg"],
        "active": "c",
        "docked": docked,
        "floating": [{"left": 10, "top": 20, "width": 300, "height": 200,
                      "node": L.pane(["f"])}],
    }


def test_check_name():
    assert L.check_name(u"  ") == (False, u"Type a name for the layout.",
                                   False)
    assert L.check_name(u" Plans ", [u"Sections"]) == (True, u"Plans", False)
    assert L.check_name(u"plans", [u"Plans"]) == (True, u"Plans", True)
    assert not L.check_name(u"x" * 61)[0]
    assert not L.check_name(u"a\tb")[0]


def test_pane_selects_first_when_unknown():
    assert L.pane(["a", "b"], "z")["selected"] == "a"
    assert L.pane([], None)["selected"] is None


def test_views_in_order_without_repeats():
    layout = _sample()
    # docked left to right, then floating, then views not placed anywhere
    assert L.layout_views(layout) == ["a", "b", "c", "d", "e", "f", "g"]
    assert [p["views"] for p in L.panes(layout["docked"])] == [
        ["a", "b"], ["c"], ["d", "e"]]


def test_prune_collapses_single_child_groups():
    layout = _sample()
    node = L.prune(layout["docked"], {"a", "d"})
    assert node["kind"] == L.GROUP
    assert [p["views"] for p in L.panes(node)] == [["a"], ["d"]]
    # the vertical group lost "c" and kept only one pane: that pane takes
    # the group's place and its size
    assert node["children"][1]["kind"] == L.PANE
    assert node["children"][1]["size"] == {"w": [2.0, "Star"]}
    assert node["children"][0]["selected"] == "a"
    assert L.prune(layout["docked"], set()) is None


def test_for_load_drops_missing_views():
    layout = _sample()
    out, missing = L.for_load(layout, {"a", "b", "e"})
    assert missing == [u"View C", u"View D", u"View F", u"View G"]
    assert out["active"] is None
    assert out["floating"] == []
    assert L.layout_views(out) == ["a", "b", "e"]
    assert not L.is_tiled(L.for_load(layout, {"a", "b"})[0])
    assert L.is_tiled(out)
    # the saved layout itself is untouched
    assert L.layout_views(layout) == list("abcdefg")


def test_describe():
    assert L.describe(_sample()) == (
        u"7 views  ·  3 tab groups  ·  1 floating window")
    one = {"views": [{"uid": "a"}], "docked": L.pane(["a"]),
           "floating": []}
    assert L.describe(one) == u"1 view"
    assert L.titles(_sample())[:2] == [u"View A", u"View B"]


VIEWS = [
    ("u1", u"Floor Plan: Level 1", u"Level 1"),
    ("u2", u"Ceiling Plan: Level 1", u"Level 1"),
    ("u3", u"Sheet: A101 - Plans", u"Plans"),
    ("u4", u"3D View: {3D}", u"{3D}"),
]


def test_match_exact_and_with_project_name():
    tabs = [(0, u"Floor Plan: Level 1", None),
            (1, u"Tower A - Ceiling Plan: Level 1", None),
            (2, u"Sheet: A101 - Plans - Tower A", None),
            (3, u"Tower A - 3D View: {3D}", None)]
    assert L.match_tabs(tabs, VIEWS) == {0: "u1", 1: "u2", 2: "u3",
                                         3: "u4"}


def test_match_by_name_only_when_unique():
    # "Level 1" names two views: never guess between them
    tabs = [(0, u"Level 1", None), (1, u"{3D}", None)]
    assert L.match_tabs(tabs, VIEWS) == {1: "u4"}


def test_match_leaves_out_other_projects():
    tabs = [(0, u"Floor Plan: Level 1", False),
            (1, u"Floor Plan: Level 1", True)]
    assert L.match_tabs(tabs, VIEWS) == {1: "u1"}


def test_match_uses_project_title_when_tabs_dont_say():
    tabs = [(0, u"Tower B - Floor Plan: Level 1", None),
            (1, u"Tower A - Floor Plan: Level 1", None)]
    assert L.match_tabs(tabs, VIEWS, u"Tower A") == {1: "u1"}


def test_match_each_view_once():
    tabs = [(0, u"Floor Plan: Level 1", None),
            (1, u"Floor Plan: Level 1", None)]
    # the first exact match takes the view; the second has nothing left
    assert L.match_tabs(tabs, VIEWS) == {0: "u1"}


def test_project_key():
    assert L.project_key(u"\\\\srv\\Tower.rvt", u"C:\\local\\Tower_jim.rvt",
                         u"Tower") == u"\\\\srv\\tower.rvt"
    assert L.project_key(None, u"C:\\Tower.rvt", u"Tower") == \
        u"c:\\tower.rvt"
    assert L.project_key(u"", u"", u"Project1") == u"unsaved:project1"
