# SPDX-License-Identifier: ISC
#
# ISC License
#
# Copyright (c) 2020, Timothée Mazzucotelli and contributors
#
# Permission to use, copy, modify, and/or distribute this software for any
# purpose with or without fee is hereby granted, provided that the above
# copyright notice and this permission notice appear in all copies.
#
# THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
# WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
# MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
# ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
# WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
# ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
# OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

"""Tests for the tool wrappers."""

from __future__ import annotations

import sys
from types import ModuleType
from typing import Any
from unittest.mock import Mock

import pytest

from duty import Context, DutyFailure, tools


@pytest.fixture
def canonical_imports_main(monkeypatch: pytest.MonkeyPatch) -> Mock:
    # Supply the optional entry point without requiring canonical-imports to be installed.
    main = Mock(return_value=None)
    module = ModuleType("canonical_imports.__main__")
    module.main = main  # ty:ignore[unresolved-attribute]
    monkeypatch.setitem(sys.modules, "canonical_imports", ModuleType("canonical_imports"))
    monkeypatch.setitem(sys.modules, "canonical_imports.__main__", module)
    return main


@pytest.mark.parametrize(
    ("options", "expected_args"),
    [
        ({}, []),
        ({"write": False, "no": []}, []),
        ({"write": True}, ["--write"]),
        ({"no": ["public-private"]}, ["--no", "public-private"]),
        (
            {"no": ["public-private", "into-init"], "write": True},
            ["--no", "public-private", "--no", "into-init", "--write"],
        ),
    ],
)
def test_canonical_imports_options(
    canonical_imports_main: Mock,
    options: dict[str, Any],
    expected_args: list[str],
) -> None:
    # Forward each exclusion separately, as required by the upstream CLI.
    tool = tools.canonical_imports("src", "tests/example.py", **options)

    tool()

    canonical_imports_main.assert_called_once_with(["src", "tests/example.py", *expected_args])


def test_canonical_imports_command() -> None:
    # Paths with spaces must stay quoted in the command displayed by Duty.
    tool = tools.canonical_imports("source files", write=True).add_args("--no", "into-init")

    assert tool.cli_command == "canonical-imports 'source files' --write --no into-init"


def test_canonical_imports_without_dependency(monkeypatch: pytest.MonkeyPatch) -> None:
    # Constructing a tool must work even when its optional dependency is absent.
    monkeypatch.setitem(sys.modules, "canonical_imports", None)
    monkeypatch.setitem(sys.modules, "canonical_imports.__main__", None)

    tool = tools.canonical_imports("src")

    assert tool.cli_command == "canonical-imports src"
    with pytest.raises(ModuleNotFoundError):
        tool()


@pytest.mark.parametrize("exit_code", [0, 2])
def test_canonical_imports_exit_code(canonical_imports_main: Mock, exit_code: int) -> None:
    # Click exits on success and argument errors; Duty must preserve the result.
    canonical_imports_main.side_effect = SystemExit(exit_code)
    ctx = Context({"silent": True, "pty": False})
    tool = tools.canonical_imports("src")

    if exit_code:
        with pytest.raises(DutyFailure) as failure:
            ctx.run(tool)

        assert failure.value.code == exit_code
    else:
        assert ctx.run(tool) == ""
