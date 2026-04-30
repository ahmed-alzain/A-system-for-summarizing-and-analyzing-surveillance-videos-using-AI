from .base_llm import BaseLLMClient


class ClaudeClient(BaseLLMClient):
    def generate(self, prompt: str) -> str:
        raise NotImplementedError("Claude integration is not configured yet.")
