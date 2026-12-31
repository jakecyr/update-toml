import subprocess
import sys
from pathlib import Path

import pytest
import tomlkit


def cli(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "update_toml.main", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )


@pytest.fixture
def project(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nversion = "1"\n', encoding="utf-8"
    )
    return tmp_path


def test_commands_and_empty_value(project: Path) -> None:
    assert cli("update", "-p", "project.version", "-v", "", cwd=project).returncode == 0
    result = cli("get", "-p", "project.version", cwd=project)
    assert (result.returncode, result.stdout) == (0, "\n")
    assert cli("exists", "-p", "project.version", cwd=project).stdout == "True\n"
    assert cli("exists", "-p", "project.missing", cwd=project).stdout == "False\n"
    assert cli("get", "-p", "project.missing", cwd=project).stdout == "\n"


def test_file_argument(project: Path) -> None:
    other = project / "other.toml"
    other.write_text('value = "hello"\n', encoding="utf-8")
    assert cli("get", "-f", str(other), "-p", "value", cwd=project).stdout == "hello\n"


def test_update_author_by_index(project: Path) -> None:
    path = project / "pyproject.toml"
    before = '[project]\nauthors = [{name = "Old"}, {name = "Other"}] # keep\n'
    path.write_text(before, encoding="utf-8")
    key = "project.authors[0].name"
    result = cli("update", "-p", key, "-v", "Jon Snow", cwd=project)
    assert result.returncode == 0, result.stderr
    assert path.read_text(encoding="utf-8") == before.replace("Old", "Jon Snow")
    assert cli("get", "-p", key, cwd=project).stdout == "Jon Snow\n"
    assert cli("exists", "-p", key, cwd=project).stdout == "True\n"


@pytest.mark.parametrize(
    "key, literal, initial",
    [
        ("project.tags[dev]", "tags[dev]", {}),
        ("project.tags[0]", "tags[0]", {}),
        ('project."tags[0]"', "tags[0]", {"tags": ["old"]}),
    ],
)
def test_create_bracketed_key(
    project: Path, key: str, literal: str, initial: dict
) -> None:
    path = project / "pyproject.toml"
    path.write_text(tomlkit.dumps({"project": initial}), encoding="utf-8")
    for command, expected in [("get", "\n"), ("exists", "False\n")]:
        result = cli(command, "-p", key, cwd=project)
        assert (result.returncode, result.stdout) == (0, expected)

    result = cli("update", "-p", key, "-v", "new", cwd=project)
    assert result.returncode == 0, result.stderr
    assert tomlkit.loads(path.read_text(encoding="utf-8"))["project"] == {
        **initial,
        literal: "new",
    }
    assert cli("get", "-p", key, cwd=project).stdout == "new\n"
    assert cli("exists", "-p", key, cwd=project).stdout == "True\n"


@pytest.mark.parametrize("newline", [b"\r\n", b"\n"])
def test_replace_table_array_preserves_newlines(project: Path, newline: bytes) -> None:
    path = project / "pyproject.toml"
    before = newline.join(
        [
            b"[project]",
            b'name = "demo"',
            b"",
            b"[[project.authors]]",
            b'name = "old"',
            b"",
        ]
    )
    path.write_bytes(before)
    result = cli(
        "update", "-p", "project.authors", "-v", '[{"name":"new"}]', cwd=project
    )
    assert result.returncode == 0, result.stderr
    assert path.read_bytes() == before.replace(b'"old"', b'"new"')


@pytest.mark.parametrize(
    "before,kept",
    [
        ('[project]\nauthors = [{name = "Old"}] # keep\n', "# keep"),
        ('[[project.authors]]\nname = "Old"\n', "[[project.authors]]"),
    ],
)
def test_replace_array_with_json(project: Path, before: str, kept: str) -> None:
    path = project / "pyproject.toml"
    path.write_text(before, encoding="utf-8")
    value = '[{"name": "Jon Snow", "weight": 2.5}]'
    result = cli("update", "-p", "project.authors", "-v", value, cwd=project)
    assert result.returncode == 0, result.stderr
    text = path.read_text(encoding="utf-8")
    assert tomlkit.loads(text)["project"]["authors"] == [
        {"name": "Jon Snow", "weight": 2.5}
    ]
    assert kept in text


def test_json_like_string_stays_a_string(project: Path) -> None:
    value = '["literal"]'
    result = cli("update", "-p", "project.version", "-v", value, cwd=project)
    assert result.returncode == 0
    assert cli("get", "-p", "project.version", cwd=project).stdout == value + "\n"


def test_update_string_element_then_clear_array(project: Path) -> None:
    path = project / "pyproject.toml"
    path.write_text('tags = ["one", "two"]\n', encoding="utf-8")
    result = cli("update", "-p", "tags[1]", "-v", "42", cwd=project)
    assert result.returncode == 0, result.stderr
    assert tomlkit.loads(path.read_text(encoding="utf-8")) == {"tags": ["one", "42"]}
    result = cli("update", "-p", "tags", "-v", "[]", cwd=project)
    assert result.returncode == 0, result.stderr
    assert tomlkit.loads(path.read_text(encoding="utf-8")) == {"tags": []}


@pytest.mark.parametrize(
    "key,value",
    [
        ("tags[1]", "new"),
        ("tags[-1]", "new"),
        ("tags[abc]", "new"),
        ("title[0]", "new"),
        ("authors[0]", "new"),
        ("contacts[0]", "new"),
        ("tags", "["),
        ("tags", '"text"'),
        ("tags", "[null]"),
        ("tags", "[NaN]"),
        ("tags", "[1e999]"),
        ("tags", '[{"value": -1e999}]'),
        ("tags", r'["\ud800"]'),
    ],
)
def test_invalid_array_update_leaves_file_intact(
    project: Path, key: str, value: str
) -> None:
    path = project / "pyproject.toml"
    before = (
        b'tags = ["one"]\ntitle = "title"\ncontacts = [{name = "old"}]\n'
        b'[[authors]]\nname = "old"\n'
    )
    path.write_bytes(before)
    result = cli("update", "-p", key, "-v", value, cwd=project)
    assert result.returncode == 1 and "Traceback" not in result.stderr
    assert path.read_bytes() == before


@pytest.mark.parametrize("args", [(), ("update",), ("unknown",)])
def test_usage_errors(project: Path, args: tuple[str, ...]) -> None:
    result = cli(*args, cwd=project)
    assert result.returncode == 2
    assert "usage:" in result.stderr and "Traceback" not in result.stderr


def test_runtime_errors(project: Path) -> None:
    for args in [
        ("get", "-p", "x", "-f", "missing"),
        ("get", "-p", "a..b"),
        ("update", "-p", "missing.x", "-v", "1"),
    ]:
        result = cli(*args, cwd=project)
        assert result.returncode == 1
        assert (
            "update-toml: error:" in result.stderr and "Traceback" not in result.stderr
        )
    (project / "pyproject.toml").write_text("invalid = [", encoding="utf-8")
    result = cli("get", "-p", "invalid", cwd=project)
    assert result.returncode == 1 and "Traceback" not in result.stderr
