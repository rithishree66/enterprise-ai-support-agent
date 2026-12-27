from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["Open", "In Progress", "Resolved", "Closed"]
Priority = Literal["Critical", "High", "Medium", "Low"]


class Login(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=128)


class ChatRequest(BaseModel):
    message: str = Field(min_length=3, max_length=2000)
    create_ticket: bool = False


class TicketCreate(BaseModel):
    description: str = Field(min_length=10, max_length=4000)


class TicketUpdate(BaseModel):
    status: Status | None = None
    priority: Priority | None = None
    assigned_team: str | None = Field(default=None, max_length=40)


class Decision(BaseModel):
    approve: bool


class Orm(BaseModel):
    model_config = ConfigDict(from_attributes=True)
