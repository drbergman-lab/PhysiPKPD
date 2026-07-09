import argparse
import os

from conftest import make_zip_bytes

import helpers_for_get_and_add as helpers


def make_args(pkpd_tag=None, pkpd_branch=None):
    return argparse.Namespace(pkpd_tag=pkpd_tag, pkpd_branch=pkpd_branch)


def fake_pkpd_zip_bytes():
    return make_zip_bytes(
        "drbergman-lab-PhysiPKPD-abc123",
        {
            "addons/PhysiPKPD/src/PhysiPKPD.h": "// header\n",
            "addons/PhysiPKPD/Makefile-PhysiPKPD-Samples.txt": "# samples\n",
            "addons/PhysiPKPD/Makefile-PhysiPKPD-Objects.txt": "# objects\n",
            "sample_projects_physipkpd/template_pkpd/main.cpp": "// sample\n",
            "LICENSE": "MIT\n",
            "README.md": "# PhysiPKPD\n",
        },
    )


def test_downloads_latest_by_default(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    target_dir = "myproject"
    os.mkdir(target_dir)

    request_router.add_json(
        f"https://api.github.com/repos/{helpers.REPO}/releases/latest",
        {"zipball_url": "https://example.com/pkpd-latest.zip"},
    )
    request_router.add_content("https://example.com/pkpd-latest.zip", fake_pkpd_zip_bytes())

    helpers.get_pkpd(make_args(), target_dir)

    assert os.path.isdir(os.path.join(target_dir, "addons", "PhysiPKPD"))
    assert os.path.isfile(os.path.join(target_dir, "addons", "PhysiPKPD", "LICENSE"))
    assert os.path.isfile(os.path.join(target_dir, "addons", "PhysiPKPD", "README.md"))
    assert os.path.isdir(os.path.join(target_dir, "sample_projects_physipkpd", "template_pkpd"))


def test_uses_tag_url_when_tag_given(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    target_dir = "myproject"
    os.mkdir(target_dir)

    request_router.add_json(
        f"https://api.github.com/repos/{helpers.REPO}/tags",
        [
            {"name": "v0.9.0", "zipball_url": "https://example.com/wrong.zip"},
            {"name": "v1.2.3", "zipball_url": "https://example.com/pkpd-tag.zip"},
        ],
    )
    request_router.add_content("https://example.com/pkpd-tag.zip", fake_pkpd_zip_bytes())

    helpers.get_pkpd(make_args(pkpd_tag="1.2.3"), target_dir)

    assert os.path.isdir(os.path.join(target_dir, "addons", "PhysiPKPD"))


def test_uses_branch_url_directly_without_network_lookup(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    target_dir = "myproject"
    os.mkdir(target_dir)

    branch_url = f"https://github.com/{helpers.REPO}/archive/refs/heads/some-branch.zip"
    request_router.add_content(branch_url, fake_pkpd_zip_bytes())

    helpers.get_pkpd(make_args(pkpd_branch="some-branch"), target_dir)

    assert os.path.isdir(os.path.join(target_dir, "addons", "PhysiPKPD"))
    assert request_router.calls == [branch_url]


def test_skips_download_if_already_present(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    target_dir = "myproject"
    os.makedirs(os.path.join(target_dir, "addons", "PhysiPKPD"))

    # No routes registered -- any HTTP call would raise.
    helpers.get_pkpd(make_args(), target_dir)

    assert request_router.calls == []


def test_creates_addons_dir_if_missing(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    target_dir = "myproject"
    os.mkdir(target_dir)
    assert not os.path.exists(os.path.join(target_dir, "addons"))

    request_router.add_json(
        f"https://api.github.com/repos/{helpers.REPO}/releases/latest",
        {"zipball_url": "https://example.com/pkpd-latest.zip"},
    )
    request_router.add_content("https://example.com/pkpd-latest.zip", fake_pkpd_zip_bytes())

    helpers.get_pkpd(make_args(), target_dir)

    assert os.path.isdir(os.path.join(target_dir, "addons", "PhysiPKPD"))
