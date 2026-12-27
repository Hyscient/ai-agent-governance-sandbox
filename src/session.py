
from src.tools import USERS


class UserSession:
    def __init__(self, user_id):
        if user_id not in USERS:
            raise ValueError("Unknown user.")

        self.user_id = user_id


def get_current_user(session):
    if not isinstance(session, UserSession):
        raise PermissionError("Invalid user session.")

    return session.user_id
