from pydantic import Field

from app.core.database.base import UserId
from app.core.schema import BaseSchema


class JwtPayload(BaseSchema):
    """The authenticated caller, as decoded from the bearer token.

    This is what apis receive. It is deliberately *not* the `User` model: an api
    should not need a database round trip to know who is calling.
    """

    user_id: UserId = Field(description="Id of the authenticated user.")
    email: str = Field(description="Email address of the authenticated user.")
    role: str = Field(description="Role of the authenticated user.")

    def to_dict(self) -> dict:
        data = self.model_dump()
        data["user_id"] = str(self.user_id)
        return data
