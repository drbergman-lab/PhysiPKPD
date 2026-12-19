import os

import pytest

import helpers_for_get_and_add as helpers


def test_end_to_end_without_studio(physicell_project, repo_root, patched_helpers, run_script, capsys):
    script = os.path.join(repo_root, "add_physipkpd.py")

    run_script(script, [str(physicell_project)])

    out = capsys.readouterr().out
    assert "You are all set!" in out
    assert f"https://github.com/{helpers.REPO}/releases/latest" in out
    assert "github.com/drbergman/PhysiPKPD" not in out  # guards the org-migration fix

    assert patched_helpers["get_pkpd"] == 1
    assert len(patched_helpers["get_studio_pkpd"]) == 1
    assert patched_helpers["get_studio_pkpd"][0][0] is False

    assert (physicell_project / "addons" / "PhysiPKPD").is_dir()
    makefile = (physicell_project / "Makefile").read_text()
    assert "PhysiPKPD_OBJECTS := PhysiPKPD_PK.o PhysiPKPD_PD.o" in makefile
    main_cpp = (physicell_project / "main.cpp").read_text()
    assert "setup_pharmacodynamics();" in main_cpp
    custom_h = (physicell_project / "custom_modules" / "custom.h").read_text()
    assert "PhysiPKPD.h" in custom_h


def test_end_to_end_with_studio_reads_program_name(
    physicell_project, repo_root, patched_helpers, run_script, capsys
):
    script = os.path.join(repo_root, "add_physipkpd.py")

    run_script(script, [str(physicell_project), "--studio"])

    out = capsys.readouterr().out
    assert patched_helpers["get_studio_pkpd"][0][0] is True
    # PROGRAM_NAME := project, set in the physicell_project fixture's Makefile.
    assert "-e project --pkpd" in out
    assert "-e project.exe --pkpd" in out


def test_missing_target_dir_exits_without_touching_helpers(
    tmp_path, repo_root, patched_helpers, run_script, capsys
):
    script = os.path.join(repo_root, "add_physipkpd.py")
    missing_dir = str(tmp_path / "does-not-exist")

    with pytest.raises(SystemExit) as excinfo:
        run_script(script, [missing_dir])

    assert excinfo.value.code == -1
    out = capsys.readouterr().out
    assert "cannot be found" in out
    assert patched_helpers["get_pkpd"] == 0
    assert patched_helpers["get_studio_pkpd"] == []


def test_missing_main_cpp_exits_after_fetching_pkpd(
    physicell_project, repo_root, patched_helpers, run_script
):
    script = os.path.join(repo_root, "add_physipkpd.py")
    os.remove(physicell_project / "main.cpp")

    with pytest.raises(SystemExit) as excinfo:
        run_script(script, [str(physicell_project)])

    assert excinfo.value.code == -1
    # get_pkpd still ran before the main.cpp check inside update_physicell_files.
    assert patched_helpers["get_pkpd"] == 1


def test_studio_without_program_name_line_does_not_crash(
    physicell_project, repo_root, patched_helpers, run_script, capsys
):
    makefile = physicell_project / "Makefile"
    makefile.write_text(
        "\n".join(l for l in makefile.read_text().splitlines() if not l.startswith("PROGRAM_NAME")) + "\n"
    )
    script = os.path.join(repo_root, "add_physipkpd.py")

    run_script(script, [str(physicell_project), "--studio"])

    out = capsys.readouterr().out
    assert "Could not find a `PROGRAM_NAME := ...` line" in out
    assert "-e <your_executable> --pkpd" in out


def test_studio_unavailable_skips_studio_advice(
    physicell_project, repo_root, patched_helpers, monkeypatch, run_script, capsys
):
    # get_studio_pkpd reports that no studio-pkpd release was found
    monkeypatch.setattr(helpers, "get_studio_pkpd", lambda use_studio, studio_dir: False)
    script = os.path.join(repo_root, "add_physipkpd.py")

    run_script(script, [str(physicell_project), "--studio"])

    out = capsys.readouterr().out
    assert "--pkpd" not in out
    assert "Consider passing in the --studio flag" in out
