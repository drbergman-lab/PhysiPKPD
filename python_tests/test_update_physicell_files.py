import os

import pytest

from conftest import install_real_pkpd_addon

from helpers_for_get_and_add import update_physicell_files


def read(path):
    with open(path) as f:
        return f.read()


def test_fresh_project_only_touches_makefiles(physicell_project, repo_root):
    install_real_pkpd_addon(str(physicell_project), repo_root)

    update_physicell_files(str(physicell_project), project_loaded=False)

    sample_default = read(physicell_project / "sample_projects" / "Makefile-default")
    assert "pkpd-template:" in sample_default

    project_makefile = read(physicell_project / "Makefile")
    assert "pkpd-template:" in project_makefile  # appended directly since not project_loaded

    # main.cpp / custom.h are untouched when the project wasn't already `make_project`-ed
    main_cpp = read(physicell_project / "main.cpp")
    assert "setup_pharmacodynamics" not in main_cpp
    custom_h = read(physicell_project / "custom_modules" / "custom.h")
    assert "PhysiPKPD.h" not in custom_h


def test_loaded_project_edits_makefile_maincpp_and_customh(physicell_project, repo_root):
    install_real_pkpd_addon(str(physicell_project), repo_root)

    update_physicell_files(str(physicell_project), project_loaded=True)

    makefile = read(physicell_project / "Makefile")
    assert "PhysiPKPD_OBJECTS := PhysiPKPD_PK.o PhysiPKPD_PD.o" in makefile
    objects_line = next(l for l in makefile.splitlines() if l.startswith("PhysiCell_OBJECTS :="))
    assert objects_line.endswith("$(PhysiPKPD_OBJECTS)")
    # The PK/PD build rules get spliced in ahead of the custom.o rule.
    assert makefile.index("PhysiPKPD_PK.o:") < makefile.index("custom.o: ./custom_modules/custom.cpp")
    # The direct-append-to-project-Makefile branch (used for fresh projects) does NOT run here.
    assert "pkpd-template:" not in makefile

    main_cpp = read(physicell_project / "main.cpp")
    assert main_cpp.index("setup_tissue();") < main_cpp.index("setup_pharmacodynamics();")
    assert (
        main_cpp.index("PK_model( PhysiCell_globals.current_time );")
        < main_cpp.index("microenvironment.simulate_diffusion_decay( diffusion_dt );")
        < main_cpp.index("PD_model( PhysiCell_globals.current_time );")
    )

    custom_h = read(physicell_project / "custom_modules" / "custom.h")
    assert custom_h.index('#include "../addons/PhysiPKPD/src/PhysiPKPD.h"') < custom_h.index(
        '#include "../core/PhysiCell.h"'
    )

    sample_default = read(physicell_project / "sample_projects" / "Makefile-default")
    assert "pkpd-template:" in sample_default

    # No leftover temp files.
    assert not any(p.name.startswith("Makefile-TEMP") for p in physicell_project.iterdir())
    assert not any(p.name.startswith("main") and p.name != "main.cpp" for p in physicell_project.iterdir())


def test_missing_main_cpp_exits_when_project_loaded(physicell_project, repo_root):
    install_real_pkpd_addon(str(physicell_project), repo_root)
    os.remove(physicell_project / "main.cpp")

    with pytest.raises(SystemExit) as excinfo:
        update_physicell_files(str(physicell_project), project_loaded=True)
    assert excinfo.value.code == -1


def test_rerun_on_loaded_project_is_idempotent_for_makefile_and_maincpp(
    physicell_project, repo_root, capsys
):
    install_real_pkpd_addon(str(physicell_project), repo_root)

    update_physicell_files(str(physicell_project), project_loaded=True)
    update_physicell_files(str(physicell_project), project_loaded=True)

    captured = capsys.readouterr()
    assert "WARNING: Found PhysiPKPD_OBJECTS already defined" in captured.out
    assert "WARNING: Found setup_pharmacodynamics already defined" in captured.out
    assert "WARNING: Found PhysiPKPD sample targets already defined" in captured.out

    makefile = read(physicell_project / "Makefile")
    assert makefile.count("PhysiPKPD_OBJECTS := PhysiPKPD_PK.o PhysiPKPD_PD.o") == 1

    main_cpp = read(physicell_project / "main.cpp")
    assert main_cpp.count("setup_pharmacodynamics();") == 1
    assert main_cpp.count("PK_model( PhysiCell_globals.current_time );") == 1

    custom_h = read(physicell_project / "custom_modules" / "custom.h")
    assert custom_h.count('#include "../addons/PhysiPKPD/src/PhysiPKPD.h"') == 1

    # Sample targets are no longer duplicated in sample_projects/Makefile-default either.
    sample_default = read(physicell_project / "sample_projects" / "Makefile-default")
    assert sample_default.count("pkpd-template:") == 1


def test_rerun_on_fresh_project_does_not_duplicate_sample_targets(physicell_project, repo_root, capsys):
    install_real_pkpd_addon(str(physicell_project), repo_root)

    update_physicell_files(str(physicell_project), project_loaded=False)
    update_physicell_files(str(physicell_project), project_loaded=False)

    out = capsys.readouterr().out
    assert "WARNING: Found PhysiPKPD sample targets already defined" in out

    sample_default = read(physicell_project / "sample_projects" / "Makefile-default")
    assert sample_default.count("pkpd-template:") == 1

    project_makefile = read(physicell_project / "Makefile")
    assert project_makefile.count("pkpd-template:") == 1


def test_custom_h_include_on_first_line_is_not_added_twice(physicell_project, repo_root, capsys):
    install_real_pkpd_addon(str(physicell_project), repo_root)
    custom_h_path = physicell_project / "custom_modules" / "custom.h"
    # No include guard, so the PhysiPKPD include lands on line 0.
    custom_h_path.write_text('#include "../core/PhysiCell.h"\n')

    update_physicell_files(str(physicell_project), project_loaded=True)
    update_physicell_files(str(physicell_project), project_loaded=True)

    custom_h = read(custom_h_path)
    assert custom_h.splitlines()[0] == '#include "../addons/PhysiPKPD/src/PhysiPKPD.h"'
    assert custom_h.count("PhysiPKPD.h") == 1
    out = capsys.readouterr().out
    assert f"Found addons/PhysiPKPD/src/PhysiPKPD.h in {physicell_project}/custom_modules/custom.h" in out


def test_missing_setup_tissue_exits_nonzero_and_cleans_up(physicell_project, repo_root):
    install_real_pkpd_addon(str(physicell_project), repo_root)
    main_path = physicell_project / "main.cpp"
    original_main = read(main_path).replace("setup_tissue();", "")
    main_path.write_text(original_main)
    original_makefile = read(physicell_project / "Makefile")

    with pytest.raises(SystemExit) as excinfo:
        update_physicell_files(str(physicell_project), project_loaded=True)

    assert excinfo.value.code not in (0, None)
    assert "setup_tissue" in str(excinfo.value.code)
    assert read(main_path) == original_main
    assert read(physicell_project / "Makefile") == original_makefile
    assert not any(p.name.startswith("Makefile-TEMP") for p in physicell_project.iterdir())
    assert not any(p.name.startswith("main") and p.name != "main.cpp" for p in physicell_project.iterdir())


def test_missing_diffusion_step_exits_nonzero_and_cleans_up(physicell_project, repo_root):
    install_real_pkpd_addon(str(physicell_project), repo_root)
    main_path = physicell_project / "main.cpp"
    original_main = read(main_path).replace("microenvironment.simulate_diffusion_decay( diffusion_dt );", "")
    main_path.write_text(original_main)

    with pytest.raises(SystemExit) as excinfo:
        update_physicell_files(str(physicell_project), project_loaded=True)

    assert excinfo.value.code not in (0, None)
    assert read(main_path) == original_main
    assert not any(p.name.startswith("Makefile-TEMP") for p in physicell_project.iterdir())
    assert not any(p.name.startswith("main") and p.name != "main.cpp" for p in physicell_project.iterdir())


def test_custom_h_without_includes_exits_nonzero_and_leaves_files_unchanged(physicell_project, repo_root):
    install_real_pkpd_addon(str(physicell_project), repo_root)
    custom_h_path = physicell_project / "custom_modules" / "custom.h"
    custom_h_path.write_text("// no includes here\n")
    original_main = read(physicell_project / "main.cpp")
    original_makefile = read(physicell_project / "Makefile")

    with pytest.raises(SystemExit) as excinfo:
        update_physicell_files(str(physicell_project), project_loaded=True)

    assert excinfo.value.code not in (0, None)
    assert read(custom_h_path) == "// no includes here\n"
    assert read(physicell_project / "main.cpp") == original_main
    assert read(physicell_project / "Makefile") == original_makefile
    assert not any(p.name.startswith("Makefile-TEMP") for p in physicell_project.iterdir())
