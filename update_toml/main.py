import json
import math
import sys

import tomlkit
from tomlkit.exceptions import TOMLKitError
from tomlkit.items import AoT

from update_toml.cli_input_handler import CLIInputHandler
from update_toml.toml_file import TOMLFile


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Expected a finite JSON number, got {value}")
    return number


def _array_value(value: str, current: list) -> list:
    items = json.loads(value, parse_float=_finite_float, parse_constant=_finite_float)
    if not isinstance(items, list):
        raise TypeError("Expected a JSON array")
    if isinstance(current, AoT):
        return items
    # Keep arrays of objects inline instead of converting them to [[tables]].
    result = tomlkit.array()
    result.extend(items)
    return result


def main() -> None:
    args = CLIInputHandler().parse()
    try:
        toml_file = TOMLFile(args.toml_path)
        toml_file.load()
        if args.command == "update":
            assert args.value is not None  # argparse requires --value
            current = toml_file.get_value_safe(args.path)
            if isinstance(current, list):
                toml_file.update(args.path, _array_value(args.value, current))
            else:
                toml_file.update(args.path, args.value)
            toml_file.save()
        elif args.command == "exists":
            print(toml_file.path_exists(args.path))
        else:
            print(toml_file.get_value_safe(args.path))
    except (OSError, TOMLKitError, KeyError, ValueError, TypeError) as error:
        print(f"update-toml: error: {error}", file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
