from schedule_master import clipboard, values as V


# ----- values ---------------------------------------------------------------

def test_parse_integer_accepts_separators_and_whole_floats():
    assert V.parse_integer(u"1,200").raw == 1200
    assert V.parse_integer(u" +7 ").raw == 7
    assert V.parse_integer(u"3.0").raw == 3


def test_parse_integer_rejects_fractions_blank_and_overflow():
    assert not V.parse_integer(u"3.5").ok
    assert not V.parse_integer(u"").ok
    assert not V.parse_integer(u"abc").ok
    assert not V.parse_integer(str(2 ** 31)).ok


def test_parse_yesno_variants():
    for text in (u"Yes", u"y", u"TRUE", u"1", u"x"):
        assert V.parse_yesno(text).raw == 1
    for text in (u"No", u"n", u"false", u"0"):
        assert V.parse_yesno(text).raw == 0
    assert not V.parse_yesno(u"").ok
    assert not V.parse_yesno(u"maybe").ok
    assert V.parse_yesno(u"y").text == u"Yes"


def test_parse_local_defers_doubles_and_rejects_blank_doubles():
    assert V.parse_local(V.KIND_DOUBLE, u"3' 6\"") is None
    assert not V.parse_local(V.KIND_DOUBLE, u"  ").ok
    assert V.parse_local(V.KIND_STRING, u"").raw == u""
    assert not V.parse_local(V.KIND_NONE, u"x").ok


def test_values_equal_tolerance_and_string_blanks():
    assert V.values_equal(V.KIND_DOUBLE, 3.5, 3.5 + 1e-12)
    assert not V.values_equal(V.KIND_DOUBLE, 3.5, 3.5001)
    assert V.values_equal(V.KIND_DOUBLE, None, None)
    assert not V.values_equal(V.KIND_DOUBLE, None, 0.0)
    assert V.values_equal(V.KIND_STRING, None, u"")


def test_big_change():
    assert V.big_change(3.5, 42.0)
    assert V.big_change(42.0, 3.5)
    assert not V.big_change(3.5, 4.0)
    assert not V.big_change(0.0, 4.0)


# ----- clipboard ------------------------------------------------------------

def test_parse_excel_block_with_trailing_crlf():
    assert clipboard.parse_tsv(u"a\tb\r\nc\td\r\n") == [[u"a", u"b"],
                                                       [u"c", u"d"]]


def test_parse_blank_cells_and_ragged_rows_are_padded():
    assert clipboard.parse_tsv(u"a\t\tc\r\nd\r\n") == [[u"a", u"", u"c"],
                                                      [u"d", u"", u""]]


def test_parse_quoted_cells_with_tabs_newlines_and_quotes():
    text = u'"x\ty"\t"line1\nline2"\t"say ""hi"""\r\n'
    assert clipboard.parse_tsv(text) == [[u"x\ty", u"line1\nline2",
                                          u'say "hi"']]


def test_parse_single_value_and_empty():
    assert clipboard.parse_tsv(u"42\r\n") == [[u"42"]]
    assert clipboard.parse_tsv(u"") == [[u""]]
    assert clipboard.parse_tsv(None) == []


def test_parse_inch_marks_are_not_quotes():
    assert clipboard.parse_tsv(u"3' 6\"\t4'\r\n") == [[u"3' 6\"", u"4'"]]


def test_format_round_trips():
    rows = [[u"a", u"tab\there"], [u'q"uote', u"3' 6\""]]
    assert clipboard.parse_tsv(clipboard.format_tsv(rows)) == rows
    assert clipboard.format_tsv([[u"a", u"b"]]) == u"a\tb\r\n"
