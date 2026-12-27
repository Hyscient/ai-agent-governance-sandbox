
import pytest

from src.session import UserSession, get_current_user


def test_valid_user_session():
    session = UserSession("USER-001")

    assert get_current_user(session) == "USER-001"


def test_unknown_user_cannot_create_session():
    with pytest.raises(ValueError):
        UserSession("USER-999")


@pytest.mark.parametrize(
    "user_id",
    ["", " ", None, 123, [], {}]
)
def test_invalid_user_id_cannot_create_session(user_id):
    with pytest.raises((ValueError, TypeError)):
        UserSession(user_id)


def test_invalid_session_is_rejected():
    with pytest.raises(PermissionError):
        get_current_user("USER-001")


def test_none_session_is_rejected():
    with pytest.raises(PermissionError):
        get_current_user(None)


def test_two_users_have_separate_sessions():
    session_one = UserSession("USER-001")
    session_two = UserSession("USER-002")

    assert get_current_user(session_one) == "USER-001"
    assert get_current_user(session_two) == "USER-002"
    assert session_one is not session_two


def test_session_identity_cannot_be_modified():
    session = UserSession("USER-001")

    with pytest.raises((AttributeError, TypeError)):
        session.user_id = "USER-002"

    assert get_current_user(session) == "USER-001"
