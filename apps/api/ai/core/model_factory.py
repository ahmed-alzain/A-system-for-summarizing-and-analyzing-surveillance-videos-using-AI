from .claude_client import ClaudeClient
from .gpt_client import GPTClient
from .local_llm import LocalLLMClient


def build_model_client(provider: str):
    if provider == "gpt":
        return GPTClient()
    if provider == "claude":
        return ClaudeClient()
    if provider == "local":
        return LocalLLMClient()
    raise ValueError(f"Unsupported provider: {provider}")
