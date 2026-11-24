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

from typing import Literal

from duty._internal.tools._base import Tool


class canonical_imports(Tool):  # noqa: N801
    """Call [canonical-imports](https://github.com/15r10nk/canonical-imports)."""

    cli_name = "canonical-imports"
    """The name of the executable on PATH."""

    def __init__(
        self,
        *paths: str,
        no: list[Literal["public-private", "into-init"]] | None = None,
        write: bool | None = None,
    ) -> None:
        """Run `canonical-imports`.

        Parameters:
            paths: Python files or directories to scan for Python files.
            no: Import changes to prevent: `public-private` prevents changes from public to private imports;
                `into-init` prevents following imports into `__init__.py` files.
            write: Write changed imports to files instead of showing a preview.
        """
        cli_args = list(paths)

        if no:
            for exclusion in no:
                cli_args.append("--no")
                cli_args.append(exclusion)

        if write:
            cli_args.append("--write")

        super().__init__(cli_args)

    def __call__(self) -> None:
        """Run the command."""
        from canonical_imports.__main__ import main  # noqa: PLC0415  # ty:ignore[unresolved-import]

        main(self.cli_args)
