from starlette.status import HTTP_401_UNAUTHORIZED, HTTP_404_NOT_FOUND

from app.exceptions import AppException


class UserNotFoundError(AppException):
    def __init__(self) -> None:
        super().__init__(msg="User not found", status_code=HTTP_404_NOT_FOUND)


class InvalidLoginError(AppException):
    def __init__(self) -> None:
        # Deliberately the same message for "no such email" and "wrong password",
        # so the endpoint cannot be used to enumerate registered addresses.
        super().__init__(msg="Incorrect email or password", status_code=HTTP_401_UNAUTHORIZED)


class InactiveUserError(AppException):
    def __init__(self) -> None:
        super().__init__(msg="User is not active", status_code=HTTP_401_UNAUTHORIZED)
