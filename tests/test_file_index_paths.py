"""Git's path quoting must not become part of a file-completion suggestion."""
from __future__ import annotations

import os
import subprocess

import pytest

from freehand.inputs import FileIndex
from freehand.server import Hub




def posix_only_name(name: str):
    """Names Windows does not allow: a quote, a backslash or a control character is not a file name there."""
    marks = pytest.mark.skipif(os.name == "nt" and any(ch in name for ch in ('"', chr(92), chr(9), chr(10))),
                               reason="Windows file names cannot hold quotes, backslashes or control characters")
    return pytest.param(name, marks=marks)

@pytest.mark.parametrize("name", [posix_only_name(n) for n in ['quoted"name.py', "back\\slash.py", "tab\tname.py", "line\nname.py", "中文.py"]])
@pytest.mark.parametrize("tracked", [False, True])
def test_git_file_completion_preserves_the_actual_filename(tmp_path, name, tracked):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / name).write_text("content")
    if tracked:
        subprocess.run(["git", "add", "--", name], cwd=tmp_path, check=True)
    index = FileIndex(tmp_path)
    assert index.list() == [name]
    assert index.matches(".py") == [name]


@pytest.mark.parametrize("name", [posix_only_name(n) for n in ['quoted"name.py', "back\\slash.py", "tab\tname.py", "中文.py", "résumé.py"]])
@pytest.mark.parametrize("tracked", [False, True])
def test_the_browser_lists_and_finds_files_by_their_actual_names(tmp_path, name, tracked):
    # The page's @ menu (/api/files) reads git too; split on lines, Git's quoted form reached the message box.
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / name).write_text("content")
    (tmp_path / "plain.py").write_text("content")
    if tracked:
        subprocess.run(["git", "add", "--", name, "plain.py"], cwd=tmp_path, check=True)
    hub = Hub(tmp_path)
    assert sorted(hub.files(tmp_path, ".py")) == sorted([name, "plain.py"])
    assert hub.files(tmp_path, name[:4]) == [name]
