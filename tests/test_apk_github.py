from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

import pytest

from fca.cli.apk import github_source


@pytest.mark.parametrize("url", ["http://github.com/a/b", "https://github.com/a/..",
                                 "https://github.com/a/b/tree/main", "https://github.com.example/a/b"])
def test_invalid_repository(tmp_path, url):
    with patch("urllib.request.urlopen") as get, pytest.raises(ValueError):
        github_source(url, None, tmp_path)
    get.assert_not_called()


def test_github_archive(tmp_path):
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        archive.writestr("project-main/main.py", "import pygame")
    data.seek(0)
    with patch("urllib.request.urlopen", return_value=data) as get:
        source = github_source("https://github.com/org/project.git", "a" * 40, tmp_path)
    get.assert_called_once_with("https://codeload.github.com/org/project/zip/" + "a" * 40, timeout=60)
    assert source.name == "project"
    assert (source / "main.py").read_text() == "import pygame"


def test_github_invalid_revision(tmp_path):
    with pytest.raises(ValueError, match="revision"):
        github_source("https://github.com/org/project", "../main", tmp_path)
