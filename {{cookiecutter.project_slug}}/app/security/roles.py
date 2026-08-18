from enum import StrEnum


class Role(StrEnum):
    """Roles carried in the JWT and checked by `require_roles`."""

    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"
