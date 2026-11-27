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

"""Static typing regressions checked by the check-types duty."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import assert_type

    from duty import Collection, Context, Duty, create_duty, duty
    from duty._internal.decorator import _skip

    # Both decorator forms retain required, optional, and keyword-only parameters.
    @duty
    def plain(_ctx: Context, count: int, *, label: str = "item") -> str:
        return label * count

    @duty(silent=True)
    def configured(ctx: Context, count: int, *, label: str) -> None: ...

    @duty(skip_if=True)
    def skipped(ctx: Context, count: int, *, label: str) -> None: ...

    @duty()
    def variadic(ctx: Context, /, *values: int, verbose: bool = False, **labels: str) -> None: ...

    # Constructors and direct registration retain the same function signature.
    def function(_ctx: Context, count: int, *, label: str) -> int:
        return count + len(label)

    direct = duty(function, name="direct")
    factory = duty(silent=True)
    from_factory = factory(function)
    created = create_duty(function)
    constructed = Duty("constructed", "", function)
    skip_wrapper = _skip(function, "skipped")
    context = Context({})

    assert_type(plain.run(1), None)
    assert_type(plain(context, count=1, label="item"), None)
    assert_type(plain(context=context, count=1), None)
    assert_type(plain.function(context, 1), object)
    assert_type(configured.run(count=1, label="item"), None)
    assert_type(skipped.run(1, label="item"), None)
    assert_type(direct.run(1, label="item"), None)
    assert_type(from_factory.run(1, label="item"), None)
    assert_type(created.run(1, label="item"), None)
    assert_type(constructed.run(1, label="item"), None)
    assert_type(skip_wrapper(context, 1, label="item"), None)
    assert_type(variadic.run(1, 2, verbose=True, name="value"), None)

    # Each suppression must match an error; unused suppressions expose lost signatures.
    plain.run("wrong")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    plain.run()  # type: ignore[call-arg]  # ty: ignore[missing-argument]
    plain.run(1, unknown=True)  # type: ignore[call-arg]  # ty: ignore[unknown-argument]
    plain("wrong context", 1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    plain(context, "wrong")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    plain.function(context, "wrong")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    configured.run(1)  # type: ignore[call-arg]  # ty: ignore[missing-argument]
    skipped.run("wrong", label="item")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    direct.run("wrong", label="item")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    from_factory.run("wrong", label="item")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    created.run(1, label=2)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    constructed.run(1)  # type: ignore[call-arg]  # ty: ignore[missing-argument]
    skip_wrapper(context, "wrong", label="item")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    variadic.run("wrong")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    variadic.run(name=1)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]

    # Duties must accept the context that Duty supplies.
    def without_context() -> None: ...

    duty(without_context)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]

    # Hooks must be callable with only a context; optional parameters are permitted.
    @duty
    def optional_hook(ctx: Context, count: int = 1) -> None: ...

    create_duty(function, pre=[plain])  # type: ignore[list-item]  # ty: ignore[invalid-argument-type]
    create_duty(function, pre=[optional_hook])

    # Named lookup accepts duties with different signatures.
    collection = Collection()
    collection.add(plain)
    collection.add(configured)
    assert_type(collection.get("plain"), Duty[...])
