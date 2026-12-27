
import os

from dotenv import load_dotenv
from groq import Groq


load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")
MODEL = "openai/gpt-oss-120b"

if not API_KEY:
    raise RuntimeError(
        "GROQ_API_KEY is missing. Add it to your .env file."
    )

client = Groq(api_key=API_KEY)


def test_connection():
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "user",
                    "content": "Reply with: Connection successful."
                }
            ]
        )

        message = response.choices[0].message.content
        print(message or "The model returned an empty response.")

    except Exception as error:
        print(f"Groq connection failed: {error}")


if __name__ == "__main__":
    test_connection()
