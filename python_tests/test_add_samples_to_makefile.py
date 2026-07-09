from helpers_for_get_and_add import add_samples_to_makefile


def test_appends_samples_content_with_leading_blank_line(tmp_path):
    samples_path = tmp_path / "samples.txt"
    samples_path.write_text("pkpd-template:\n\techo hi\n")

    makefile_path = tmp_path / "Makefile"
    makefile_path.write_text("all:\n\techo build\n")

    with open(samples_path) as f:
        add_samples_to_makefile(f, str(makefile_path))

    assert makefile_path.read_text() == "all:\n\techo build\n\npkpd-template:\n\techo hi\n"


def test_appends_to_existing_makefile_without_truncating(tmp_path):
    samples_path = tmp_path / "samples.txt"
    samples_path.write_text("extra-target:\n\techo extra\n")

    makefile_path = tmp_path / "Makefile"
    original = "PROGRAM_NAME := foo\n\nall:\n\techo build\n"
    makefile_path.write_text(original)

    with open(samples_path) as f:
        add_samples_to_makefile(f, str(makefile_path))

    content = makefile_path.read_text()
    assert content.startswith(original)
    assert "extra-target:" in content


def test_rerun_is_idempotent(tmp_path, capsys):
    samples_path = tmp_path / "samples.txt"
    samples_path.write_text("pkpd-template:\n\techo hi\n")

    makefile_path = tmp_path / "Makefile"
    makefile_path.write_text("all:\n\techo build\n")

    with open(samples_path) as f:
        add_samples_to_makefile(f, str(makefile_path))
    with open(samples_path) as f:
        add_samples_to_makefile(f, str(makefile_path))

    content = makefile_path.read_text()
    assert content.count("pkpd-template:") == 1

    out = capsys.readouterr().out
    assert f"WARNING: Found PhysiPKPD sample targets already defined in {makefile_path}. Skipping." in out
