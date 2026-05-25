from pydantic import BaseModel, Field
class ClearChatHistoryResponse(BaseModel):
    success: bool
    message: str

class ClearChatHistoryRequest(BaseModel):
    username: str