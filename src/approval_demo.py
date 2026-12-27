from decimal import Decimal

from src.gateway import execute_action, review_and_execute
from src.approvals import get_approval
from src.audit import get_events, get_audit_integrity_status


def main():
    print("\nHUMAN APPROVAL AND AUDIT DEMONSTRATION")
    print("=" * 45)

    # Customer requests a simulated transfer.
    request = execute_action(
        action="transfer_funds",
        actor_user_id="USER-001",
        account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("50.00")
    )

    print("\n1. Initial governance decision")
    print(request)

    if request.get("decision") != "REVIEW":
        print("\nExpected REVIEW decision was not returned.")
        print("No approval or execution will be attempted.")
        return

    approval_id = request["approval_id"]

    # A different user, the administrator, rejects the request.
    print("\n2. Administrator review")

    review = review_and_execute(
        approval_id=approval_id,
        reviewer_id="USER-004",
        approved=False
    )

    print(review)

    # Display the final approval record.
    print("\n3. Final approval record")
    print(get_approval(approval_id))

    # Display audit records associated with this request.
    print("\n4. Audit records")

    for event in get_events():
        if event["approval_id"] == approval_id:
            print(event)

    # Check audit-chain integrity.
    print("\n5. Audit integrity")
    print(get_audit_integrity_status())


if __name__ == "__main__":
    main()