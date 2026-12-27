from pydantic import BaseModel, Field


class Place(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Revision(BaseModel):
    place: Place | None = None
    kind: str | None = None
    plan: dict
    day: int = Field(ge=0)
    index: int = Field(ge=0)
    action: str
    name: str = Field(default="", max_length=180)


class Previous(BaseModel):
    role: str
    content: str = Field(max_length=12000)


class ChatRequest(BaseModel):
    history: list[Previous] = Field(default_factory=list, max_length=30)
    revision: Revision | None = None
    stream: bool = False
    message: str = Field(min_length=1, max_length=6000)
    conversation_id: str | None = None
