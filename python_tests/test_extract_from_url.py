import os

from conftest import make_zip_bytes

from helpers_for_get_and_add import extract_from_url


def test_extracts_and_renames_top_level_folder(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    zip_bytes = make_zip_bytes(
        "someorg-somerepo-abc123",
        {
            "LICENSE": "MIT\n",
            "nested/file.txt": "hello\n",
        },
    )
    request_router.add_content("https://example.com/repo.zip", zip_bytes)

    extract_from_url("https://example.com/repo.zip", "target_dir")

    assert os.path.isdir("target_dir")
    assert os.path.isfile(os.path.join("target_dir", "LICENSE"))
    with open(os.path.join("target_dir", "nested", "file.txt")) as f:
        assert f.read() == "hello\n"

    # temp artifacts are cleaned up
    assert not os.path.exists("temp.zip")
    assert not os.path.exists("target_dir-TEMP")


def test_avoids_clobbering_existing_local_temp_file(tmp_path, monkeypatch, request_router):
    monkeypatch.chdir(tmp_path)
    # Pre-existing temp.zip should force append_suffix to pick temp1.zip
    open("temp.zip", "w").close()

    zip_bytes = make_zip_bytes("org-repo-def456", {"README.md": "hi\n"})
    request_router.add_content("https://example.com/repo2.zip", zip_bytes)

    extract_from_url("https://example.com/repo2.zip", "target_dir2")

    assert os.path.isfile("temp.zip")  # untouched, still empty
    assert os.path.getsize("temp.zip") == 0
    assert os.path.isfile(os.path.join("target_dir2", "README.md"))
    assert not os.path.exists("temp1.zip")
