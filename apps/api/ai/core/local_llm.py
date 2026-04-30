from .base_llm import BaseLLMClient


class LocalLLMClient(BaseLLMClient):
    def generate(self, prompt: str) -> str:
        raise NotImplementedError("Local LLM integration is not configured yet.")
