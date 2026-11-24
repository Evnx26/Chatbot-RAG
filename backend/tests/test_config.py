import pytest
from pydantic import ValidationError

from app.config import Settings


def test_jwt_secret_shorter_than_32_chars_is_rejected():
    with pytest.raises(ValidationError, match="minimal 32"):
        Settings(jwt_secret="x" * 31)


def test_jwt_secret_of_32_chars_is_accepted():
    assert Settings(jwt_secret="x" * 32).jwt_secret == "x" * 32


def test_jwt_secret_may_be_unset_for_services_that_do_not_sign_tokens():
    assert Settings(jwt_secret=None).jwt_secret is None
