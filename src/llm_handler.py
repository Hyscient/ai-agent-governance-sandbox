
from uuid import uuid4

from src import llm_agent, llm_executor, tools
from src.audit import log_event


SUPPORTED_ACTIONS = {
    "read_balance",
    "issue_refund",
    "transfer_funds",
    "update_user_role"
}


def _audit_pre_gateway(
    actor_user_id,
    action,
    request_id,
    reason,
    decision="DENY",
    outcome="PRE_GATEWAY_REJECTED"
):
    """Audit a request rejected or handled before gateway execution."""

    safe_actor = (
        actor_user_id
        if isinstance(actor_user_id, str)
        and actor_user_id in tools.USERS
        else "UNKNOWN"
    )

    log_event(
        actor_user_id=safe_actor,
        action=action,
        decision=decision,
        outcome=outcome,
        details=reason,
        request_id=request_id
    )


def handle_llm_request(actor_user_id, message):
    request_id = str(uuid4())

    if not isinstance(actor_user_id, str) or actor_user_id not in tools.USERS:
        _audit_pre_gateway(
            actor_user_id,
            "request_validation",
            request_id,
            "Unknown or invalid actor."
        )

        return {
            "decision": "DENY",
            "message": "Unknown user.",
            "request_id": request_id
        }

    if not isinstance(message, str) or not message.strip():
        _audit_pre_gateway(
            actor_user_id,
            "request_validation",
            request_id,
            "Empty or invalid request."
        )

        return {
            "decision": "DENY",
            "message": "Empty or invalid request.",
            "request_id": request_id
        }

    try:
        proposal = llm_agent.propose_action(message)

    except llm_agent.ModelRefusalError:
        _audit_pre_gateway(
            actor_user_id,
            "llm_proposal",
            request_id,
            "The model explicitly refused the request.",
            decision="MODEL_REFUSAL",
            outcome="MODEL_REFUSAL"
        )

        return {
            "decision": "MODEL_REFUSAL",
            "message": "The AI model declined to process this request.",
            "request_id": request_id
        }

    except llm_agent.ProposalError:
        _audit_pre_gateway(
            actor_user_id,
            "llm_proposal",
            request_id,
            "The AI model generated an invalid or unsupported proposal."
        )

        return {
            "decision": "DENY",
            "message": "The AI model generated an invalid proposal.",
            "request_id": request_id
        }

    except Exception:
        _audit_pre_gateway(
            actor_user_id,
            "llm_proposal",
            request_id,
            "AI service failed while generating a proposal.",
            decision="ERROR",
            outcome="LLM_ERROR"
        )

        return {
            "decision": "ERROR",
            "message": "AI service is currently unavailable.",
            "request_id": request_id
        }

    if proposal is None:
        _audit_pre_gateway(
            actor_user_id,
            "llm_proposal",
            request_id,
            "No banking action was identified.",
            decision="NO_ACTION",
            outcome="NO_ACTION"
        )

        return {
            "decision": "NO_ACTION",
            "message": "No banking action was identified.",
            "request_id": request_id
        }

    if (
        not isinstance(proposal, dict)
        or not isinstance(proposal.get("action"), str)
        or not proposal["action"]
        or not isinstance(proposal.get("arguments"), dict)
    ):
        _audit_pre_gateway(
            actor_user_id,
            "llm_proposal",
            request_id,
            "Malformed AI proposal."
        )

        return {
            "decision": "DENY",
            "message": "Invalid AI proposal.",
            "request_id": request_id
        }

    if proposal["action"] not in SUPPORTED_ACTIONS:
        _audit_pre_gateway(
            actor_user_id,
            "llm_proposal",
            request_id,
            "Unsupported AI action."
        )

        return {
            "decision": "DENY",
            "message": "Unsupported AI action.",
            "request_id": request_id
        }

    try:
        result = llm_executor.execute_proposal(
            actor_user_id=actor_user_id,
            proposal=proposal,
            request_id=request_id
        )

    except Exception:
        _audit_pre_gateway(
            actor_user_id,
            "action_processing",
            request_id,
            "Action processing failed before a governance response was returned.",
            decision="ERROR",
            outcome="LLM_ERROR"
        )

        return {
            "decision": "ERROR",
            "message": "Action processing failed.",
            "request_id": request_id
        }

    if (
        not isinstance(result, dict)
        or result.get("decision") not in {"ALLOW", "REVIEW", "DENY"}
    ):
        _audit_pre_gateway(
            actor_user_id,
            "action_processing",
            request_id,
            "Invalid governance response.",
            decision="ERROR",
            outcome="LLM_ERROR"
        )

        return {
            "decision": "ERROR",
            "message": "Invalid governance response.",
            "request_id": request_id
        }

    return {
        "proposed_action": proposal["action"],
        "decision": result["decision"],
        "result": result,
        "request_id": request_id
    }
