# -*- coding: utf-8 -*-
from flylow_rename import settings as S


def test_round_trip():
    s = S.defaults()
    s["rules"]["views"]["suffix"] = u" - Opt B"
    s["copies"] = 3
    assert S.from_json(S.to_json(s)) == s


def test_missing_or_broken_json_gives_defaults():
    assert S.from_json(u"") == S.defaults()
    assert S.from_json(u"{not json") == S.defaults()
    assert S.from_json(u"[1, 2]") == S.defaults()


def test_bad_values_fall_back():
    saved = {"mode": "explode", "copies": "lots", "view_option": 3,
             "number_mode": "roman", "counter": {"pad": 99, "step": "x"},
             "rules": {"views": {"case": "shout", "suffix": 5,
                                 "regex": 1}}}
    s = S.clean(saved)
    assert s["mode"] == "duplicate"
    assert s["copies"] == 1
    assert s["view_option"] == "duplicate"
    assert s["number_mode"] == "letter"
    assert s["counter"] == {"start": 1, "step": 1, "pad": 6,
                            "style": "number", "list": u""}
    assert s["rules"]["views"]["case"] == "keep"
    assert s["rules"]["views"]["suffix"] == u""
    assert s["rules"]["views"]["regex"] is True


def test_copies_clamped():
    assert S.clean({"copies": 500})["copies"] == 50
    assert S.clean({"copies": 0})["copies"] == 1


def test_unknown_keys_ignored():
    s = S.clean({"surprise": 1, "rules": {"other": {}}})
    assert "surprise" not in s and "other" not in s["rules"]


def test_counter_style_and_list_kept():
    s = S.clean({"counter": {"style": "list", "list": u"Existing, New"}})
    assert s["counter"]["style"] == "list"
    assert s["counter"]["list"] == u"Existing, New"
    assert S.clean({"counter": {"style": "roman"}})["counter"]["style"] == \
        "number"
