
import pytest

from src.session import UserSession, get_current_user


def test_valid_user_session():
    session = UserSession("USER-001")

    assert get_current_user(session) == "USER-001"


def test_unknown_user_cannot_create_session():
    with pytest.raises(ValueError):
        UserSession("USER-999")


def test_invalid_session_is_rejected():
    with pytest.raises(PermissionError):
        get_current_user("USER-001")
