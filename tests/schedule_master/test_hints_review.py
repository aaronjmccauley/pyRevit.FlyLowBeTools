"""Status-bar hints and review wording."""
from schedule_master import hints
from schedule_master.review_text import cascade_text


def test_hint_context_follows_selection():
    assert hints.context(True, True, True, False) == "editing"
    assert hints.context(False, False, False, False) == "none"
    assert hints.context(False, True, False, False) == "cells"
    assert hints.context(False, True, True, False) == "rows"
    assert hints.context(False, True, True, True) == "deleted"


def test_every_context_has_a_hint():
    for name in ("none", "cells", "rows", "deleted", "editing"):
        assert hints.hint(name)
    assert u"Del delete rows" in hints.hint("rows")
    assert u"Del clear" in hints.hint("cells")


def test_shortcut_list_mentions_delete_rows():
    text = hints.shortcut_text()
    assert u"Del on whole rows" in text
    assert len(text.splitlines()) == len(hints.SHORTCUTS)


def test_cascade_text_empty_when_nothing_else_goes():
    assert cascade_text({}) == u""
    assert cascade_text(None) == u""


def test_cascade_text_sorted_by_count_and_capped():
    text = cascade_text({u"Door Tags": 4, u"Windows": 2, u"A": 1, u"B": 1,
                         u"C": 1, u"D": 1})
    assert text.startswith(u"Revit also deletes 10 other elements")
    assert text.index(u"4 Door Tags") < text.index(u"2 Windows")
    assert u"..." in text


def test_cascade_text_singular():
    assert u"1 other element " in cascade_text({u"Door Tags": 1})
