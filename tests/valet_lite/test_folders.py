"""Folder exclusion rules and the pruning walk."""
from valet_folders import (
    FolderFilter, format_excluded, lib_key, norm_rel, parse_excluded,
    split_rules, walk,
)


def test_split_rules_trims_lowercases_and_dedupes():
    assert split_rules(u" Archive, _old;Superseded\n archive ,") == [
        u"archive", u"_old", u"superseded"]
    assert split_rules(u"") == [] and split_rules(None) == []


def test_norm_rel_and_lib_key():
    assert norm_rel(u"Doors/Archive\\") == u"doors\\archive"
    assert norm_rel(u".") == u""
    assert lib_key(u"O:/Families/") == u"o:\\families"


def test_excluded_round_trip():
    raw = format_excluded({u"O:\\Fam": {u"Doors\\Archive", u"Old"},
                           u"P:\\Lib\\": {u"x"}})
    assert raw == u"o:\\fam>doors\\archive|o:\\fam>old|p:\\lib>x"
    assert parse_excluded(raw) == {u"o:\\fam": {u"doors\\archive", u"old"},
                                   u"p:\\lib": {u"x"}}


def test_parse_excluded_ignores_junk():
    assert parse_excluded(u"nonsense||o:\\a>|>b|o:\\a>B") == {
        u"o:\\a": {u"b"}}


def test_ticked_off_folder_skips_itself_and_hides_contents():
    f = FolderFilter(excluded=[u"Doors\\Archive"])
    assert f.skips_dir(u"doors\\archive")
    assert not f.skips_dir(u"Doors")
    assert f.hides(u"Doors\\Archive\\2019")
    assert not f.hides(u"Doors\\Archived")   # whole names only


def test_named_rule_matches_whole_names_at_any_depth():
    f = FolderFilter(named=[u"archive"])
    assert f.skips_dir(u"Doors\\ARCHIVE")
    assert not f.skips_dir(u"Doors\\Archive 2019")
    assert f.rule_for(u"Archive") == u"named 'archive'"


def test_containing_rule_matches_part_of_a_name():
    f = FolderFilter(containing=[u"old"])
    assert f.skips_dir(u"Doors\\_old")
    assert f.skips_dir(u"Old Families")
    assert f.hides(u"Old Families\\Doors")
    assert f.rule_for(u"Doors") is None


def test_library_root_is_never_skipped():
    f = FolderFilter(excluded=[u""], named=[u""], containing=[u""])
    assert f.is_empty()
    assert not f.hides(u"")
    assert not f.skips_dir(u"")


TREE = {
    u"R": [u"Doors", u"Archive", u"Windows"],
    u"R\\Doors": [u"_old", u"Interior"],
    u"R\\Doors\\_old": [u"Deep"],
    u"R\\Doors\\Interior": [],
    u"R\\Archive": [u"Should not open"],
    u"R\\Windows": [],
}


def lister(opened):
    def list_subdirs(path):
        opened.append(path)
        return [(path + u"\\" + name, name) for name in TREE.get(path, [])]
    return list_subdirs


def test_walk_prunes_skipped_folders_without_opening_them():
    opened = []
    f = FolderFilter(named=[u"archive"], containing=[u"old"])
    found = [rel for _, rel in walk(u"R", lister(opened), f)]
    assert found == [u"", u"Doors", u"Doors\\Interior", u"Windows"]
    assert u"R\\Archive" not in opened
    assert u"R\\Doors\\_old" not in opened


def test_walk_with_no_rules_visits_everything():
    found = [rel for _, rel in walk(u"R", lister([]), FolderFilter())]
    assert len(found) == 8   # root plus 7 folders


def test_walk_skips_folders_it_cannot_list():
    def broken(path):
        if path == u"R\\Doors":
            raise IOError("access denied")
        return [(path + u"\\" + n, n) for n in TREE.get(path, [])]
    found = [rel for _, rel in walk(u"R", broken, FolderFilter())]
    assert u"Doors" in found and u"Doors\\Interior" not in found


def test_strict_walk_raises_so_a_scan_stops():
    def broken(path):
        raise IOError("network name no longer available")
    import pytest
    with pytest.raises(IOError):
        list(walk(u"R", broken, FolderFilter(), strict=True))
