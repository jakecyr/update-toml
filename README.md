# Update TOML

A small command-line tool for reading and updating values in TOML files while retaining comments and formatting through [tomlkit](https://github.com/python-poetry/tomlkit).

## Installation

Requires Python 3.10 or later.

```bash
pip install update-toml
```

## Usage

Each command accepts `--file` (`-f`), which defaults to `pyproject.toml`, and a required dot-separated `--path` (`-p`). Keys containing literal dots cannot currently be addressed. Use zero-based indexes for existing array elements. Quote paths containing brackets to prevent shell expansion.

```bash
# Write a string, including an empty string if needed.
update-toml update --path project.version --value 0.0.1 --file pyproject.toml
update-toml update -p project.description -v ''

# Given authors = [{name = "Old"}, {name = "Other"}] in [project],
# change just the first name or replace the entire array.
update-toml update -p 'project.authors[0].name' -v 'Jon Snow'
update-toml update -p project.authors -v '[{"name": "Jon Snow"}]'

# Print a value, or a blank line when the path is missing.
update-toml get --path project.version

# Print True or False. A missing path still exits successfully.
update-toml exists --path project.version
```

When the target is an existing array, `update` expects a JSON array of TOML-compatible values with finite numbers. Use `[]` to clear it. For new keys and scalar values, including individual string elements, the CLI writes a string even if the value looks like JSON.

An individual table in an array can only be replaced with another table. This applies to both inline tables and `[[project.authors]]` entries. Use a field path such as `project.authors[0].name` in the CLI, or pass a dictionary to the Python API to replace one table.

`update` can create the final key but its parent tables and indexed elements must already exist. Root-level keys are supported. Paths with empty segments are invalid. `get` is primarily intended for scalar values and prints Python's string representation. Use `update-toml --help` or `update-toml COMMAND --help` for options.

Successful commands exit with status 0; file, TOML parsing, and path errors exit with status 1; argument errors exit with status 2. Errors go to stderr. Saving rewrites the file in place; coordinate concurrent writers and keep backups of important files.

### Brackets in keys

The CLI and Python API first look for an exact key. If `tags` is absent, `project.tags[dev]` and `project.tags[0]` can both create literal keys. If `tags` exists and there is no exact match, `project.tags[0]` selects the first array element. Invalid or out-of-range indexes fail on update and leave the file unchanged.

To create or read a literal key alongside an array, keep double quotes around the bracketed part of the path. The outer single quotes below protect the path from the shell.

```bash
# Given tags = ["old"] in [project], leave the array untouched.
update-toml update -p 'project."tags[0]"' -v new
update-toml get -p 'project.tags[0]'  # prints new because the exact key now exists
```

## Python API

```python
from update_toml.toml_file import TOMLFile

file = TOMLFile("pyproject.toml")
file.load()
print(file.get_value("project.version"))  # raises KeyError if missing
file.update("project.version", "1.2.3")
file.save()
```

`path_exists` returns a boolean and `get_value_safe` returns `""` for a missing path. All operations require `load()` first. The Python API also accepts TOML-compatible non-string values in `update`.

## Development

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```bash
uv sync --locked
uv run --locked pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy update_toml
uv build
```

The lock file records development and runtime dependencies. To refresh it, run `uv lock --upgrade` and rerun the checks.
