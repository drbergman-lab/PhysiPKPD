import argparse

import pytest

from helpers_for_get_and_add import common_flags


def build_parser():
    parser = argparse.ArgumentParser()
    common_flags(parser)
    return parser


def test_defaults():
    args = build_parser().parse_args([])
    assert args.pkpd_tag is None
    assert args.pkpd_branch is None
    assert args.studio is False


def test_pkpd_tag_flag():
    args = build_parser().parse_args(["-pt", "1.2.3"])
    assert args.pkpd_tag == "1.2.3"
    assert args.pkpd_branch is None


def test_pkpd_branch_flag():
    args = build_parser().parse_args(["--pkpd_branch", "some-branch"])
    assert args.pkpd_branch == "some-branch"
    assert args.pkpd_tag is None


def test_studio_flag():
    args = build_parser().parse_args(["--studio"])
    assert args.studio is True


def test_pkpd_tag_and_branch_are_mutually_exclusive():
    with pytest.raises(SystemExit) as excinfo:
        build_parser().parse_args(["-pt", "1.2.3", "-pb", "some-branch"])
    assert excinfo.value.code == 2
