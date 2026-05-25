from pydantic import BaseModel, Field


class ImageMeta(BaseModel):
    image_id: str = Field(..., description="Stable image id in the parsed document")
    path: str = Field(..., description="Image output filename")
    dirname: str = Field(..., description="Image output dir")


class ParseResponse(BaseModel):
    markdown: str = Field(..., description="Extracted markdown content")
    images: list[ImageMeta] = Field(default_factory=list, description="Extracted images metadata")



class ParseRequest(BaseModel):
    """JSON body upload (used by Android APK to avoid RN FormData issues)."""
    filename: str = Field(..., description="Original filename with extension")
    content_base64: str = Field(..., description="Base64-encoded file content")
    mime_type: str = Field(default="application/octet-stream", description="File MIME type")
    encoding: str | None = Field(default=None, description="Optional: 'deflate' if base64 content was deflate-compressed before outer base64 encoding")

