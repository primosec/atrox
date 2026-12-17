from __future__ import annotations

from pathlib import Path

import pytest

from atrox.domain.errors import PathOutsideRootError
from atrox.domain.services import ensure_within


@pytest.fixture
def root(tmp_path: Path) -> Path:
    directory = (tmp_path / "root").resolve()
    (directory / "bin").mkdir(parents=True)
    return directory


def test_ensure_within_returns_resolved_path_inside_root(root: Path) -> None:
    assert ensure_within(root / "bin" / "tool.py", root) == root / "bin" / "tool.py"


def test_ensure_within_accepts_root_itself(root: Path) -> None:
    assert ensure_within(root, root) == root


def test_ensure_within_normalizes_inner_dot_dot(root: Path) -> None:
    assert ensure_within(root / "bin" / ".." / "main.py", root) == root / "main.py"


@pytest.mark.parametrize(
    "relative",
    ["../escape.py", "bin/../../escape.py", "../root-sibling/file", "../../../../etc/passwd"],
)
def test_ensure_within_rejects_traversal(root: Path, relative: str) -> None:
    with pytest.raises(PathOutsideRootError):
        ensure_within(root / relative, root)


def test_ensure_within_rejects_absolute_path_outside(root: Path) -> None:
    with pytest.raises(PathOutsideRootError):
        ensure_within(Path("/etc/passwd"), root)


def test_ensure_within_rejects_sibling_with_common_prefix(root: Path) -> None:
    sibling = root.parent / (root.name + "-evil")
    sibling.mkdir()

    with pytest.raises(PathOutsideRootError):
        ensure_within(sibling / "file", root)


def test_ensure_within_rejects_symlink_pointing_outside(root: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside.sh"
    outside.write_text("echo", encoding="utf-8")
    link = root / "bin" / "linked.sh"
    link.symlink_to(outside)

    with pytest.raises(PathOutsideRootError):
        ensure_within(link, root)


def test_ensure_within_rejects_symlinked_directory_pointing_outside(root: Path, tmp_path: Path) -> None:
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (root / "escape").symlink_to(outside, target_is_directory=True)

    with pytest.raises(PathOutsideRootError):
        ensure_within(root / "escape" / "tool.py", root)


def test_ensure_within_accepts_symlink_that_stays_inside(root: Path) -> None:
    target = root / "bin" / "real.py"
    target.write_text("print()", encoding="utf-8")
    link = root / "alias.py"
    link.symlink_to(target)

    assert ensure_within(link, root) == target
