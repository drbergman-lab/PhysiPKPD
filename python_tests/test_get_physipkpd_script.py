import os

import pytest

from conftest import make_zip_bytes, physicell_skeleton_files


def fake_physicell_zip_bytes(program_name="pkpd_sample"):
    return make_zip_bytes(
        "MathCancer-PhysiCell-abc123",
        physicell_skeleton_files(program_name=program_name),
    )


def test_end_to_end_defaults(tmp_path, monkeypatch, repo_root, patched_helpers, request_router, run_script, capsys):
    monkeypatch.chdir(tmp_path)
    request_router.add_json(
        "https://api.github.com/repos/MathCancer/PhysiCell/releases/latest",
        {"zipball_url": "https://example.com/physicell-latest.zip"},
    )
    request_router.add_content("https://example.com/physicell-latest.zip", fake_physicell_zip_bytes())

    script = os.path.join(repo_root, "get_physipkpd.py")
    run_script(script, ["-d", "myproj"])

    out = capsys.readouterr().out
    assert "You are all set!" in out

    project_dir = tmp_path / "myproj"
    assert project_dir.is_dir()
    assert (project_dir / "addons" / "PhysiPKPD").is_dir()

    # Fresh project: PhysiPKPD sample targets get appended directly to the
    # project Makefile (not spliced into main.cpp/custom.h).
    makefile = (project_dir / "Makefile").read_text()
    assert "pkpd-template:" in makefile
    sample_default = (project_dir / "sample_projects" / "Makefile-default").read_text()
    assert "pkpd-template:" in sample_default
    main_cpp = (project_dir / "main.cpp").read_text()
    assert "setup_pharmacodynamics" not in main_cpp

    assert patched_helpers["get_pkpd"] == 1
    assert patched_helpers["get_studio_pkpd"] == [(False, patched_helpers["get_studio_pkpd"][0][1])]


def test_end_to_end_with_tag(tmp_path, monkeypatch, repo_root, patched_helpers, request_router, run_script, capsys):
    monkeypatch.chdir(tmp_path)
    # The tag's zipball URL is built directly, so older tags (beyond the first page of /tags) work too.
    tag_url = "https://api.github.com/repos/MathCancer/PhysiCell/zipball/refs/tags/1.10.0"
    request_router.add_content(tag_url, fake_physicell_zip_bytes())

    script = os.path.join(repo_root, "get_physipkpd.py")
    run_script(script, ["-d", "myproj", "-t", "1.10.0"])

    capsys.readouterr()
    assert (tmp_path / "myproj" / "addons" / "PhysiPKPD").is_dir()
    assert request_router.calls == [tag_url]


def test_unknown_tag_exits_nonzero_without_creating_project(
    tmp_path, monkeypatch, repo_root, patched_helpers, request_router, run_script, capsys
):
    monkeypatch.chdir(tmp_path)
    request_router.add_status("https://api.github.com/repos/MathCancer/PhysiCell/zipball/refs/tags/0.0.1", 404)

    script = os.path.join(repo_root, "get_physipkpd.py")
    with pytest.raises(SystemExit) as excinfo:
        run_script(script, ["-d", "myproj", "-t", "0.0.1"])

    assert excinfo.value.code not in (0, None)
    assert "0.0.1" in str(excinfo.value.code)
    assert not (tmp_path / "myproj").exists()
    assert patched_helpers["get_pkpd"] == 0


def test_end_to_end_with_branch(tmp_path, monkeypatch, repo_root, patched_helpers, request_router, run_script, capsys):
    monkeypatch.chdir(tmp_path)
    zip_url = "https://api.github.com/repos/MathCancer/PhysiCell/zipball/develop"
    request_router.add_content(zip_url, fake_physicell_zip_bytes())

    script = os.path.join(repo_root, "get_physipkpd.py")
    run_script(script, ["-d", "myproj", "-b", "develop"])

    out = capsys.readouterr().out
    assert (tmp_path / "myproj" / "addons" / "PhysiPKPD").is_dir()
    assert request_router.calls == [zip_url]  # no /branches listing
    assert "branch = " not in out  # debug printing removed


def test_custom_owner_is_used_in_request_url(
    tmp_path, monkeypatch, repo_root, patched_helpers, request_router, run_script, capsys
):
    monkeypatch.chdir(tmp_path)
    request_router.add_json(
        "https://api.github.com/repos/someone-else/PhysiCell/releases/latest",
        {"zipball_url": "https://example.com/fork-latest.zip"},
    )
    request_router.add_content("https://example.com/fork-latest.zip", fake_physicell_zip_bytes())

    script = os.path.join(repo_root, "get_physipkpd.py")
    run_script(script, ["-d", "myproj", "-o", "someone-else"])

    capsys.readouterr()
    assert (tmp_path / "myproj" / "addons" / "PhysiPKPD").is_dir()


def test_appends_a_numeric_suffix_when_dir_already_exists(
    tmp_path, monkeypatch, repo_root, patched_helpers, request_router, run_script, capsys
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "myproj").mkdir()
    request_router.add_json(
        "https://api.github.com/repos/MathCancer/PhysiCell/releases/latest",
        {"zipball_url": "https://example.com/physicell-latest.zip"},
    )
    request_router.add_content("https://example.com/physicell-latest.zip", fake_physicell_zip_bytes())

    script = os.path.join(repo_root, "get_physipkpd.py")
    run_script(script, ["-d", "myproj"])

    capsys.readouterr()
    assert (tmp_path / "myproj").is_dir()  # untouched pre-existing empty dir
    assert (tmp_path / "myproj1" / "addons" / "PhysiPKPD").is_dir()


def test_tag_and_branch_are_mutually_exclusive(tmp_path, monkeypatch, repo_root, run_script, capsys):
    monkeypatch.chdir(tmp_path)
    script = os.path.join(repo_root, "get_physipkpd.py")

    with pytest.raises(SystemExit) as excinfo:
        run_script(script, ["-t", "1.0.0", "-b", "develop"])

    assert excinfo.value.code == 2
