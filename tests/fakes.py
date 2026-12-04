"""A stand-in for Gemini. It only replays scripted answers, so it says nothing about real accuracy."""

from schemas import ModelVerdict, ModelVerdictList, Requirement, RequirementList


class FakeLLM:
    def __init__(self, answers, vectors=None):
        self.answers = list(answers)
        self.vectors = vectors or {}
        self.prompts = []

    def generate(self, system, prompt, schema):
        self.prompts.append(prompt)
        answer = self.answers.pop(0)
        assert isinstance(answer, schema)
        return answer

    def embed(self, texts):
        return [next((v for word, v in self.vectors.items() if word in text), [0.0, 1.0]) for text in texts]


def requirements(*pairs):
    return RequirementList(requirements=[Requirement(text=t, importance=i) for t, i in pairs])


def verdicts(*rows):
    return ModelVerdictList(
        verdicts=[
            ModelVerdict(requirement_id=r, verdict=v, line_number=n, quote=q, reason="because") for r, v, n, q in rows
        ]
    )
