import os
from typing import Optional

from fastapi import FastAPI, Header, HTTPException
from src.poster import run_poster

app = FastAPI(title="IG Auto Poster API")


@app.get("/")
def health():
    return {"ok": True, "service": "ig-auto-poster"}


@app.post("/api/publish")
@app.get("/api/publish")
def publish(authorization: Optional[str] = Header(default=None)):
    # Proteção simples para impedir disparos não autorizados
    cron_secret = os.environ.get("CRON_SECRET")
    if cron_secret and authorization != f"Bearer {cron_secret}":
        raise HTTPException(status_code=401, detail="Unauthorized")

    try:
        result = run_poster()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))