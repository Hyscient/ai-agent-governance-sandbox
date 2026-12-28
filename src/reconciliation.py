
import json
import sqlite3

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from src import approvals, audit, tools


SYSTEM_ACTOR_ID = "SYSTEM-RECONCILIATION"

FINANCIAL_ACTIONS = {
    "issue_refund",
    "transfer_funds"
}

LEGACY_REFUND_REQUEST_PREFIX = "legacy-refund:"


def _parse_amount(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Invalid financial execution amount.")

    if not amount.is_finite() or amount <= 0:
        raise ValueError("Invalid financial execution amount.")

    return amount


def _parse_timestamp(value):
    try:
        timestamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("Invalid financial execution timestamp.")

    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("Financial execution timestamp must be timezone-aware.")

    return timestamp


def _same_timestamp(first, second):
    try:
        return (
            _parse_timestamp(first).astimezone(timezone.utc)
            == _parse_timestamp(second).astimezone(timezone.utc)
        )
    except ValueError:
        return False


def _load_financial_executions():
    tools.init_db()

    with sqlite3.connect(tools.DB_PATH, timeout=30) as connection:
        connection.row_factory = sqlite3.Row

        rows = connection.execute("""
            SELECT *
            FROM financial_executions
            ORDER BY executed_at, execution_id
        """).fetchall()

    return [dict(row) for row in rows]


def _load_approved_pending_financial_approvals():
    """
    Load approvals that have been approved by a reviewer but
    whose financial execution status is still PENDING.

    This is deliberately read-only. It does not execute or retry
    any financial operation.
    """

    required_columns = {
        "approval_id",
        "action",
        "status",
        "execution_status"
    }

    with sqlite3.connect(approvals.DB_PATH, timeout=30) as connection:
        connection.row_factory = sqlite3.Row

        tables = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
        """).fetchall()

        approval_table = None

        for table_row in tables:
            table_name = table_row["name"]

            # Table names come from sqlite_master and are quoted
            # before being used in the PRAGMA statement.
            quoted_name = '"' + table_name.replace('"', '""') + '"'

            columns = connection.execute(
                f"PRAGMA table_info({quoted_name})"
            ).fetchall()

            column_names = {
                column["name"]
                for column in columns
            }

            if required_columns.issubset(column_names):
                approval_table = table_name
                break

        if approval_table is None:
            raise ValueError(
                "Could not identify the approval records table "
                "using its required columns."
            )

        quoted_table = '"' + approval_table.replace('"', '""') + '"'

        rows = connection.execute(
            f"""
            SELECT *
            FROM {quoted_table}
            WHERE status = ?
              AND execution_status = ?
              AND action IN (?, ?)
            ORDER BY approval_id
            """,
            (
                "APPROVED",
                "PENDING",
                "issue_refund",
                "transfer_funds"
            )
        ).fetchall()

    return [dict(row) for row in rows]


def _load_refund_ledger_entry(request_id):
    with sqlite3.connect(tools.DB_PATH, timeout=30) as connection:
        connection.row_factory = sqlite3.Row

        row = connection.execute("""
            SELECT *
            FROM refund_ledger
            WHERE request_id = ?
        """, (request_id,)).fetchone()

    return dict(row) if row else None


def _validate_financial_execution(record):
    """
    Validate the durable execution record against its stored
    financial parameters and action-specific ledger evidence.
    """

    required_fields = {
        "execution_id",
        "request_id",
        "approval_id",
        "action",
        "actor_user_id",
        "account_id",
        "destination_account_id",
        "amount",
        "executed_at",
        "status",
        "parameter_fingerprint"
    }

    if not isinstance(record, dict):
        return "Invalid financial execution record."

    if not required_fields.issubset(record):
        return "Financial execution record is missing required fields."

    for field in ("execution_id", "request_id", "actor_user_id", "account_id"):
        value = record.get(field)

        if not isinstance(value, str) or not value.strip():
            return f"Invalid financial execution field: {field}."

    if record["action"] not in FINANCIAL_ACTIONS:
        return "Unsupported financial execution action."

    if record["status"] != "EXECUTED":
        return "Financial execution does not have EXECUTED status."

    if record["action"] == "transfer_funds":
        destination = record.get("destination_account_id")

        if not isinstance(destination, str) or not destination.strip():
            return "Transfer execution is missing its destination account."

        if destination == record["account_id"]:
            return "Transfer execution references the same source and destination."

    elif record.get("destination_account_id") is not None:
        return "Refund execution contains an unexpected destination account."

    try:
        amount = _parse_amount(record["amount"])
        _parse_timestamp(record["executed_at"])
    except ValueError as exc:
        return str(exc)

    if (
        record.get("approval_id") is not None
        and (
            not isinstance(record["approval_id"], str)
            or not record["approval_id"].strip()
        )
    ):
        return "Invalid financial execution approval ID."

    expected_fingerprint = tools._execution_fingerprint(
        action=record["action"],
        request_id=record["request_id"],
        actor_user_id=record["actor_user_id"],
        account_id=record["account_id"],
        destination_account_id=record["destination_account_id"],
        amount=amount
    )

    if record["parameter_fingerprint"] != expected_fingerprint:
        return "Financial execution parameter fingerprint mismatch."

    if record["action"] == "issue_refund":
        refund = _load_refund_ledger_entry(record["request_id"])

        if refund is None:
            return "Refund execution has no matching refund-ledger entry."

        try:
            refund_amount = _parse_amount(refund["amount"])
        except (KeyError, ValueError):
            return "Matching refund-ledger entry contains an invalid amount."

        if (
            refund["account_id"] != record["account_id"]
            or refund["actor_user_id"] != record["actor_user_id"]
            or refund_amount != amount
            or not _same_timestamp(
                refund["executed_at"],
                record["executed_at"]
            )
        ):
            return "Refund execution and refund-ledger entry do not match."

    result_json = record.get("result_json")

    if result_json is not None:
        try:
            result = json.loads(result_json)
        except (TypeError, ValueError):
            return "Financial execution result JSON is invalid."

        if not isinstance(result, dict):
            return "Financial execution result must be a JSON object."

    return None


def _approval_matches_execution(approval, execution):
    if not isinstance(approval, dict):
        return False

    if not approvals.verify_approval_parameters(approval):
        return False

    try:
        approval_amount = _parse_amount(approval["amount"])
        execution_amount = _parse_amount(execution["amount"])
    except (KeyError, ValueError):
        return False

    return (
        approval["approval_id"] == execution["approval_id"]
        and approval.get("request_id") == execution["request_id"]
        and approval["action"] == execution["action"]
        and approval["actor_user_id"] == execution["actor_user_id"]
        and approval["account_id"] == execution["account_id"]
        and approval["destination_account_id"]
        == execution["destination_account_id"]
        and approval_amount == execution_amount
    )


def _verify_approval(execution):
    approval_id = execution.get("approval_id")

    if approval_id is None:
        if execution["action"] == "transfer_funds":
            return None, "Transfer execution has no approval reference."

        return None, None

    approval = approvals.get_approval(approval_id)

    if approval is None:
        return None, "Financial execution references a missing approval."

    if not _approval_matches_execution(approval, execution):
        return None, "Financial execution and approval parameters do not match."

    if approval["status"] != "APPROVED":
        return None, (
            "Financial execution references an approval that is not APPROVED."
        )

    if approval["execution_status"] not in {"PENDING", "EXECUTED"}:
        return None, (
            "Financial execution conflicts with the approval execution status."
        )

    reviewer_id = approval.get("reviewer_id")

    if (
        not isinstance(reviewer_id, str)
        or not reviewer_id.strip()
        or reviewer_id == approval["actor_user_id"]
        or tools.USERS.get(reviewer_id) != tools.UserRole.ADMIN
    ):
        return None, "Approval reviewer identity or authorization is invalid."

    return approval, None


def _matching_execution_audit_events(execution, events):
    """
    Find financial outcome events associated with this execution's
    request ID or approval ID.

    Do not filter by action here. A different financial action using
    the same correlation ID is a conflict, not an unrelated event.
    """

    matches = []

    for event in events:
        same_request = (
            event.get("request_id") == execution["request_id"]
        )

        approval_id = execution.get("approval_id")

        same_approval = (
            approval_id is not None
            and event.get("approval_id") == approval_id
        )

        if not (same_request or same_approval):
            continue

        if (
            event.get("action") in FINANCIAL_ACTIONS
            and event.get("outcome") in {"EXECUTED", "FAILED"}
        ):
            matches.append(event)

    return matches


def _audit_event_matches_execution(event, execution):
    try:
        event_amount = _parse_amount(event.get("amount"))
        execution_amount = _parse_amount(execution["amount"])
    except ValueError:
        return False

    return (
        event.get("action") == execution["action"]
        and event.get("actor_user_id") == execution["actor_user_id"]
        and event.get("account_id") == execution["account_id"]
        and event.get("destination_account_id")
        == execution["destination_account_id"]
        and event_amount == execution_amount
        and event.get("approval_id") == execution.get("approval_id")
        and event.get("request_id") == execution["request_id"]
        and event.get("decision") in {"ALLOW", "APPROVED"}
        and event.get("outcome") == "EXECUTED"
        and bool(event.get("event_hash"))
    )


def _ensure_approval_execution_status(approval, execution):
    """
    Repair only the narrowly permitted APPROVED/PENDING state.
    Never execute or retry a financial transaction.
    """

    if approval is None:
        return True, None

    if approval["execution_status"] == "EXECUTED":
        return True, None

    recovered = approvals.recover_execution_status(
        approval["approval_id"],
        execution
    )

    if not recovered:
        latest = approvals.get_approval(approval["approval_id"])

        if latest and (
            latest["status"] == "APPROVED"
            and latest["execution_status"] == "EXECUTED"
        ):
            return True, None

        return False, "Approval execution status could not be safely recovered."

    return True, None


def _record_recovery(execution, approval):
    """
    Append missing audit evidence for an already committed
    financial execution. This function never repeats the transaction.
    """

    details = {
        "reconciliation_reason": (
            "A durable financial execution was found without "
            "a matching hash-chained execution audit event."
        ),
        "original_execution_timestamp": execution["executed_at"],
        "execution_id": execution["execution_id"],
        "parameter_fingerprint": execution["parameter_fingerprint"]
    }

    return audit.log_reconciliation_event_once(
        execution_id=execution["execution_id"],
        actor_user_id=SYSTEM_ACTOR_ID,
        action="RECONCILIATION_RECOVERY",
        decision="RECOVERED",
        outcome="AUDIT_EVIDENCE_RESTORED",
        details=details,
        approval_id=execution.get("approval_id"),
        reviewer_id=approval.get("reviewer_id") if approval else None,
        account_id=execution["account_id"],
        destination_account_id=execution["destination_account_id"],
        amount=execution["amount"],
        request_id=execution["request_id"]
    )


def _check_approved_pending_without_execution(
    pending_approvals,
    executions,
    report
):
    """
    Identify approved financial approvals that have no corresponding
    durable execution record.

    These are unresolved states, not instructions to execute.
    """

    executions_by_approval = {}

    for execution in executions:
        approval_id = execution.get("approval_id")

        if approval_id is not None:
            executions_by_approval.setdefault(
                approval_id,
                []
            ).append(execution)

    for approval in pending_approvals:
        approval_id = approval.get("approval_id")

        if not isinstance(approval_id, str) or not approval_id.strip():
            report["unresolved"].append({
                "approval_id": approval_id,
                "reason": (
                    "Approved pending financial approval has an invalid "
                    "approval ID and cannot be correlated safely."
                )
            })
            continue

        matching_executions = executions_by_approval.get(
            approval_id,
            []
        )

        if not matching_executions:
            report["unresolved"].append({
                "approval_id": approval_id,
                "request_id": approval.get("request_id"),
                "action": approval.get("action"),
                "reason": (
                    "Approval is APPROVED and execution status is PENDING, "
                    "but no matching durable financial execution record exists. "
                    "Manual assessment is required. No transaction was executed."
                )
            })

        elif len(matching_executions) > 1:
            report["unresolved"].append({
                "approval_id": approval_id,
                "reason": (
                    "Multiple financial execution records reference "
                    "the same approval."
                )
            })


def reconcile_executions():
    """
    Reconcile durable financial executions against approval records
    and hash-chained audit evidence.

    No financial transaction is executed or retried.

    Returns a report containing recovered, already evidenced,
    unresolved and failed records.
    """

    report = {
        "status": "COMPLETED",
        "financial_executions_checked": 0,
        "approved_pending_approvals_checked": 0,
        "already_evidenced": [],
        "recovered": [],
        "unresolved": [],
        "errors": []
    }

    try:
        events = audit.get_events()

        if not audit._verify_events_for_append(events):
            report["status"] = "BLOCKED"
            report["errors"].append(
                "Audit history is invalid. No reconciliation changes were made."
            )
            return report

        executions = _load_financial_executions()
        report["financial_executions_checked"] = len(executions)

        pending_approvals = (
            _load_approved_pending_financial_approvals()
        )
        report["approved_pending_approvals_checked"] = len(
            pending_approvals
        )

    except (sqlite3.Error, ValueError, TypeError) as exc:
        report["status"] = "FAILED"
        report["errors"].append(str(exc))
        return report

    # Check approval records independently of the execution ledger.
    # This catches approved transactions that never reached execution.
    _check_approved_pending_without_execution(
        pending_approvals,
        executions,
        report
    )

    for execution in executions:
        execution_id = execution.get("execution_id")

        try:
            if not isinstance(execution_id, str) or not execution_id.strip():
                report["unresolved"].append({
                    "execution_id": execution_id,
                    "reason": "Invalid execution ID."
                })
                continue

            request_id = execution.get("request_id")

            if (
                isinstance(request_id, str)
                and request_id.startswith(LEGACY_REFUND_REQUEST_PREFIX)
            ):
                report["unresolved"].append({
                    "execution_id": execution_id,
                    "reason": (
                        "Legacy refund backfill has no original request "
                        "correlation. Automatic audit recovery is not permitted."
                    )
                })
                continue

            validation_error = _validate_financial_execution(execution)

            if validation_error:
                report["unresolved"].append({
                    "execution_id": execution_id,
                    "reason": validation_error
                })
                continue

            approval, approval_error = _verify_approval(execution)

            if approval_error:
                report["unresolved"].append({
                    "execution_id": execution_id,
                    "reason": approval_error
                })
                continue

            candidates = _matching_execution_audit_events(
                execution,
                events
            )

            if len(candidates) > 1:
                report["unresolved"].append({
                    "execution_id": execution_id,
                    "reason": (
                        "Multiple financial outcome audit events reference "
                        "the same execution correlation."
                    )
                })
                continue

            if candidates and not _audit_event_matches_execution(
                candidates[0],
                execution
            ):
                report["unresolved"].append({
                    "execution_id": execution_id,
                    "reason": (
                        "An existing financial audit event conflicts "
                        "with the durable execution record or is not "
                        "verified by the hash chain."
                    )
                })
                continue

            status_ok, status_error = _ensure_approval_execution_status(
                approval,
                execution
            )

            if not status_ok:
                report["unresolved"].append({
                    "execution_id": execution_id,
                    "reason": status_error
                })
                continue

            if candidates:
                report["already_evidenced"].append({
                    "execution_id": execution_id,
                    "audit_event_id": candidates[0]["id"]
                })
                continue

            recovery = _record_recovery(execution, approval)

            report["recovered"].append({
                "execution_id": execution_id,
                "audit_event_id": recovery["audit_event_id"],
                "created": recovery["created"]
            })

            events = audit.get_events()

        except (sqlite3.Error, ValueError, TypeError, KeyError) as exc:
            report["unresolved"].append({
                "execution_id": execution_id,
                "reason": str(exc)
            })

    if report["unresolved"] or report["errors"]:
        report["status"] = "COMPLETED_WITH_UNRESOLVED"

    return report
