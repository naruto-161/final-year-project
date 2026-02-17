import audioop
import sys
sys.modules["audioop"] = audioop

from fastapi import FastAPI
import asyncio
import logging

from app.api.health import router as health_router
from app.config import get_settings
from app.logging import setup_logging
from app.ws import asr_ws  

settings = get_settings()
setup_logging(settings)

app = FastAPI(title=settings.APP_NAME, version="0.1.0")

@app.get("/")
async def root():
    return {"message": "Backend is running"}

app.include_router(health_router)
app.include_router(asr_ws.router)

@app.on_event("startup")
async def load_whisper_model():
    try:
        import whisper  
    except Exception as e:
        logging.error("Failed to import whisper: %s", e)
        return

    model_size = "small"  
    loop = asyncio.get_event_loop()
    try:
        logging.info("Loading Whisper model '%s'...", model_size)
        model = await loop.run_in_executor(None, whisper.load_model, model_size)
        asr_ws.WHISPER_MODEL = model
        logging.info("Whisper model '%s' loaded.", model_size)
    except Exception as e:
        logging.exception("Failed to load Whisper model: %s", e)
