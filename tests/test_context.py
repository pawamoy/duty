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

"""Tests for the `context` module."""

from __future__ import annotations

import json
import os
import sys
from collections import namedtuple
from pathlib import Path
from typing import Any

import pytest

from duty._internal import context
from duty._internal.decorator import duty
from duty._internal.exceptions import DutyFailure

RunResult = namedtuple("RunResult", "code output")  # noqa: PYI024


def test_allow_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test the `allow_overrides` option.

    Parameters:
        monkeypatch: A Pytest fixture to monkeypatch objects.
    """
    ctx = context.Context({"a": 1}, {"a": 2})
    records = []
    monkeypatch.setattr(context, "failprint_run", lambda _, **opts: RunResult(records.append(opts), ""))
    ctx.run("")
    ctx.run("", allow_overrides=False)
    ctx.run("", allow_overrides=True)
    ctx.run("", allow_overrides=False, a=3)
    assert records[0]["a"] == 2
    assert records[1]["a"] == 1
    assert records[2]["a"] == 2
    assert records[3]["a"] == 3


def test_options_context_manager(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test changing options using the context manager.

    Parameters:
        monkeypatch: A Pytest fixture to monkeypatch objects.
    """
    ctx = context.Context({"a": 1}, {"a": 2})
    records = []
    monkeypatch.setattr(context, "failprint_run", lambda _, **opts: RunResult(records.append(opts), ""))

    with ctx.options(a=3):
        ctx.run("")  # should be overridden by 2
        with ctx.options(a=4, allow_overrides=False):
            ctx.run("")  # should be 4
            ctx.run("", allow_overrides=True)  # should be 2
        ctx.run("", allow_overrides=False)  # should be 3

    assert records[0]["a"] == 2
    assert records[1]["a"] == 4
    assert records[2]["a"] == 2
    assert records[3]["a"] == 3


def test_workdir(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test the `workdir` option.

    Parameters:
        monkeypatch: A Pytest fixture to monkeypatch objects.
    """
    ctx = context.Context({})
    monkeypatch.setattr(context, "failprint_run", lambda _: RunResult(len(Path.cwd().parts), ""))
    records = []
    with pytest.raises(DutyFailure) as failure:
        ctx.run("")
    records.append(failure.value.code)
    with pytest.raises(DutyFailure) as failure:
        ctx.run("", workdir="..")
    records.append(failure.value.code)
    assert records[0] == records[1] + 1


def test_workdir_as_context_manager(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test the `workdir` option as a context manager, and the `cd` context manager.

    Parameters:
        monkeypatch: A Pytest fixture to monkeypatch objects.
    """
    ctx = context.Context({})
    monkeypatch.setattr(context, "failprint_run", lambda _: RunResult(len(Path.cwd().parts), ""))
    records = []
    with pytest.raises(DutyFailure) as failure, ctx.options(workdir=".."):
        ctx.run("")
    records.append(failure.value.code)
    with pytest.raises(DutyFailure) as failure, ctx.cd("../.."):
        ctx.run("")
    records.append(failure.value.code)
    with pytest.raises(DutyFailure) as failure, ctx.cd(".."), ctx.options(workdir="../.."):
        ctx.run("")
    records.append(failure.value.code)
    with pytest.raises(DutyFailure) as failure, ctx.cd("../../.."):
        ctx.run("", workdir="..")
    records.append(failure.value.code)

    base = records[0]

    # If the repository is checked out near the root of the filesystem, the working directory will
    # eventually be the root, so cap the lowest depth at 1.
    expected_depths = [max(1, base - offset) for offset in range(len(records))]
    assert records == expected_depths


@pytest.mark.parametrize("runner", ["callable", "subprocess"])
@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({"extra_env": {"DUTY_TEST_EXISTING": "changed", "DUTY_TEST_NEW": "new"}}, ["changed", "new", "inherited"]),
        ({"env": {"DUTY_TEST_EXISTING": "replacement"}}, ["replacement", None, None]),
        ({"env": {}, "extra_env": {"DUTY_TEST_NEW": "new"}}, [None, "new", None]),
        (
            {"env": {"DUTY_TEST_EXISTING": "replacement"}, "extra_env": {"DUTY_TEST_EXISTING": "extra"}},
            ["extra", None, None],
        ),
        ({"env": {}}, [None, None, None]),
        ({"env": None, "extra_env": None}, ["original", None, "inherited"]),
    ],
)
def test_environment_options(
    monkeypatch: pytest.MonkeyPatch,
    runner: str,
    options: dict[str, Any],
    expected: list[str | None],
) -> None:
    """Apply environment options to both callables and subprocesses, then restore the environment."""
    monkeypatch.setenv("DUTY_TEST_EXISTING", "original")
    monkeypatch.setenv("DUTY_TEST_INHERITED", "inherited")
    monkeypatch.delenv("DUTY_TEST_NEW", raising=False)
    original_env = os.environ.copy()
    ctx = context.Context({"silent": True})

    def read_environment() -> None:
        print(  # noqa: T201
            json.dumps([os.getenv("DUTY_TEST_EXISTING"), os.getenv("DUTY_TEST_NEW"), os.getenv("DUTY_TEST_INHERITED")])
        )

    command = [
        sys.executable,
        "-c",
        'import json, os; print(json.dumps([os.getenv("DUTY_TEST_EXISTING"), os.getenv("DUTY_TEST_NEW"), os.getenv("DUTY_TEST_INHERITED")]))',
    ]

    output = ctx.run(read_environment if runner == "callable" else command, **options)

    assert json.loads(output) == expected
    assert dict(os.environ) == original_env


def test_environment_option_scopes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Replace environment mappings at each option scope without changing the caller's environment."""
    monkeypatch.setenv("DUTY_TEST_EXISTING", "original")
    monkeypatch.delenv("DUTY_TEST_NEW", raising=False)
    ctx = context.Context({"silent": True, "extra_env": {"DUTY_TEST_EXISTING": "default"}})

    def read_environment() -> None:
        print(json.dumps([os.getenv("DUTY_TEST_EXISTING"), os.getenv("DUTY_TEST_NEW")]))  # noqa: T201

    assert json.loads(ctx.run(read_environment)) == ["default", None]

    with ctx.options(extra_env={"DUTY_TEST_EXISTING": "outer"}):
        # Options take effect during runs, and inner mappings replace outer mappings.
        assert os.environ["DUTY_TEST_EXISTING"] == "original"
        assert json.loads(ctx.run(read_environment)) == ["outer", None]
        with ctx.options(extra_env={"DUTY_TEST_NEW": "inner"}):
            assert json.loads(ctx.run(read_environment)) == ["original", "inner"]
            assert json.loads(ctx.run(read_environment, extra_env={"DUTY_TEST_EXISTING": "run"})) == ["run", None]
        assert json.loads(ctx.run(read_environment)) == ["outer", None]

    assert json.loads(ctx.run(read_environment)) == ["default", None]
    assert os.environ["DUTY_TEST_EXISTING"] == "original"
    assert "DUTY_TEST_NEW" not in os.environ


@pytest.mark.parametrize("option", ["env", "extra_env"])
def test_environment_overrides(monkeypatch: pytest.MonkeyPatch, option: str) -> None:
    """Respect forced options and allow_overrides for environment mappings."""
    monkeypatch.setenv("DUTY_TEST_EXISTING", "original")
    ctx = context.Context(
        {"silent": True, option: {"DUTY_TEST_EXISTING": "default"}}, {option: {"DUTY_TEST_EXISTING": "override"}}
    )

    def read_environment() -> None:
        print(os.environ["DUTY_TEST_EXISTING"])  # noqa: T201

    assert ctx.run(read_environment, **{option: {"DUTY_TEST_EXISTING": "run"}}).strip() == "override"
    assert ctx.run(read_environment, allow_overrides=False).strip() == "default"
    assert ctx.run(read_environment, allow_overrides=False, **{option: {"DUTY_TEST_EXISTING": "run"}}).strip() == "run"
    assert os.environ["DUTY_TEST_EXISTING"] == "original"


@pytest.mark.parametrize("error", [ValueError, KeyboardInterrupt])
def test_environment_restored_after_error(monkeypatch: pytest.MonkeyPatch, error: type[BaseException]) -> None:
    """Restore the environment when the runner fails or is interrupted."""
    monkeypatch.setenv("DUTY_TEST_EXISTING", "original")
    original_env = os.environ.copy()
    ctx = context.Context({"extra_env": {"DUTY_TEST_EXISTING": "temporary"}})

    def fail(_: context.CmdType, **options: Any) -> None:  # noqa: ARG001
        assert os.environ["DUTY_TEST_EXISTING"] == "temporary"
        raise error

    monkeypatch.setattr(context, "failprint_run", fail)

    with pytest.raises(DutyFailure if error is KeyboardInterrupt else error):
        ctx.run("")

    assert dict(os.environ) == original_env


def test_environment_restored_after_command_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """Restore the environment after a command returns a failure code."""
    monkeypatch.setenv("DUTY_TEST_EXISTING", "original")
    ctx = context.Context({"silent": True})

    with pytest.raises(DutyFailure):
        ctx.run(lambda: 1, extra_env={"DUTY_TEST_EXISTING": "temporary"})

    assert os.environ["DUTY_TEST_EXISTING"] == "original"


def test_environment_mapping_is_not_modified(monkeypatch: pytest.MonkeyPatch) -> None:
    """Accept os.environ itself and leave caller-owned mappings unchanged."""
    monkeypatch.setenv("DUTY_TEST_EXISTING", "original")
    extra_env = {"DUTY_TEST_EXISTING": "temporary"}
    original_env = os.environ.copy()
    ctx = context.Context({"silent": True})

    ctx.run(lambda: 0, env=os.environ, extra_env=extra_env)

    assert extra_env == {"DUTY_TEST_EXISTING": "temporary"}
    assert dict(os.environ) == original_env


def test_decorator_environment_option(monkeypatch: pytest.MonkeyPatch) -> None:
    """Apply decorator environment options to runs within a duty."""
    monkeypatch.setenv("DUTY_TEST_EXISTING", "original")
    recorded_values = []

    @duty(extra_env={"DUTY_TEST_EXISTING": "decorated"}, silent=True)
    def record_environment(ctx: context.Context) -> None:
        ctx.run(lambda: recorded_values.append(os.environ["DUTY_TEST_EXISTING"]))

    record_environment.run()

    assert recorded_values == ["decorated"]
    assert os.environ["DUTY_TEST_EXISTING"] == "original"
