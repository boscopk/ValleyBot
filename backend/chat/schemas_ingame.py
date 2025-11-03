from pydantic import BaseModel
from typing import List, Optional

class InventoryItem(BaseModel):
    DisplayName: str
    Stack: int

class PlayerCtx(BaseModel):
    name: Optional[str] = None
    money: Optional[int] = None
    energy: Optional[float] = None
    health: Optional[int] = None
    location: Optional[str] = None
    farm: Optional[str] = None
    season: Optional[str] = None
    weather: Optional[str] = None
    day: Optional[int] = None
    year: Optional[int] = None
    inventory: Optional[List[InventoryItem]] = None

class InGameChatRequest(BaseModel):
    message: str
    player: Optional[PlayerCtx] = None

class InGameChatResponse(BaseModel):
    response: str
