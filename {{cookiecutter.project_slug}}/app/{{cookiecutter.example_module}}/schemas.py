"""Request and response schemas for the {{ cookiecutter.example_module }} domain."""

from __future__ import annotations

from pydantic import Field

from app.core.database.base import {{ cookiecutter.example_model }}Id
from app.core.schema import UNSET, BaseSchema, PatchSchema
from app.types import String255, String1024

from .models import {{ cookiecutter.example_model }}


class Create{{ cookiecutter.example_model }}Request(BaseSchema):
    name: String255 = Field(..., description="Name, unique per owner.")
    description: String1024 | None = Field(default=None, description="Free text description.")
    quantity: int = Field(default=0, ge=0, description="How many are on hand.")


class Update{{ cookiecutter.example_model }}Request(PatchSchema):
    """Every field defaults to UNSET, so omitting one leaves the column alone."""

    name: String255 = Field(default=UNSET, description="Name, unique per owner.")
    description: String1024 | None = Field(default=UNSET, description="Free text description.")
    quantity: int = Field(default=UNSET, ge=0, description="How many are on hand.")
    is_active: bool = Field(default=UNSET, description="Whether the record is active.")


class {{ cookiecutter.example_model }}Filters(BaseSchema):
    is_active: bool | None = None
    name_contains: String255 | None = None


class {{ cookiecutter.example_model }}Response(BaseSchema):
    id: {{ cookiecutter.example_model }}Id
    name: String255
    description: String1024 | None
    quantity: int
    is_active: bool

    @classmethod
    def from_orm(cls, instance: {{ cookiecutter.example_model }}) -> {{ cookiecutter.example_model }}Response:
        # Written out rather than `model_validate`: the response contract stays
        # explicit, so adding a column to the model never silently leaks it.
        return cls(
            id=instance.id,
            name=instance.name,
            description=instance.description,
            quantity=instance.quantity,
            is_active=instance.is_active,
        )
