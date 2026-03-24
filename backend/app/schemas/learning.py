from pydantic import BaseModel


class ProgressUpdate(BaseModel):
    verb_id: int
    correct: bool