import argparse
import os

import pytest
import requests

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


def test_uses_tag_zipball_url_directly_when_tag_given(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    target_dir = "myproject"
    os.mkdir(target_dir)

    # No /tags listing: the zipball URL is built from the tag (with a "v" prefix added).
    tag_url = f"https://api.github.com/repos/{helpers.REPO}/zipball/refs/tags/v1.2.3"
    request_router.add_content(tag_url, fake_pkpd_zip_bytes())

    helpers.get_pkpd(make_args(pkpd_tag="1.2.3"), target_dir)

    assert os.path.isdir(os.path.join(target_dir, "addons", "PhysiPKPD"))
    assert request_router.calls == [tag_url]


def test_missing_tag_exits_nonzero_with_clear_message(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    target_dir = "myproject"
    os.mkdir(target_dir)

    request_router.add_status(f"https://api.github.com/repos/{helpers.REPO}/zipball/refs/tags/v9.9.9", 404)

    with pytest.raises(SystemExit) as excinfo:
        helpers.get_pkpd(make_args(pkpd_tag="9.9.9"), target_dir)

    assert excinfo.value.code not in (0, None)
    assert "v9.9.9" in str(excinfo.value.code)
    # nothing half-downloaded is left behind
    assert not os.path.exists(os.path.join(target_dir, "addons", "PhysiPKPD"))
    assert not any(name.startswith("temp") for name in os.listdir("."))
    assert not any(name.startswith("PhysiPKPD-TEMP") for name in os.listdir("."))


def test_rate_limit_exits_nonzero_and_mentions_github_token(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    target_dir = "myproject"
    os.mkdir(target_dir)

    request_router.add_status(
        f"https://api.github.com/repos/{helpers.REPO}/releases/latest",
        403,
        headers={"X-RateLimit-Remaining": "0"},
    )

    with pytest.raises(SystemExit) as excinfo:
        helpers.get_pkpd(make_args(), target_dir)

    assert excinfo.value.code not in (0, None)
    assert "rate limit" in str(excinfo.value.code)
    assert "GITHUB_TOKEN" in str(excinfo.value.code)


def test_connection_error_exits_nonzero(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    target_dir = "myproject"
    os.mkdir(target_dir)

    request_router.add_exception(
        f"https://api.github.com/repos/{helpers.REPO}/releases/latest",
        requests.exceptions.ConnectionError("no network"),
    )

    with pytest.raises(SystemExit) as excinfo:
        helpers.get_pkpd(make_args(), target_dir)

    assert excinfo.value.code not in (0, None)
    assert "could not reach GitHub" in str(excinfo.value.code)


def test_requests_use_a_timeout(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    target_dir = "myproject"
    os.mkdir(target_dir)

    request_router.add_json(
        f"https://api.github.com/repos/{helpers.REPO}/releases/latest",
        {"zipball_url": "https://example.com/pkpd-latest.zip"},
    )
    request_router.add_content("https://example.com/pkpd-latest.zip", fake_pkpd_zip_bytes())

    helpers.get_pkpd(make_args(), target_dir)

    assert all(kwargs.get("timeout") for kwargs in request_router.kwargs)


def test_github_token_is_sent_only_to_the_github_api(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_TOKEN", "dummy-token")
    target_dir = "myproject"
    os.mkdir(target_dir)

    request_router.add_json(
        f"https://api.github.com/repos/{helpers.REPO}/releases/latest",
        {"zipball_url": "https://example.com/pkpd-latest.zip"},
    )
    request_router.add_content("https://example.com/pkpd-latest.zip", fake_pkpd_zip_bytes())

    helpers.get_pkpd(make_args(), target_dir)

    api_headers, other_headers = (kwargs.get("headers", {}) for kwargs in request_router.kwargs)
    assert api_headers.get("Authorization") == "Bearer dummy-token"
    assert "Authorization" not in other_headers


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
