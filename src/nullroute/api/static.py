"""Static file serving for the compiled React SPA with index.html fallback."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).resolve().parent.parent / "web" / "static"


def mount_spa_static(app: FastAPI, static_dir: Path | None = None) -> None:
    """Mount compiled Vite assets and fallback client-side routes to index.html."""
    target = static_dir or STATIC_DIR
    assets_dir = target / "assets"
    index_file = target / "index.html"

    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False, response_model=None)
    async def spa_fallback(full_path: str) -> FileResponse | JSONResponse:
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        candidate = (target / full_path).resolve()
        if (
            full_path
            and candidate.is_file()
            and target.resolve() in candidate.parents
        ):
            return FileResponse(candidate)
        if index_file.is_file():
            return FileResponse(index_file)
        return JSONResponse(
            {"detail": "Frontend static bundle not built. Run `npm run build` in frontend/."},
            status_code=404,
        )
