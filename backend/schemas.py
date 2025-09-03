from pydantic import Field, field_validator, BaseModel
from typing import List

'''
Schemas file defines all the protocols that client and server communicate with.
E.g. When the server wants to broadcast a message, it would use the BroadCastChat
     model to format the response so that clients know how to parse the broadcasted
     messages.
'''

class BaseModelWithValidation(BaseModel):
    @field_validator('type', mode='after', check_fields=False)
    @classmethod
    def is_valid(cls, value: str) -> str:
        if value != cls.__name__:
            raise ValueError(f'{value} is not a valid type')
        return value

class Ping(BaseModelWithValidation):
    type: str = Field("Ping", description="Must be 'ping'")
    data: str


class Pong(BaseModelWithValidation):
    type: str = Field("Pong", description="Fixed 'pong' response")
    echo: str


class ErrorMsg(BaseModelWithValidation):
    type: str = Field("ErrorMsg", description="Error message")
    code: str
    message: str


class Join(BaseModelWithValidation):
    type: str = Field("Join", description="Join a room")
    user_name: str


class User(BaseModelWithValidation):
    type: str = Field("User", description="User info")
    id: str
    name: str


class DirectChat(BaseModelWithValidation):
    type: str = Field("DirectChat", description="Direct User chat")
    from_user: User
    to_user: User
    text: str


class BroadcastChat(BaseModelWithValidation):
    type: str = Field("BroadcastChat", description="Broadcast chat")
    from_user: User
    text: str
