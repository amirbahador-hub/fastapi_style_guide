"""Constrained scalar types reused across schemas.

Prefer these over repeating `Field(max_length=255)`: the constraint lives in one
place and shows up in the OpenAPI schema everywhere the alias is used.
"""

from __future__ import annotations

from typing import Annotated, TypeAlias

from pydantic import StringConstraints

String255: TypeAlias = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]

String1024: TypeAlias = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=0, max_length=1024)
]
