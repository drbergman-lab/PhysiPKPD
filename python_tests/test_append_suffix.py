import os

from helpers_for_get_and_add import append_suffix


def test_returns_unchanged_when_nothing_exists(tmp_path):
    target = str(tmp_path / "myfile")
    assert append_suffix(target) == target


def test_returns_unchanged_with_extension_when_nothing_exists(tmp_path):
    target = str(tmp_path / "myfile")
    assert append_suffix(target, ".zip") == f"{target}.zip"


def test_appends_1_when_base_exists(tmp_path):
    target = str(tmp_path / "myfile")
    open(target, "w").close()
    assert append_suffix(target) == f"{target}1"


def test_appends_incrementing_suffix_until_free(tmp_path):
    target = str(tmp_path / "myfile")
    open(target, "w").close()
    open(f"{target}1", "w").close()
    open(f"{target}2", "w").close()
    assert append_suffix(target) == f"{target}3"


def test_respects_extension_when_checking_existence(tmp_path):
    target = str(tmp_path / "myfile")
    # A directory with no extension exists, but that shouldn't collide with
    # the suffixed *.zip candidate since existence is checked with the ext.
    os.mkdir(f"{target}1")
    assert append_suffix(target, ".zip") == f"{target}.zip"


def test_works_for_directories_too(tmp_path):
    target = str(tmp_path / "mydir")
    os.mkdir(target)
    assert append_suffix(target) == f"{target}1"
