class ConversationStore:
    def __init__(self):
        self._store = {}

    def save(self, key: str, value: dict) -> None:
        self._store[key] = value

    def get(self, key: str) -> dict | None:
        return self._store.get(key)
