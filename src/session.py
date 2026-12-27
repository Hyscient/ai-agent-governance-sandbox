
from dataclasses import dataclass

from src.tools import USERS


@dataclass(frozen=True)
class UserSession:
    user_id: str

    def __post_init__(self):
        if not isinstance(self.user_id, str) or self.user_id not in USERS:
            raise ValueError("Unknown user.")


def get_current_user(session):
    if not isinstance(session, UserSession):
        raise PermissionError("Invalid user session.")

    if session.user_id not in USERS:
        raise PermissionError("Session user is no longer valid.")

    return session.user_id
