"""Local development launcher.

Note: Because the `app/` package shadows `app.py` during imports, use
`uvicorn app.main:app` for ASGI servers or run `python app.py` directly.
"""
import os

if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    reload_enabled = os.getenv("DEBUG", "true").lower() in ("1", "true", "yes")
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=reload_enabled)
