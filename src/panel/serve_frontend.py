"""
Servir o frontend estático via FastAPI.
Em produção, usar nginx ou CDN. Em dev, FastAPI serve direto.
"""

from pathlib import Path
from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter()

FRONTEND_DIR = Path(__file__).parent.parent.parent / "frontend"


@router.get("/")
async def serve_index():
    return FileResponse(FRONTEND_DIR / "index.html")
