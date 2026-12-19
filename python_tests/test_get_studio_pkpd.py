import pytest

import helpers_for_get_and_add as helpers


STUDIO_RELEASES_URL = "https://api.github.com/repos/drbergman/PhysiCell-Studio/releases?per_page=100"


def test_no_op_when_use_studio_is_false(request_router):
    # No routes registered at all -- any HTTP call would raise AssertionError.
    assert helpers.get_studio_pkpd(False, "/some/studio/dir") is False
    assert request_router.calls == []


def test_picks_highest_combined_version(monkeypatch, request_router):
    request_router.add_json(
        STUDIO_RELEASES_URL,
        [
            {"tag_name": "1.0.0-pkpd-v1.0.0", "zipball_url": "url_low"},
            {"tag_name": "2.0.0-pkpd-v2.0.0", "zipball_url": "url_high"},
            {"tag_name": "studio-pkpd-v99.0.0", "zipball_url": "url_no_upstream"},
            {"tag_name": "1.5.0", "zipball_url": "url_irrelevant"},  # no "pkpd" in tag
        ],
    )

    calls = []
    monkeypatch.setattr(
        helpers, "extract_from_url", lambda url, target_dir, what=None: calls.append((url, target_dir))
    )

    assert helpers.get_studio_pkpd(True, "/tmp/studio_dir") is True

    assert calls == [("url_high", "/tmp/studio_dir")]


def test_no_release_found_disables_studio(monkeypatch, request_router):
    request_router.add_json(STUDIO_RELEASES_URL, [{"tag_name": "1.5.0", "zipball_url": "x"}])
    calls = []
    monkeypatch.setattr(helpers, "extract_from_url", lambda url, target_dir, what=None: calls.append(url))

    # The caller must see that studio is unavailable (returning False, not just setting a local).
    assert helpers.get_studio_pkpd(True, "/tmp/studio_dir") is False

    assert calls == []


def test_malformed_tag_name_exits(monkeypatch, request_router):
    request_router.add_json(
        STUDIO_RELEASES_URL,
        [{"tag_name": "this-pkpd-has-pkpd-twice", "zipball_url": "x"}],
    )
    monkeypatch.setattr(helpers, "extract_from_url", lambda url, target_dir, what=None: None)

    with pytest.raises(SystemExit) as excinfo:
        helpers.get_studio_pkpd(True, "/tmp/studio_dir")
    assert excinfo.value.code not in (0, None)


def test_identical_versions_exits(monkeypatch, request_router):
    request_router.add_json(
        STUDIO_RELEASES_URL,
        [
            {"tag_name": "1.0.0-pkpd-v1.0.0", "zipball_url": "a"},
            {"tag_name": "1.0.0-pkpd-v1.0.0", "zipball_url": "b"},
        ],
    )
    monkeypatch.setattr(helpers, "extract_from_url", lambda url, target_dir, what=None: None)

    with pytest.raises(SystemExit) as excinfo:
        helpers.get_studio_pkpd(True, "/tmp/studio_dir")
    assert excinfo.value.code not in (0, None)
