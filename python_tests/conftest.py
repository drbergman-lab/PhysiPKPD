import io
import os
import runpy
import shutil
import sys
import textwrap
import zipfile

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


@pytest.fixture
def repo_root():
    return REPO_ROOT


# ---------------------------------------------------------------------------
# Fake `requests.get` plumbing
# ---------------------------------------------------------------------------

class FakeResponse:
    def __init__(self, json_data=None, content=None, status_code=200, headers=None):
        self._json_data = json_data
        self.content = content
        self.status_code = status_code
        self.headers = headers or {}

    def json(self):
        return self._json_data


class RequestRouter:
    """Routes fake `requests.get(url)` calls by exact URL match."""

    def __init__(self):
        self._json_routes = {}
        self._content_routes = {}
        self._status_routes = {}
        self._raise_routes = {}
        self.calls = []
        self.kwargs = []

    def add_json(self, url, data):
        self._json_routes[url] = data

    def add_content(self, url, data):
        self._content_routes[url] = data

    def add_status(self, url, status_code, headers=None):
        """Answer `url` with an HTTP error status (e.g. 404 or a 403 rate limit)."""
        self._status_routes[url] = (status_code, headers)

    def add_exception(self, url, exc):
        """Raise `exc` (e.g. requests.exceptions.ConnectionError) when `url` is requested."""
        self._raise_routes[url] = exc

    def __call__(self, url, *args, **kwargs):
        self.calls.append(url)
        self.kwargs.append(kwargs)
        if url in self._raise_routes:
            raise self._raise_routes[url]
        if url in self._status_routes:
            status_code, headers = self._status_routes[url]
            return FakeResponse(status_code=status_code, headers=headers)
        if url in self._json_routes:
            return FakeResponse(json_data=self._json_routes[url])
        if url in self._content_routes:
            return FakeResponse(content=self._content_routes[url])
        raise AssertionError(f"Unexpected HTTP GET to unmocked URL: {url}")


@pytest.fixture
def request_router(monkeypatch):
    router = RequestRouter()
    monkeypatch.setattr("requests.get", router)
    return router


# ---------------------------------------------------------------------------
# Running the top-level scripts (add_physipkpd.py / get_physipkpd.py) in-process
# ---------------------------------------------------------------------------

@pytest.fixture
def run_script(monkeypatch):
    """Runs a top-level script file as if invoked from the command line with
    the given argv, in-process (via runpy), so that fixtures/monkeypatches in
    this process (e.g. patched helpers_for_get_and_add functions) apply."""

    def _run(script_path, argv):
        monkeypatch.setattr(sys, "argv", [script_path] + list(argv))
        return runpy.run_path(script_path, run_name="__main__")

    return _run


# ---------------------------------------------------------------------------
# Fake GitHub zipball construction
# ---------------------------------------------------------------------------

def make_zip_bytes(root_name, files):
    """Build zip bytes mimicking a GitHub zipball: a single top-level folder
    (`root_name`) containing `files` (dict of relative path -> str/bytes)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for relpath, content in files.items():
            arcname = f"{root_name}/{relpath}"
            zf.writestr(arcname, content)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Minimal PhysiCell project skeleton
# ---------------------------------------------------------------------------

def physicell_skeleton_files(program_name="project"):
    makefile = textwrap.dedent(f"""\
        PROGRAM_NAME := {program_name}

        CC := g++

        PhysiCell_custom_module_OBJECTS := custom.o

        PhysiCell_OBJECTS := $(BioFVM_OBJECTS) $(PhysiCell_core_OBJECTS) $(PhysiCell_module_OBJECTS)
        ALL_OBJECTS := $(PhysiCell_OBJECTS) $(PhysiCell_custom_module_OBJECTS)

        all: main.cpp
        \t$(COMPILE_COMMAND) -o $(PROGRAM_NAME) main.cpp $(ALL_OBJECTS)

        custom.o: ./custom_modules/custom.cpp
        \t$(COMPILE_COMMAND) -c ./custom_modules/custom.cpp
        """)
    main_cpp = textwrap.dedent("""\
        #include "./core/PhysiCell.h"

        int main( int argc, char* argv[] )
        {
        \tsetup_tissue();

        \twhile( PhysiCell_globals.current_time < PhysiCell_settings.max_time )
        \t{
        \t\tif( true )
        \t\t{
        \t\t\tmicroenvironment.simulate_diffusion_decay( diffusion_dt );
        \t\t}
        \t\tPhysiCell_globals.current_time += diffusion_dt;
        \t}
        \treturn 0;
        }
        """)
    custom_h = textwrap.dedent("""\
        #ifndef __custom_h__
        #define __custom_h__

        #include "../core/PhysiCell.h"
        #include "../modules/PhysiCell_standard_modules.h"

        #endif
        """)
    custom_cpp = "// custom.cpp\n"
    sample_makefile_default = "# default sample makefile\n"
    return {
        "Makefile": makefile,
        "main.cpp": main_cpp,
        "custom_modules/custom.h": custom_h,
        "custom_modules/custom.cpp": custom_cpp,
        "sample_projects/Makefile-default": sample_makefile_default,
    }


def write_files(base_dir, files):
    for relpath, content in files.items():
        full = os.path.join(base_dir, relpath)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        mode = "wb" if isinstance(content, bytes) else "w"
        with open(full, mode) as f:
            f.write(content)


@pytest.fixture
def physicell_project(tmp_path):
    """An on-disk PhysiCell project directory (as if already `make_project`-ed),
    ready for add_physipkpd.py to run against."""
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    write_files(str(project_dir), physicell_skeleton_files())
    return project_dir


@pytest.fixture
def patched_helpers(monkeypatch):
    """Stubs out the network-touching helpers (get_pkpd, get_studio_pkpd) so
    the add_physipkpd.py / get_physipkpd.py scripts can be driven end-to-end
    without any HTTP calls, while still exercising the real file-editing
    logic in update_physicell_files. get_pkpd is faked by copying this repo's
    real addons/PhysiPKPD and sample_projects_physipkpd into place."""
    import helpers_for_get_and_add as helpers

    calls = {"get_pkpd": 0, "get_studio_pkpd": []}

    def fake_get_pkpd(args, target_dir):
        calls["get_pkpd"] += 1
        install_real_pkpd_addon(target_dir)

    def fake_get_studio_pkpd(use_studio, studio_dir):
        calls["get_studio_pkpd"].append((use_studio, studio_dir))
        return use_studio

    monkeypatch.setattr(helpers, "get_pkpd", fake_get_pkpd)
    monkeypatch.setattr(helpers, "get_studio_pkpd", fake_get_studio_pkpd)
    return calls


def install_real_pkpd_addon(target_dir, repo_root=REPO_ROOT):
    """Copies this repo's real addons/PhysiPKPD and sample_projects_physipkpd
    into target_dir, mimicking the end effect of get_pkpd() without a network
    call."""
    os.makedirs(os.path.join(target_dir, "addons"), exist_ok=True)
    shutil.copytree(
        os.path.join(repo_root, "addons", "PhysiPKPD"),
        os.path.join(target_dir, "addons", "PhysiPKPD"),
    )
    shutil.copytree(
        os.path.join(repo_root, "sample_projects_physipkpd"),
        os.path.join(target_dir, "sample_projects_physipkpd"),
    )
