# -*- coding: utf-8 -*-
import io
import os

import pytest

from flylow_tablayouts import store


def test_missing_file_is_empty(tmp_path):
    data = store.load(str(tmp_path / "none.json"))
    assert data == {"version": store.VERSION, "projects": {}}


def test_round_trip(tmp_path):
    path = str(tmp_path / "sub" / "tab_layouts.json")
    data = store.load(path)
    store.put(data, "k", u"Tower Ä", u"Plans", {"views": [], "docked": None})
    store.put(data, "k", u"Tower Ä", u"another", {"views": []})
    store.save(path, data)
    again = store.load(path)
    assert store.sorted_names(again, "k") == [u"another", u"Plans"]
    assert store.layouts(again, "k")[u"Plans"]["name"] == u"Plans"
    assert again["projects"]["k"]["title"] == u"Tower Ä"
    assert not os.path.exists(path + ".tmp")


def test_delete_removes_empty_project(tmp_path):
    data = store.load(str(tmp_path / "x.json"))
    store.put(data, "k", u"T", u"A", {})
    assert store.delete(data, "k", u"A")
    assert not store.delete(data, "k", u"A")
    assert data["projects"] == {}
    assert store.layouts(data, "k") == {}


def test_damaged_file_raises(tmp_path):
    path = str(tmp_path / "bad.json")
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(u"{not json")
    with pytest.raises(ValueError):
        store.load(path)
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(u"[]")
    with pytest.raises(ValueError):
        store.load(path)
