import json
from pathlib import Path
from openai import OpenAI
from models.schemas import ProjectType
from utils import fill_prompt

_PROMPT = (Path(__file__).parent.parent / "prompts" / "intent.txt").read_text()
_CLIENT = OpenAI()


def detect_intent(user_input: str) -> ProjectType:
    prompt = fill_prompt(_PROMPT, user_input=user_input)
    response = _CLIENT.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    data = json.loads(response.choices[0].message.content)
    return ProjectType(data["project_type"])
