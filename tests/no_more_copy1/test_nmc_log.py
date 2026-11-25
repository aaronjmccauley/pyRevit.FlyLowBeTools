# -*- coding: utf-8 -*-
import io
import os

from flylow_nomorecopy import log


class Fake(object):
    def __init__(self):
        self.lines = []

    def debug(self, text):
        self.lines.append(("debug", text))

    def info(self, text):
        self.lines.append(("info", text))


def _read(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def test_writes_lines_and_makes_the_folder(tmp_path):
    path = str(tmp_path / "pyRevit" / "NoMoreCopy1.log")
    f = log.FileLog(path)
    f.write("INFO", u"NoMoreCopy1 1.1.2 starting")
    f.write("DEBUG", u"anchor=(10, 20) café")
    text = _read(path)
    assert u"INFO NoMoreCopy1 1.1.2 starting" in text
    assert u"DEBUG anchor=(10, 20) café" in text
    assert text.count(u"\n") == 2


def test_rolls_over_when_big(tmp_path):
    path = str(tmp_path / "NoMoreCopy1.log")
    f = log.FileLog(path, max_bytes=100)
    for i in range(20):
        f.write("DEBUG", u"line {0} with some padding text".format(i))
    old = str(tmp_path / "NoMoreCopy1.old.log")
    assert os.path.exists(old)
    assert os.path.getsize(path) < 200
    assert u"line 19" in _read(path)


def test_never_raises_on_a_bad_path(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text(u"x")
    log.FileLog(str(blocker / "sub" / "x.log")).write("INFO", u"hi")


def test_tee_writes_file_and_forwards(tmp_path):
    path = str(tmp_path / "NoMoreCopy1.log")
    fake = Fake()
    tee = log.Tee(fake, log.FileLog(path))
    tee.debug(u"one")
    tee.info(u"two")
    tee.error(u"three")             # Fake has no error(): file only
    assert fake.lines == [("debug", u"one"), ("info", u"two")]
    text = _read(path)
    assert u"DEBUG one" in text and u"INFO two" in text \
        and u"ERROR three" in text


def test_tee_without_a_logger(tmp_path):
    path = str(tmp_path / "NoMoreCopy1.log")
    log.Tee(None, log.FileLog(path)).info(u"alone")
    assert u"INFO alone" in _read(path)


def test_default_path_is_under_appdata(monkeypatch):
    monkeypatch.setenv("APPDATA", os.path.join("C:", "Users", "x", "AppData"))
    assert log.default_path().endswith(os.path.join("pyRevit",
                                                    "NoMoreCopy1.log"))
