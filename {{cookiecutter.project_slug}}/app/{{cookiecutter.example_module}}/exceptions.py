from starlette.status import HTTP_404_NOT_FOUND

from app.exceptions import AppException


class {{ cookiecutter.example_model }}NotFoundError(AppException):
    def __init__(self) -> None:
        super().__init__(msg="{{ cookiecutter.example_model }} not found", status_code=HTTP_404_NOT_FOUND)
