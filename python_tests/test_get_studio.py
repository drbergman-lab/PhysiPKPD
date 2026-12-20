import pytest

import helpers_for_get_and_add as helpers


LATEST_URL = f"https://api.github.com/repos/{helpers.STUDIO_REPO}/releases/latest"


def test_no_op_when_use_studio_is_false(request_router):
    # No routes registered at all -- any HTTP call would raise AssertionError.
    assert helpers.get_studio(False, "/some/studio/dir") is False
    assert request_router.calls == []


def test_downloads_latest_upstream_release(monkeypatch, request_router):
    request_router.add_json(LATEST_URL, {"tag_name": "2.48.0", "zipball_url": "url_latest"})
    calls = []
    monkeypatch.setattr(
        helpers, "extract_from_url", lambda url, target_dir, what=None: calls.append((url, target_dir))
    )

    assert helpers.get_studio(True, "/tmp/studio_dir") is True
    assert request_router.calls == [LATEST_URL]
    assert calls == [("url_latest", "/tmp/studio_dir")]


def test_missing_release_exits_nonzero(monkeypatch, request_router):
    request_router.add_status(LATEST_URL, 404)
    monkeypatch.setattr(helpers, "extract_from_url", lambda url, target_dir, what=None: None)

    with pytest.raises(SystemExit) as excinfo:
        helpers.get_studio(True, "/tmp/studio_dir")
    assert excinfo.value.code not in (0, None)
