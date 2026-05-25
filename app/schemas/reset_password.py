from pydantic import BaseModel

class ResetPasswordRequest(BaseModel):
    username: str
    pwd: str

class ResetPasswordResponse(BaseModel):
    success: bool
    message: str