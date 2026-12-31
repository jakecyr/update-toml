from __future__ import annotations

import json
import re
from collections.abc import MutableMapping
from pathlib import Path
from typing import Any

import tomlkit as toml
from tomlkit.toml_document import TOMLDocument

from update_toml.exceptions.file_not_loaded_exception import FileNotLoadedException


class TOMLFile:
    def __init__(self, file_path: str | Path = "pyproject.toml") -> None:
        self._file_path = file_path
        self._contents: TOMLDocument | None = None
        self._use_crlf = False

    def load(self) -> None:
        with open(self._file_path, encoding="utf-8", newline="") as f:
            self._contents = toml.load(f)
            self._use_crlf = f.newlines == "\r\n"

    def _document(self) -> TOMLDocument:
        if self._contents is None:
            raise FileNotLoadedException("load has not yet been called")
        return self._contents

    @staticmethod
    def _parts(path: str) -> list[str]:
        parts = path.split(".")
        if not path or any(not part for part in parts):
            raise ValueError("Path must contain non-empty dot-separated keys")
        return parts

    def to_json(self) -> str:
        return json.dumps(self._document())

    @staticmethod
    def _target(parent: Any, part: str) -> tuple[Any, str | int]:
        # Keep existing quoted keys such as "tags[0]" addressable.
        if part in parent:
            return parent, part
        if part.startswith('"') and part.endswith('"') and "[" in part:
            return parent, part[1:-1]
        # With no matching base key, brackets can only belong to a literal key.
        if part.partition("[")[0] not in parent:
            return parent, part
        match = re.fullmatch(r"([^\[\]]+)((?:\[[0-9]+\])*)", part)
        if not match:
            raise ValueError(f"Invalid array index in '{part}'")
        key: str | int = match[1]
        for index in re.findall(r"[0-9]+", match[2]):
            parent = parent[key]
            key = int(index)
            if not isinstance(parent, list) or key >= len(parent):
                raise KeyError(f"No such array element: {part}")
        return parent, key

    def _walk(self, parts: list[str]) -> Any:
        current: Any = self._document()
        for part in parts:
            if not isinstance(current, MutableMapping):
                raise KeyError(part)
            parent, key = self._target(current, part)
            current = parent[key]
        return current

    def update(self, path: str, new_value: Any) -> None:
        parts = self._parts(path)
        current = self._walk(parts[:-1])
        if not isinstance(current, MutableMapping):
            raise TypeError(f"Parent of '{path}' is not a table")
        parent, key = self._target(current, parts[-1])
        if (
            isinstance(key, int)
            and isinstance(parent[key], MutableMapping)
            and not isinstance(new_value, dict)
        ):
            raise TypeError(f"Expected a table at '{path}'")
        parent[key] = new_value

    def path_exists(self, path: str) -> bool:
        try:
            self.get_value(path)
            return True
        except KeyError:
            return False

    def get_value_safe(self, path: str) -> Any:
        try:
            return self.get_value(path)
        except KeyError:
            return ""

    def get_value(self, path: str) -> Any:
        return self._walk(self._parts(path))

    def save(self) -> None:
        # Serialize before opening the file so serialization errors cannot truncate it.
        contents = toml.dumps(self._document()).encode("utf-8")
        if self._use_crlf:
            # New tables can contain bare LF even when the original used CRLF.
            contents = contents.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        with open(self._file_path, "wb") as f:
            f.write(contents)
