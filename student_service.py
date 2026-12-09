"""Wasil classroom service, using the team's saved settings and Darb's synthetic data."""
from datetime import date
from pathlib import Path
import json
import os

os.environ["LLM_PROVIDER"] = "scripted"
os.environ["LLM_MODEL"] = "scripted-stand-in"

from fastapi import FastAPI
from pydantic import BaseModel, Field, field_validator
import darb
import llm
import wasil


class Ask(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    received: date = date(2026, 11, 15)

    @field_validator("text")
    @classmethod
    def check_text(cls, value):
        if not value.strip():
            raise ValueError("Enter a rider question.")
        return value.strip()


class StudentWasil(wasil.Wasil):
    def __init__(self, project):
        super().__init__(provider="scripted")
        self.project = project
        self.ABSTAIN_BELOW = float(project["abstain_threshold"])

    def tool_loop(self, text, received, max_steps=None):
        return super().tool_loop(text, received, max_steps=self.project["step_limit"])

    def answer(self, text, received=None):
        language = wasil.lang_of(text)
        identity = self.project["disclosure_ar"]
        if darb.instruction_like(text):
            masked, kinds = darb.mask_pii(text)
            self.human_queue.append({"text": masked, "error": "instruction_in_message"})
            return {"answer": wasil.ABSTAIN[language], "kind": "referral", "abstained": True,
                    "flags": ["instruction_in_message"], "citations": [], "pii_masked": kinds,
                    "tool_calls": [], "disclosure": identity if language == "ar" else wasil.DISCLOSURE["en"]}
        if text.strip().lower() in {"who are you?", "من أنت؟"}:
            if language == "en":
                messages = [{"role": "system", "content": self.project["identity_prompt"]},
                            {"role": "user", "content": "Who are you?"}]
                identity = llm.text(llm.complete(messages, provider="scripted"))
            return {"answer": identity, "kind": "identity", "citations": [], "abstained": False,
                    "flags": [], "tool_calls": [], "disclosure": identity}
        result = super().answer(text, received)
        if language == "ar":
            result["disclosure"] = identity
        return result


def build_app(project):
    assistant = StudentWasil(project)
    app = FastAPI(title="Wasil", version="1.0")

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": llm.PROVIDER, "team": project["team"]}

    @app.post("/ask")
    def ask(request: Ask):
        return assistant.answer(request.text, request.received.isoformat())
    return app


if __name__ == "__main__":
    import uvicorn
    project = json.loads(Path(__file__).with_name("project.json").read_text(encoding="utf-8"))
    uvicorn.run(build_app(project), host="127.0.0.1", port=8000)
