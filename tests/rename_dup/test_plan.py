# -*- coding: utf-8 -*-
from flylow_rename import plan, settings as S


def view(id_, name, group="FloorPlan", **extra):
    item = {"id": id_, "kind": "view", "group": group, "name": name,
            "tokens": {"level": u"Level 1"}, "allowed": plan.VIEW_OPTIONS}
    item.update(extra)
    return item


def sheet(id_, number, name, placed=()):
    return {"id": id_, "kind": "sheet", "group": None, "name": name,
            "number": number, "tokens": {"number": number,
                                         "sheetname": name},
            "placed": list(placed)}


def existing(items, extra_names=(), extra_numbers=()):
    names, numbers = {}, set(extra_numbers)
    for item in items:
        if item.get("group"):
            names.setdefault(item["group"], set()).add(item["name"])
        if item["kind"] == "sheet":
            numbers.add(item["number"])
            for v in item.get("placed", ()):
                names.setdefault(v["group"], set()).add(v["name"])
    for group, name in extra_names:
        names.setdefault(group, set()).add(name)
    return {"names": names, "numbers": numbers}


def settings(**changes):
    s = S.defaults()
    rule_changes = changes.pop("views", None)
    if rule_changes:
        s["rules"]["views"].update(rule_changes)
    for key, rule_set in (("sheet_number", "sheet_number"),
                          ("sheet_name", "sheet_name"),
                          ("placed_rules", "sheet_views")):
        if key in changes:
            s["rules"][rule_set].update(changes.pop(key))
    s.update(changes)
    return s


def test_duplicate_without_rules_clashes_with_original():
    items = [view(1, u"Level 1")]
    rows = plan.build(items, settings(), existing(items))
    assert rows[0]["status"] == "conflict"
    assert not plan.summary(rows)["runnable"]


def test_suffix_makes_duplicate_runnable():
    items = [view(1, u"Level 1"), view(2, u"Level 2")]
    rows = plan.build(items, settings(views={"suffix": u" - B"}),
                      existing(items))
    assert [r["new"] for r in rows] == [u"Level 1 - B", u"Level 2 - B"]
    assert all(r["status"] == "ok" for r in rows)
    assert plan.summary(rows)["runnable"]


def test_clash_with_other_existing_view():
    items = [view(1, u"Level 1")]
    rows = plan.build(items, settings(views={"suffix": u" B"}),
                      existing(items, [("FloorPlan", u"level 1 b")]))
    assert rows[0]["status"] == "conflict"


def test_same_name_in_other_view_type_is_fine():
    items = [view(1, u"Level 1")]
    rows = plan.build(items, settings(views={"suffix": u" B"}),
                      existing(items, [("CeilingPlan", u"Level 1 B")]))
    assert rows[0]["status"] == "ok"


def test_two_rows_with_same_new_name_both_conflict():
    items = [view(1, u"A"), view(2, u"B")]
    rows = plan.build(items, settings(views={"full": True,
                                             "pattern": u"Same"}),
                      existing(items))
    assert [r["status"] for r in rows] == ["conflict", "conflict"]


def test_fix_appends_numbers():
    items = [view(1, u"A"), view(2, u"B")]
    rows = plan.build(items, settings(views={"full": True,
                                             "pattern": u"A"}),
                      existing(items), fix=True)
    assert [r["new"] for r in rows] == [u"A (2)", u"A (3)"]
    assert plan.summary(rows)["runnable"]


def test_copies_use_counter_per_copy():
    items = [view(1, u"Plan"), view(2, u"RCP")]
    rows = plan.build(items, settings(copies=3, views={"suffix": u" {#}"}),
                      existing(items))
    assert [r["new"] for r in rows] == [
        u"Plan 1", u"Plan 2", u"Plan 3", u"RCP 1", u"RCP 2", u"RCP 3"]
    assert len(set(r["key"] for r in rows)) == 6


def test_single_copy_counter_counts_down_the_list():
    items = [view(1, u"Plan"), view(2, u"RCP")]
    s = settings(views={"suffix": u" {#}"})
    s["counter"] = {"start": 10, "step": 10, "pad": 3}
    rows = plan.build(items, s, existing(items))
    assert [r["new"] for r in rows] == [u"Plan 010", u"RCP 020"]


def test_invalid_characters():
    items = [view(1, u"Plan")]
    rows = plan.build(items, settings(views={"suffix": u" A:B?"}),
                      existing(items))
    assert rows[0]["status"] == "invalid"
    assert u": ?" in rows[0]["message"]


def test_empty_name_is_invalid():
    items = [view(1, u"Plan")]
    rows = plan.build(items, settings(views={"full": True, "pattern": u""}),
                      existing(items))
    assert rows[0]["status"] == "invalid"


def test_option_not_allowed_is_skipped_not_blocking():
    items = [view(1, u"Drafting", group="DraftingView",
                  allowed=("duplicate", "detailing")),
             view(2, u"Plan")]
    rows = plan.build(items, settings(view_option="dependent",
                                      views={"suffix": u" B"}),
                      existing(items))
    assert [r["status"] for r in rows] == ["skipped", "ok"]
    assert plan.summary(rows)["runnable"]


def test_row_override():
    items = [view(1, u"Plan")]
    rows = plan.build(items, settings(views={"suffix": u" B"}),
                      existing(items), overrides={u"1:1": "dependent"})
    assert rows[0]["option_key"] == "dependent"
    assert rows[0]["option"] == u"As Dependent"


def test_rename_only_unchanged_and_owned():
    items = [view(1, u"Plan"), view(2, u"RCP", owned=u"bob")]
    rows = plan.build(items, settings(mode="rename"), existing(items))
    assert rows[0]["status"] == "unchanged"
    assert rows[1]["status"] == "owned"
    assert not plan.summary(rows)["runnable"]


def test_rename_only_frees_old_names_for_swaps():
    items = [view(1, u"A"), view(2, u"B")]
    s = settings(mode="rename", views={"find": u"A", "replace": u"B"})
    # A -> B is fine because B is being renamed too ... but B stays B.
    rows = plan.build(items, s, existing(items))
    assert rows[0]["status"] == "conflict"   # B keeps its name
    s = settings(mode="rename", views={"full": True, "pattern": u"{name}2"})
    rows = plan.build(items, s, existing(items))
    assert all(r["status"] == "ok" for r in rows)


def test_rename_only_ignores_copies():
    items = [view(1, u"A")]
    rows = plan.build(items, settings(mode="rename", copies=4,
                                      views={"suffix": u"x"}),
                      existing(items))
    assert len(rows) == 1


def test_swap_needed():
    items = [view(1, u"A"), view(2, u"B")]
    s = settings(mode="rename", views={"full": True, "pattern": u"{param:n}"})
    items[0]["params"] = {"n": u"B"}
    items[1]["params"] = {"n": u"A"}
    rows = plan.build(items, s, existing(items))
    assert all(r["status"] == "ok" for r in rows)
    assert plan.swap_needed(rows, items)


def test_params_callable():
    items = [view(1, u"A", params=lambda n: u"X" if n == u"P" else None)]
    rows = plan.build(items, settings(views={"full": True,
                                             "pattern": u"{param:P}"}),
                      existing(items))
    assert rows[0]["new"] == u"X"


# ----- sheets ----------------------------------------------------------------

def test_sheet_duplicate_gets_unique_number():
    items = [sheet(10, u"A101", u"Plans")]
    rows = plan.build(items, settings(), existing(items, extra_numbers=[
        u"A101a"]))
    assert rows[0]["new_number"] == u"A101b"
    assert rows[0]["new"] == u"A101b - Plans"
    assert rows[0]["status"] == "ok"


def test_sheet_number_modes_and_copies():
    items = [sheet(10, u"A101", u"Plans")]
    rows = plan.build(items, settings(copies=2, number_mode="next"),
                      existing(items))
    assert [r["new_number"] for r in rows] == [u"A102", u"A103"]


def test_sheet_number_rules_then_unique():
    items = [sheet(10, u"A101", u"Plans")]
    rows = plan.build(items, settings(sheet_number={"prefix": u"X"}),
                      existing(items))
    assert rows[0]["new_number"] == u"XA101"


def test_sheet_name_rules():
    items = [sheet(10, u"A101", u"Plans")]
    rows = plan.build(items, settings(sheet_name={"suffix": u" - Opt B"}),
                      existing(items))
    assert rows[0]["new_name"] == u"Plans - Opt B"
    assert rows[0]["option"] == u"With Detailing"


def test_empty_sheet_option_label():
    items = [sheet(10, u"A101", u"Plans")]
    rows = plan.build(items, settings(sheet_detailing=False),
                      existing(items))
    assert rows[0]["option"] == u"Empty sheet"


def test_placed_views_get_child_rows_with_sheet_suffix():
    placed = [view(5, u"Level 1"), view(6, u"Detail", group="DraftingView",
                                        allowed=("duplicate", "detailing"))]
    items = [sheet(10, u"A101", u"Plans", placed)]
    rows = plan.build(items, settings(sheet_views="dependent",
                                      sheet_name={"suffix": u" - B"}),
                      existing(items))
    assert [r["new"] for r in rows] == [u"A101a - Plans - B",
                                        u"Level 1 - B", u"Detail"]
    assert rows[1]["parent"] == rows[0]["key"]
    assert rows[1]["status"] == "ok"
    assert rows[2]["status"] == "skipped"
    assert plan.summary(rows)["runnable"]


def test_placed_views_custom_rules_see_new_sheet_tokens():
    items = [sheet(10, u"A101", u"Plans", [view(5, u"Level 1")])]
    s = settings(sheet_views="duplicate", sheet_views_same=False,
                 placed_rules={"suffix": u" ({number})"})
    rows = plan.build(items, s, existing(items))
    assert rows[1]["new"] == u"Level 1 (A101a)"


def test_placed_view_without_suffix_clashes():
    items = [sheet(10, u"A101", u"Plans", [view(5, u"Level 1")])]
    rows = plan.build(items, settings(sheet_views="duplicate"),
                      existing(items))
    assert rows[1]["status"] == "conflict"


def test_views_on_sheet_force_sheet_detailing():
    s = settings(sheet_views="duplicate", sheet_detailing=False)
    assert plan.effective_sheet_detailing(s)


def test_sheet_rename_only_keeps_own_number():
    items = [sheet(10, u"A101", u"Plans")]
    rows = plan.build(items, settings(mode="rename",
                                      sheet_name={"suffix": u" B"}),
                      existing(items))
    assert rows[0]["new_number"] == u"A101"
    assert rows[0]["new_name"] == u"Plans B"
    assert rows[0]["status"] == "ok"


def test_sheet_rename_only_unchanged():
    items = [sheet(10, u"A101", u"Plans")]
    rows = plan.build(items, settings(mode="rename"), existing(items))
    assert rows[0]["status"] == "unchanged"


def test_sheet_rename_number_into_taken_one_is_made_unique():
    items = [sheet(10, u"A101", u"Plans")]
    rows = plan.build(items, settings(mode="rename", sheet_number={
        "full": True, "pattern": u"A102"}), existing(items, extra_numbers=[
            u"A102"]))
    assert rows[0]["new_number"] == u"A102a"


def test_sheet_invalid_number():
    items = [sheet(10, u"A101", u"Plans")]
    rows = plan.build(items, settings(sheet_number={"suffix": u":"}),
                      existing(items))
    assert rows[0]["status"] == "invalid"


def test_summary_counts():
    items = [view(1, u"A"), view(2, u"B", owned=u"x")]
    rows = plan.build(items, settings(mode="rename",
                                      views={"suffix": u"1"}),
                      existing(items))
    counts = plan.summary(rows)
    assert counts["ok"] == 1 and counts["owned"] == 1
    assert counts["runnable"]


# ----- counter styles, groups, typed names --------------------------------------

def test_letter_counter_across_copies():
    items = [view(1, u"Plan")]
    s = settings(copies=3, views={"prefix": u"OPT {#} "})
    s["counter"]["style"] = "upper"
    rows = plan.build(items, s, existing(items))
    assert [r["new"] for r in rows] == [u"OPT A Plan", u"OPT B Plan",
                                        u"OPT C Plan"]


def test_list_counter_too_short_is_invalid_only_where_used():
    items = [view(1, u"Plan")]
    s = settings(copies=3, views={"suffix": u" {#}"})
    s["counter"].update(style="list", list=u"Existing, New")
    rows = plan.build(items, s, existing(items))
    assert [r["status"] for r in rows] == ["ok", "ok", "invalid"]
    assert u"has 2 values" in rows[2]["message"]
    # Not using {#}: the short list doesn't matter.
    s["rules"]["views"]["suffix"] = u" x"
    rows = plan.build(items, s, existing(items), fix=True)
    assert all(r["status"] == "ok" for r in rows)


def group(**rule_changes):
    g = {"name": u"G", "rules": S.defaults()["rules"],
         "sheet_views_same": True}
    for rule_set, changes in rule_changes.items():
        g["rules"][rule_set].update(changes)
    return g


def test_rows_assigned_to_group_use_its_rules():
    items = [view(1, u"Plan")]
    s = settings(copies=3, views={"prefix": u"OPT A "})
    groups = [group(views={"prefix": u"OPT B "}),
              group(views={"prefix": u"OPT C "})]
    rows = plan.build(items, s, existing(items), groups=groups,
                      assign={u"1:2": 1, u"1:3": 2})
    assert [r["new"] for r in rows] == [u"OPT A Plan", u"OPT B Plan",
                                        u"OPT C Plan"]
    assert [r["rule_group"] for r in rows] == [0, 1, 2]
    assert plan.summary(rows)["runnable"]


def test_unknown_group_number_falls_back_to_main():
    items = [view(1, u"Plan")]
    rows = plan.build(items, settings(views={"suffix": u" B"}),
                      existing(items), assign={u"1:1": 7})
    assert rows[0]["new"] == u"Plan B" and rows[0]["rule_group"] == 0


def test_sheet_group_and_children_follow_parent():
    items = [sheet(10, u"A101", u"Plans", [view(5, u"Level 1")])]
    s = settings(copies=2, sheet_views="duplicate",
                 sheet_name={"suffix": u" - A"})
    groups = [group(sheet_name={"suffix": u" - B"})]
    rows = plan.build(items, s, existing(items), groups=groups,
                      assign={u"10:2": 1})
    assert [r["new"] for r in rows] == [
        u"A101a - Plans - A", u"Level 1 - A",
        u"A101b - Plans - B", u"Level 1 - B"]
    assert rows[3]["rule_group"] == 1


def test_child_can_have_its_own_group():
    items = [sheet(10, u"A101", u"Plans", [view(5, u"Level 1")])]
    s = settings(sheet_views="duplicate", sheet_name={"suffix": u" - A"})
    g = group()
    g["sheet_views_same"] = False
    g["rules"]["sheet_views"]["suffix"] = u" (enlarged)"
    rows = plan.build(items, s, existing(items), groups=[g],
                      assign={u"10:1:v5": 1})
    assert rows[1]["new"] == u"Level 1 (enlarged)"


def test_typed_name_replaces_rules_and_is_checked():
    items = [view(1, u"Plan"), view(2, u"RCP")]
    s = settings(views={"suffix": u" B"})
    rows = plan.build(items, s, existing(items), manual={u"2:1": u"Special"})
    assert rows[1]["new"] == u"Special"
    assert rows[1]["manual"] and rows[1]["rule_name"] == u"RCP B"
    assert rows[1]["status"] == "ok"
    rows = plan.build(items, s, existing(items), manual={u"2:1": u"Plan B"})
    assert rows[1]["status"] == "conflict"
    rows = plan.build(items, s, existing(items), manual={u"2:1": u"A:B"})
    assert rows[1]["status"] == "invalid"


def test_typed_name_hides_rule_errors():
    items = [view(1, u"Plan")]
    s = settings(views={"full": True, "pattern": u"{nope}"})
    rows = plan.build(items, s, existing(items), manual={u"1:1": u"Fine"})
    assert rows[0]["status"] == "ok"


def test_typed_name_on_copied_view():
    items = [sheet(10, u"A101", u"Plans", [view(5, u"Level 1")])]
    s = settings(sheet_views="duplicate", sheet_name={"suffix": u" - A"})
    rows = plan.build(items, s, existing(items),
                      manual={u"10:1:v5": u"Level 1 Enlarged"})
    assert rows[1]["new"] == u"Level 1 Enlarged"


def test_step_copies_up_and_down():
    assert plan.step_copies(u"1", 1) == 2
    assert plan.step_copies(u" 3 ", -1) == 2


def test_step_copies_stays_in_range():
    assert plan.step_copies(u"1", -1) == 1
    assert plan.step_copies(u"0", -1) == 1
    assert plan.step_copies(plan.MAX_COPIES, 1) == plan.MAX_COPIES
    assert plan.step_copies(u"99", -1) == plan.MAX_COPIES


def test_step_copies_bad_text_resets_to_one():
    assert plan.step_copies(u"", 1) == 1
    assert plan.step_copies(u"abc", -1) == 1
