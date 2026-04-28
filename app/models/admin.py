from pydantic import BaseModel, Field


class LoadUpdate(BaseModel):
    cpu: float = Field(ge=0.0, le=1.0)
    memory: float = Field(ge=0.0, le=1.0)
