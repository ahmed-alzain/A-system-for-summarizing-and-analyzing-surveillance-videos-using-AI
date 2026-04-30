from pydantic import BaseModel


class AIJobMetadata(BaseModel):
    feature: str
    status: str
