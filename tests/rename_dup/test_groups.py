# -*- coding: utf-8 -*-
"""Model and detail group types in the rename engine."""
from flylow_rename import plan, settings as S


def gtype(id_, name, kind="model_group", **extra):
    group = {"model_group": "ModelGroup", "detail_group": "DetailGroup",
             "attached_group": "AttachedDetailGroup",
             "nested_group": "ModelGroup"}[kind]
    item = {"id": id_, "kind": kind, "group": group, "name": name,
            "tokens": {}}
    item.update(extra)
    return item


def existing(items):
    names = {}
    for item in items:
        parts = ([item] + list(item.get("attached") or ())
                 + list(item.get("nested") or ()))
        for each in parts:
            names.setdefault(each["group"], set()).add(each["name"])
    return {"names": names, "numbers": set()}


def settings(**changes):
    s = S.defaults()
    for key, rule_set in (("groups", "groups"), ("parts", "group_parts")):
        if key in changes:
            s["rules"][rule_set].update(changes.pop(key))
    s.update(changes)
    return s


def unit_a():
    return gtype(1, u"Unit A",
                 attached=[gtype(2, u"Unit A Furniture", "attached_group")],
                 nested=[gtype(3, u"Bath 1", "nested_group")], swap=2)


def test_new_settings_have_defaults_and_survive_json():
    s = S.defaults()
    assert s["group_parts_same"] is True
    assert s["group_swap"] is False and s["group_nested"] is False
    assert "groups" in s["rules"] and "group_parts" in s["rules"]
    s["group_swap"] = True
    s["rules"]["groups"]["suffix"] = u"-mirror"
    assert S.from_json(S.to_json(s)) == s


def test_old_saved_settings_get_group_defaults():
    s = S.clean({"mode": "rename", "rules": {"views": {"suffix": u"x"}}})
    assert s["rules"]["groups"]["suffix"] == u""
    assert s["group_nested"] is False


def test_duplicate_group_makes_new_type_and_attached_follow():
    items = [unit_a()]
    rows = plan.build(items, settings(groups={"suffix": u"-mirror"}),
                      existing(items))
    assert [r["new"] for r in rows] == [u"Unit A-mirror",
                                        u"Unit A Furniture-mirror"]
    assert rows[0]["option"] == u"New type"
    assert rows[1]["parent"] == rows[0]["key"]
    assert rows[1]["option"] == u"With the group"
    assert plan.summary(rows)["runnable"]


def test_nested_rows_only_when_ticked():
    items = [unit_a()]
    rows = plan.build(items, settings(groups={"suffix": u" B"},
                                      group_nested=True), existing(items))
    assert [r["kind"] for r in rows] == ["model_group", "attached_group",
                                         "nested_group"]
    assert rows[2]["new"] == u"Bath 1 B"
    assert rows[2]["option"] == u"New type"


def test_nested_unknown_is_explained():
    item = gtype(1, u"Unplaced", nested_unknown=True)
    rows = plan.build([item], settings(groups={"suffix": u" B"},
                                       group_nested=True), existing([item]))
    assert "stay shared" in rows[0]["message"]
    assert rows[0]["status"] == "ok"


def test_swap_shows_on_first_copy_only():
    items = [unit_a()]
    rows = plan.build(items, settings(copies=2, group_swap=True,
                                      groups={"suffix": u" {#}"}),
                      existing(items))
    tops = [r for r in rows if not r["parent"]]
    assert u"swap 2 placed" in tops[0]["option"]
    assert u"swap" not in tops[1]["option"]


def test_parts_own_rules_and_group_token():
    items = [unit_a()]
    s = settings(groups={"suffix": u"-mirror"}, group_parts_same=False,
                 parts={"full": True, "pattern": u"{group} - Furn"})
    rows = plan.build(items, s, existing(items))
    assert rows[1]["new"] == u"Unit A-mirror - Furn"


def test_group_name_clash_is_per_kind():
    model = gtype(1, u"Core")
    detail = gtype(5, u"Core B", "detail_group")
    items = [model, detail]
    rows = plan.build(items, settings(groups={"suffix": u" B"}),
                      existing(items))
    # A model group "Core B" doesn't clash with the detail group "Core B".
    assert rows[0]["new"] == u"Core B"
    assert rows[0]["status"] == "ok"
    # A detail group copy named like an existing detail group does.
    rows = plan.build([gtype(6, u"Core", "detail_group")],
                      settings(groups={"suffix": u" B"}),
                      existing(items + [gtype(6, u"Core", "detail_group")]))
    assert rows[0]["status"] == "conflict"
    assert u"detail group" in rows[0]["message"]


def test_rename_only_renames_type_and_attached():
    items = [unit_a()]
    rows = plan.build(items, settings(mode="rename",
                                      groups={"suffix": u" (old)"}),
                      existing(items))
    assert [r["status"] for r in rows] == ["ok", "ok"]
    assert all(r["option"] == u"Rename" for r in rows)
    # nested groups are never touched by a rename
    assert not [r for r in rows if r["kind"] == "nested_group"]


def test_rename_swap_names_between_groups():
    a, b = gtype(1, u"Unit A"), gtype(2, u"Unit B")
    rows = plan.build([a, b], settings(mode="rename"), existing([a, b]),
                      manual={u"1:1": u"Unit B", u"2:1": u"Unit A"})
    assert [r["status"] for r in rows] == ["ok", "ok"]
    assert plan.swap_needed(rows, [a, b])


def test_uncopyable_group_skips_its_parts():
    item = gtype(1, u"Odd", can_copy=False,
                 attached=[gtype(2, u"Odd Det", "attached_group")])
    rows = plan.build([item], settings(groups={"suffix": u" B"}),
                      existing([item]))
    assert [r["status"] for r in rows] == ["skipped", "skipped"]


def test_child_follows_parent_rule_group():
    items = [unit_a()]
    extra = {"name": u"Opt", "rules": S.defaults()["rules"],
             "sheet_views_same": True, "group_parts_same": True}
    extra["rules"]["groups"]["suffix"] = u" OPT"
    rows = plan.build(items, settings(groups={"suffix": u" M"}),
                      existing(items), groups=[extra], assign={u"1:1": 1})
    assert rows[0]["new"] == u"Unit A OPT"
    assert rows[1]["new"] == u"Unit A Furniture OPT"
    assert rows[1]["rule_group"] == 1
