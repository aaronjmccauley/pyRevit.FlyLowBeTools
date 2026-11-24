# -*- coding: utf-8 -*-
import pytest

from flylow_rename import rules as R


def run(name, lookup=None, counter=u"1", **fields):
    return R.apply(R.make_rules(**fields), name, lookup, counter)


def test_no_rules_keeps_name():
    assert run(u"Level 1") == (u"Level 1", [])


def test_prefix_and_suffix():
    assert run(u"Level 1", prefix=u"X-", suffix=u" - Opt B")[0] == \
        u"X-Level 1 - Opt B"


def test_strip_copy_on_by_default():
    assert run(u"Level 1 Copy 1")[0] == u"Level 1"
    assert run(u"Level 1 copy")[0] == u"Level 1"
    assert run(u"Level 1 Copy 12", suffix=u" B")[0] == u"Level 1 B"


def test_strip_copy_off():
    assert run(u"Level 1 Copy 1", strip_copy=False)[0] == u"Level 1 Copy 1"


def test_strip_copy_only_at_end():
    assert run(u"Copy Room Plan")[0] == u"Copy Room Plan"


def test_find_replace_ignores_case_by_default():
    assert run(u"Level 1 PLAN", find=u"plan", replace=u"RCP")[0] == \
        u"Level 1 RCP"


def test_find_replace_match_case():
    assert run(u"Plan plan", find=u"plan", replace=u"X",
               match_case=True)[0] == u"Plan X"


def test_plain_find_treats_regex_chars_literally():
    assert run(u"A (1).B", find=u"(1).", replace=u"2")[0] == u"A 2B"


def test_plain_replace_keeps_backslashes():
    assert run(u"A-B", find=u"-", replace=u"\\1")[0] == u"A\\1B"


def test_regex_with_groups():
    new, errors = run(u"Level 1 - Plan", find=r"Level (\d+)",
                      replace=r"L0\1", regex=True)
    assert (new, errors) == (u"L01 - Plan", [])


def test_bad_regex_reports_error_and_keeps_name():
    new, errors = run(u"Level 1", find=u"(", regex=True)
    assert new == u"Level 1"
    assert errors and errors[0].startswith(u"Regex")


def test_bad_group_reference_reports_error():
    new, errors = run(u"Level 1", find=u"Level", replace=r"\2", regex=True)
    assert errors and errors[0].startswith(u"Regex")


def test_full_rename_pattern_with_tokens():
    look = {"level": u"L2"}.get
    new, errors = run(u"Old", look, u"03", full=True,
                      pattern=u"{level} - {name} - {#}")
    assert (new, errors) == (u"L2 - Old - 03", [])


def test_full_rename_uses_stripped_name():
    assert run(u"Plan Copy 2", full=True, pattern=u"[{name}]")[0] == \
        u"[Plan]"


def test_tokens_in_prefix_suffix_and_replace():
    look = {"number": u"A101"}.get
    assert run(u"Plan", look, prefix=u"{number} ", suffix=u" {#}")[0] == \
        u"A101 Plan 1"
    assert run(u"Plan X", look, find=u"X", replace=u"{number}")[0] == \
        u"Plan A101"


def test_find_field_is_literal_not_tokens():
    assert run(u"a {name} b", find=u"{name}", replace=u"N")[0] == u"a N b"


def test_param_token():
    look = {"param:Title on Sheet": u"FIRST FLOOR"}.get
    assert run(u"x", look, full=True,
               pattern=u"{param:Title on Sheet}")[0] == u"FIRST FLOOR"


def test_unknown_token_is_reported_and_left_visible():
    new, errors = run(u"x", full=True, pattern=u"{nope} {name}")
    assert new == u"{nope} x"
    assert errors == [u"Unknown token {nope}"]


def test_missing_known_token_is_reported():
    new, errors = run(u"x", lambda key: None, prefix=u"{level} ")
    assert errors == [u"{level} has no value here"]


@pytest.mark.parametrize("case,expected", [
    ("keep", u"HVAC level plan"),
    ("upper", u"HVAC LEVEL PLAN"),
    ("lower", u"hvac level plan"),
    ("title", u"HVAC Level Plan"),
])
def test_case(case, expected):
    assert run(u"HVAC level plan", case=case)[0] == expected


def test_rule_order_replace_before_prefix_then_case():
    # Replace must not see the prefix; case applies to everything.
    new = run(u"plan", prefix=u"plan ", find=u"plan", replace=u"rcp",
              case="upper")[0]
    assert new == u"PLAN RCP"


def test_result_is_trimmed():
    assert run(u"Plan", suffix=u"  ")[0] == u"Plan"


@pytest.mark.parametrize("value,pad,text", [
    (7, 1, u"7"), (7, 3, u"007"), (123, 2, u"123"), (-4, 2, u"-04"),
])
def test_format_counter(value, pad, text):
    assert R.format_counter(value, pad) == text


def test_counter_value():
    assert R.counter_value({"start": 10, "step": 5}, 2) == 20


def test_uses_counter():
    assert R.uses_counter(R.make_rules(suffix=u" {#}"))
    assert not R.uses_counter(R.make_rules(pattern=u"{#}"))
    assert R.uses_counter(R.make_rules(full=True, pattern=u"{#}"))


@pytest.mark.parametrize("n,text", [(1, u"A"), (26, u"Z"), (27, u"AA"),
                                    (28, u"AB"), (702, u"ZZ"),
                                    (703, u"AAA")])
def test_letters(n, text):
    assert R.letters(n) == text


def counter(**kw):
    c = dict(R.DEFAULT_COUNTER)
    c.update(kw)
    return c


def test_counter_text_styles():
    assert R.counter_text(counter(pad=2), 2) == (u"03", None)
    assert R.counter_text(counter(style="upper"), 2) == (u"C", None)
    assert R.counter_text(counter(style="lower", start=26), 1) == \
        (u"aa", None)
    assert R.counter_text(counter(style="list", list=u"Existing, Demo ,New"),
                          1) == (u"Demo", None)


def test_counter_text_errors():
    assert R.counter_text(counter(style="upper", start=0), 0)[1]
    assert R.counter_text(counter(style="list", list=u" , "), 0)[1]
    text, err = R.counter_text(counter(style="list", list=u"A, B"), 2)
    assert text is None and u"2 values" in err


def test_counter_list_parsing():
    assert R.counter_list(u" Existing ,, New, ") == [u"Existing", u"New"]
