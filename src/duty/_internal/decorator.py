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

from __future__ import annotations

import inspect
from functools import wraps
from typing import TYPE_CHECKING, Any, Concatenate, ParamSpec, overload

from duty._internal.collection import Duty, DutyListType

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from duty._internal.context import Context

_P = ParamSpec("_P")


def _skip(func: Callable[Concatenate[Context, _P], object], reason: str) -> Callable[Concatenate[Context, _P], None]:
    @wraps(func)
    def wrapper(ctx: Context, *args: _P.args, **kwargs: _P.kwargs) -> None:  # noqa: ARG001
        ctx.run(lambda: True, title=reason)

    return wrapper


def create_duty(
    func: Callable[Concatenate[Context, _P], object],
    *,
    name: str | None = None,
    aliases: Iterable[str] | None = None,
    pre: DutyListType | None = None,
    post: DutyListType | None = None,
    skip_if: bool = False,
    skip_reason: str | None = None,
    **opts: Any,
) -> Duty[_P]:
    """Register a duty in the collection.

    Parameters:
        func: The callable to register as a duty.
        name: The duty name.
        aliases: A set of aliases for this duty.
        pre: Pre-duties.
        post: Post-duties.
        skip_if: Skip running the duty if the given condition is met.
        skip_reason: Custom message when skipping.
        opts: Options passed to the context.

    Returns:
        The registered duty.
    """
    aliases = set(aliases) if aliases else set()
    name = name or func.__name__  # ty:ignore[missing-attribute]
    dash_name = name.replace("_", "-")
    if name != dash_name:
        aliases.add(name)
        name = dash_name
    description = inspect.getdoc(func) or ""
    if skip_if:
        func = _skip(func, skip_reason or f"{dash_name}: skipped")
    duty = Duty(name, description, func, aliases=aliases, pre=pre, post=post, opts=opts)
    duty.__name__ = name  # ty:ignore[missing-attribute]
    duty.__doc__ = description
    duty.__wrapped__ = func  # ty:ignore[missing-attribute]
    return duty


@overload
def duty(**kwargs: Any) -> Callable[[Callable[Concatenate[Context, _P], object]], Duty[_P]]: ...


@overload
def duty(func: Callable[Concatenate[Context, _P], object], /, **kwargs: Any) -> Duty[_P]: ...


def duty(*args: Any, **kwargs: Any) -> Callable[[Callable[Concatenate[Context, _P], object]], Duty[_P]] | Duty[...]:
    """Decorate a callable to transform it and register it as a duty.

    Parameters:
        args: One callable.
        kwargs: Context options.

    Raises:
        ValueError: When the decorator is misused.

    Examples:
        Decorate a function:

        ```python
        @duty
        def clean(ctx):
            ctx.run("rm -rf build", silent=True)
        ```

        Pass options to the context:

        ```python
        @duty(silent=True)
        def clean(ctx):
            ctx.run("rm -rf build")  # silent=True is implied
        ```

    Returns:
        A duty when used without parentheses, a decorator otherwise.
    """
    if args:
        if len(args) > 1:
            raise ValueError("The duty decorator accepts only one positional argument")
        return create_duty(args[0], **kwargs)

    def decorator(func: Callable[Concatenate[Context, _P], object]) -> Duty[_P]:
        return create_duty(func, **kwargs)

    return decorator
