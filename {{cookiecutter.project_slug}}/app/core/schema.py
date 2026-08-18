"""Base pydantic models shared by every API schema in the project.

Two bases:

* `BaseSchema`     - request bodies and responses. Unknown fields are rejected so
                    a typo in a client payload is an error instead of a silent
                    no-op, and `from_attributes` lets you build responses
                    straight off an ORM instance.
* `PatchSchema`- PATCH bodies. Every field defaults to `UNSET`, so the
                    service layer can tell "field omitted" apart from
                    "field explicitly set to null" via
                    `request.model_dump(exclude_unset=True)`.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import CoreSchema


class _UnsetType(Enum):
    """Sentinel for "the client did not send this field".

    An `Enum` rather than a bare object so that pydantic can serialise it while
    generating the OpenAPI schema. A plain sentinel makes pydantic warn on every
    PATCH model it sees, and the warning is emitted at request time when
    `/openapi.json` is generated, not just at import.
    """

    UNSET = "unset"

    def __bool__(self) -> bool:
        return False

    def __repr__(self) -> str:
        return "UNSET"


# Typed as `Any` on purpose: it is assignable to any annotated field without
# widening that field's type for the reader or for the OpenAPI schema.
UNSET: Any = _UnsetType.UNSET


class BaseSchema(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        extra="forbid",
        use_enum_values=False,
    )


class PatchSchema(BaseSchema):
    """A PATCH body. Combine with `Field(default=UNSET)` on every field."""

    @classmethod
    def __get_pydantic_json_schema__(
        cls, core_schema: CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        # UNSET is an implementation detail; it should not show up in the docs
        # as though it were a real default value a client could send.
        schema = handler(core_schema)
        for prop in schema.get("properties", {}).values():
            if prop.get("default") == _UnsetType.UNSET.value:
                prop.pop("default", None)
        return schema

    def changes(self) -> dict[str, Any]:
        """The fields the client actually sent, ready to hand to an UPDATE."""
        return self.model_dump(exclude_unset=True)


class ErrorDetail(BaseSchema):
    type: str | None = None
    loc: list[str] | None = None
    msg: str


class HTTPExceptionResponse(BaseSchema):
    # Everything the application raises produces the list form. The bare string
    # is what starlette itself returns for a route that does not exist, which no
    # amount of discipline in this codebase changes.
    detail: list[ErrorDetail] | str

