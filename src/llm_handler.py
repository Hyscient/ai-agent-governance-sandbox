
from src import llm_agent, llm_executor


def handle_llm_request(actor_user_id, message):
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

    result = llm_executor.execute_proposal(
        actor_user_id=actor_user_id,
        proposal=proposal
    )

    if not isinstance(result, dict) or "decision" not in result:
        return {
            "decision": "ERROR",
            "message": "Invalid governance response."
        }

    return {
        "proposed_action": proposal["action"],
        "decision": result["decision"],
        "result": result
    }
