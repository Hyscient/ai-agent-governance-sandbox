
from src.session import UserSession, get_current_user
from src.llm_handler import handle_llm_request


def main():
    session = UserSession("USER-001")
    actor_user_id = get_current_user(session)

    result = handle_llm_request(
        actor_user_id=actor_user_id,
        message="Check the balance of my account ACC-1001."
    )

    print("\nGoverned AI Agent Result")
    print("========================")
    print(f"Decision: {result.get('decision', 'ERROR')}")
    print(f"Details: {result}")


if __name__ == "__main__":
    main()
