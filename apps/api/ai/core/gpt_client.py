from .base_llm import BaseLLMClient


class GPTClient(BaseLLMClient):
    def generate(self, prompt: str) -> str:
        raise NotImplementedError("GPT integration is not configured yet.")
