from app.server import create_app
from fastapi.middleware.cors import CORSMiddleware


app = create_app()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],    # 也可以具体写 ["https://api.knowflow.dpdns.org"]
    allow_methods=["*"],
    allow_headers=["*"],
)

