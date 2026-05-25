from pydantic import BaseModel
from typing import List
class DeletePolishedDocxFileRequest(BaseModel):
    username: str
    filenames: List[str]
class DeletePolishedDocxFileResponse(BaseModel):
    success: bool
    message: str