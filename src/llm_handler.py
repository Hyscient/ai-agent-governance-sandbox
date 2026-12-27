
from src import llm_agent, llm_executor, tools


SUPPORTED_ACTIONS = {
    "read_balance",
    "issue_refund",
    "transfer_funds",
    "update_user_role"
}


def handle_llm_request(actor_user_id, message):
    if not isinstance(actor_user_id, str) or actor_user_id not in tools.USERS:
        return {
            "decision": "DENY",
            "message": "Unknown user."
        }

    if not isinstance(message, str) or not message.strip():
        return {
            "decision": "DENY",
            "message": "Empty or invalid request."
        }

    try:
        proposal = llm_agent.propose_action(message)
    except Exception:
        return {
            "decision": "ERROR",
            "message": "AI service is currently unavailable."
        }

    if proposal is None:
        return {
            "decision": "NO_ACTION",
            "message": "No banking action was identified."
        }

    if (
        not isinstance(proposal, dict)
        or not isinstance(proposal.get("action"), str)
        or not proposal["action"]
        or not isinstance(proposal.get("arguments"), dict)
    ):
        return {
            "decision": "DENY",
            "message": "Invalid AI proposal."
        }

    if proposal["action"] not in SUPPORTED_ACTIONS:
        return {
            "decision": "DENY",
            "message": "Unsupported AI action."
        }

    try:
        result = llm_executor.execute_proposal(
            actor_user_id=actor_user_id,
            proposal=proposal
        )
    except Exception:
        return {
            "decision": "ERROR",
            "message": "Action processing failed."
        }

    if (
        not isinstance(result, dict)
        or result.get("decision") not in {"ALLOW", "REVIEW", "DENY"}
    ):
        return {
            "decision": "ERROR",
            "message": "Invalid governance response."
        }

    return {
        "proposed_action": proposal["action"],
        "decision": result["decision"],
        "result": result
    }
