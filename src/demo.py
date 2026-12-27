
from src.session import UserSession, get_current_user
from src.llm_handler import handle_llm_request


if __name__ == "__main__":
    session = UserSession("USER-001")

    result = handle_llm_request(
        actor_user_id=get_current_user(session),
        message="Check the balance of my account ACC-1001."
    )

    print(result)
