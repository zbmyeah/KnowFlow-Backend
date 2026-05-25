from pydantic import BaseModel

class ForgotPasswordRequest(BaseModel):
    username: str
    has_notes: bool
    note_name: str = ''

class ForgotPasswordResponse(BaseModel):
    success: bool
    message: str