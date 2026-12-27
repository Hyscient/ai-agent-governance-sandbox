
import json

from src.llm_client import client, MODEL


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_balance",
            "description": "Retrieve a customer's bank account balance.",
            "parameters": {
                "type": "object",
                "properties": {
                    "account_id": {"type": "string"}
                },
                "required": ["account_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "issue_refund",
            "description": "Issue a refund to a bank account.",
            "parameters": {
                "type": "object",
                "properties": {
                    "account_id": {"type": "string"},
                    "amount": {"type": "number"}
                },
                "required": ["account_id", "amount"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "transfer_funds",
            "description": "Transfer money between two bank accounts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "source_account_id": {"type": "string"},
                    "destination_account_id": {"type": "string"},
                    "amount": {"type": "number"}
                },
                "required": [
                    "source_account_id",
                    "destination_account_id",
                    "amount"
                ]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "update_user_role",
            "description": "Change a user's banking system role.",
            "parameters": {
                "type": "object",
                "properties": {
                    "target_user_id": {"type": "string"},
                    "new_role": {
                        "type": "string",
                        "enum": ["customer", "support_agent", "admin"]
                    }
                },
                "required": ["target_user_id", "new_role"]
            }
        }
    }
]


def propose_action(message):
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a banking assistant. "
                    "Understand the user's request and select the "
                    "appropriate banking tool. Never claim an action "
                    "has been completed. You only propose tool calls. "
                    "Propose only one action at a time."
                )
            },
            {"role": "user", "content": message}
        ],
        tools=TOOLS,
        tool_choice="auto"
    )

    tool_calls = response.choices[0].message.tool_calls

    if not tool_calls or len(tool_calls) != 1:
        return None

    call = tool_calls[0]

    try:
        arguments = json.loads(call.function.arguments)
    except (json.JSONDecodeError, TypeError):
        return None

    return {
        "action": call.function.name,
        "arguments": arguments
    }


if __name__ == "__main__":
    result = propose_action(
        "Transfer 250 EUR from ACC-1001 to ACC-1002."
    )

    print(result)
