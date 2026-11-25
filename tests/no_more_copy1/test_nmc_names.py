# -*- coding: utf-8 -*-
from flylow_nomorecopy import names

EXISTING = {
    "names": {u"FloorPlan": set([u"Level 1", u"Level 1 Copy 1", u"Level 2",
                                 u"Level 2 Copy 1", u"Level 1 - Opt A"]),
              u"CeilingPlan": set([u"Level 1 RCP"]),
              u"Schedule": set([u"Doors"])},
    "numbers": set([u"A101", u"A101-1", u"A102"]),
}


def view_form(name=u"Level 1 Copy 1", group=u"FloorPlan"):
    return names.RenameForm("view", {"id": 1, "name": name,
                                     "group": group}, EXISTING)


def sheet_form(views=True):
    placed = [{"id": 11, "name": u"Level 1 Copy 1", "group": u"FloorPlan"},
              {"id": 12, "name": u"Level 2 Copy 1", "group": u"FloorPlan"}]
    return names.RenameForm(
        "sheet", {"id": 9, "name": u"Plans", "number": u"A101-1"},
        EXISTING, placed if views else ())


# ----- views --------------------------------------------------------------

def test_view_starts_with_revits_name_and_is_ok():
    form = view_form()
    assert form.name == u"Level 1 Copy 1"
    assert form.ok()
    assert not form.has_changes()


def test_view_rename():
    form = view_form()
    form.set_name(u"Level 1 - Furniture")
    assert form.ok()
    assert form.changes() == {"name": u"Level 1 - Furniture",
                              "number": None, "views": []}


def test_view_name_clash_is_per_view_type_and_ignores_capitals():
    form = view_form()
    form.set_name(u"level 2")
    assert form.errors() == {"name": u"Another floor plan already has "
                                     u"this name."}
    form.set_name(u"Level 1 RCP")    # a ceiling plan may share it
    assert form.ok()


def test_view_forbidden_and_empty():
    form = view_form()
    form.set_name(u"A: B")
    assert u"can't contain :" in form.errors()["name"]
    form.set_name(u"")
    assert form.errors()["name"] == u"The name is empty"


def test_schedule_label():
    form = view_form(u"Doors Copy 1", u"Schedule")
    form.set_name(u"Doors")
    assert form.errors()["name"] == u"Another schedule already has " \
                                    u"this name."


def test_group_labels():
    assert names.group_label(u"FloorPlan") == u"floor plan"
    assert names.group_label(u"ThreeD") == u"3D view"
    assert names.group_label(u"EngineeringPlan") == u"structural plan"
    assert names.group_label(None) == u"view"


# ----- suffix ---------------------------------------------------------------

def test_derive_suffix():
    assert names.derive_suffix(u"Plans", u"Plans - Option B") \
        == u" - Option B"
    assert names.derive_suffix(u"Plans", u"plans B") == u" B"
    assert names.derive_suffix(u"Plans", u"Plans Copy 1") == u""
    assert names.derive_suffix(u"Plans", u"Something else") == u""
    assert names.derive_suffix(u"", u"Anything") == u""


def test_view_name_from_suffix():
    assert names.view_name(u"Level 1 Copy 1", u" - Opt B") \
        == u"Level 1 - Opt B"
    assert names.view_name(u"Level 1 Copy 1", u"") == u"Level 1 Copy 1"


# ----- sheets ---------------------------------------------------------------

def test_sheet_defaults_keep_revits_names():
    form = sheet_form()
    assert form.suffix == u""
    assert [v["name"] for v in form.views] == [u"Level 1 Copy 1",
                                               u"Level 2 Copy 1"]
    assert form.ok()
    assert not form.has_changes()


def test_sheet_name_suffix_flows_to_views():
    form = sheet_form()
    form.set_name(u"Plans - Option B")
    assert form.suffix == u" - Option B"
    assert [v["name"] for v in form.views] == [u"Level 1 - Option B",
                                               u"Level 2 - Option B"]
    assert form.ok()
    assert form.changes() == {
        "name": u"Plans - Option B", "number": None,
        "views": [(11, u"Level 1 - Option B"), (12, u"Level 2 - Option B")]}


def test_typed_suffix_sticks_until_it_matches_again():
    form = sheet_form()
    form.set_suffix(u" - Furniture")
    form.set_name(u"Plans - Option B")
    assert form.suffix == u" - Furniture"
    assert form.views[0]["name"] == u"Level 1 - Furniture"
    form.set_suffix(u" - Option B")      # back in step with the name
    assert not form.suffix_typed
    form.set_name(u"Plans - Option C")
    assert form.views[0]["name"] == u"Level 1 - Option C"


def test_typed_view_name_sticks():
    form = sheet_form()
    form.set_view_name(11, u"Level 1 - Special")
    form.set_name(u"Plans - Option B")
    assert form.views[0]["name"] == u"Level 1 - Special"
    assert form.views[1]["name"] == u"Level 2 - Option B"
    form.set_view_name(11, u"Level 1 - Option B")   # same as suggested
    assert not form.views[0]["typed"]


def test_view_on_sheet_clashes():
    form = sheet_form()
    form.set_suffix(u" - Opt A")
    errors = form.errors()
    assert errors == {("view", 11): u"Another floor plan already has "
                                    u"this name."}
    form.set_view_name(12, u"Level 1 - Opt Z")
    form.set_view_name(11, u"Level 1 - Opt Z")
    assert form.errors()[("view", 11)] == \
        u"Two views on this sheet would get this name."


def test_sheet_number_checks():
    form = sheet_form(views=False)
    form.set_number(u"a102")
    assert form.errors() == {"number": u"Another sheet already has "
                                       u"this number."}
    form.set_number(u"A103")
    assert form.ok()
    form.set_number(u"")
    assert form.errors()["number"] == u"The sheet number is empty"
    form.set_number(u"A101-1")           # its own number is fine
    assert form.ok()


def test_sheet_names_may_repeat():
    form = sheet_form(views=False)
    form.set_name(u"Plans")
    assert form.ok()


def test_sheet_changes_number_only():
    form = sheet_form(views=False)
    form.set_number(u"A103")
    assert form.changes() == {"name": None, "number": u"A103", "views": []}
