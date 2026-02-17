from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import asyncio
import json
import tempfile
import os
import logging
import io
from typing import Set, Optional, List
from pydub import AudioSegment

router = APIRouter()
logger = logging.getLogger(__name__)

class ConnectionManager:
    def __init__(self):
        self.active: Set[WebSocket] = set()
        self.lock = asyncio.Lock()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        async with self.lock:
            self.active.add(ws)

    async def disconnect(self, ws: WebSocket):
        async with self.lock:
            self.active.discard(ws)

manager = ConnectionManager()
WHISPER_MODEL = None

def transcode_container_bytes_to_wav_in_memory(input_bytes: bytes, target_sr: int = 16000) -> bytes:
    """
    Blocking function. Decodes raw container bytes (e.g., WebM/Opus) in memory
    and returns the 16kHz mono WAV bytes.
    """
    if not input_bytes:
        return b''
        
    input_file = io.BytesIO(input_bytes)
    
    try:
        audio = AudioSegment.from_file(input_file)
        
        audio = audio.set_frame_rate(target_sr).set_channels(1)
        
        output_file = io.BytesIO()
        audio.export(output_file, format="wav", parameters=["-acodec", "pcm_s16le"])
        
        return output_file.getvalue()
        
    except Exception as e:
        logger.error("Pydub in-memory transcode failed: %s", e)
        raise RuntimeError(f"Audio decoding failed: {e}") from e


class StreamingASR:
    def __init__(self):
        self.transcribed_text: List[str] = []
        self.current_buffer_bytes = bytearray()
        self.eof_received = False

    def add_chunk(self, chunk: bytes):
        self.current_buffer_bytes.extend(chunk)

    def get_combined_bytes(self) -> bytes:
        return bytes(self.current_buffer_bytes)

    def is_empty(self) -> bool:
        return not self.current_buffer_bytes

    def clear_buffer(self):
        self.current_buffer_bytes.clear()

    def get_full_transcription(self, new_partial_text: str) -> str:
        final_text = " ".join(self.transcribed_text)
        if final_text and new_partial_text:
            return final_text + " " + new_partial_text
        return final_text + new_partial_text

    def flush_final_segment(self, result: dict) -> str:
        text = (result.get("text") or "").strip()
        if text.endswith(('.', '?', '!')):
            self.transcribed_text.append(text)
            self.clear_buffer()
            return "" 
        return text 

async def run_whisper_transcribe_in_thread(model, wav_path: str, **transcribe_opts):
    return await asyncio.to_thread(model.transcribe, wav_path, **transcribe_opts)

async def transcription_worker(ws: WebSocket,
                               queue: asyncio.Queue,  
                               model,
                               sample_rate: int = 16000,
                               chunk_interval_s: float = 2.0,
                               transcribe_opts: Optional[dict] = None):

    if transcribe_opts is None:
        transcribe_opts = {"language": None, "task": "transcribe", "verbose": False}

    asr_state = StreamingASR()

    async def flush_and_transcribe(is_final: bool):
        if asr_state.is_empty():
            return

        tmp_wav = None
        current_buffer = asr_state.get_combined_bytes()
        
        try:
            wav_bytes = await asyncio.to_thread(transcode_container_bytes_to_wav_in_memory, current_buffer, sample_rate)
            
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_w:
                tmp_wav = tmp_w.name
                tmp_w.write(wav_bytes)
                tmp_w.flush()

            result = await run_whisper_transcribe_in_thread(model, tmp_wav, **transcribe_opts)
            
            if is_final:
                text = (result.get("text") or "").strip()
                full_text = asr_state.get_full_transcription(text)
                await safe_send_json(ws, {"type": "final", "text": full_text})
                asr_state.clear_buffer()
                asr_state.transcribed_text.clear() 
            else:
                partial_text = asr_state.flush_final_segment(result)
                full_text = asr_state.get_full_transcription(partial_text)
                await safe_send_json(ws, {"type": "partial", "text": full_text})

        except Exception as e:
            logger.exception("Transcription process failed: %s", e)
            await safe_send_json(ws, {"type": "error", "error": f"Transcription failed: {e}"})
        finally:
            if tmp_wav:
                try:
                    os.unlink(tmp_wav)
                except Exception:
                    pass

    try:
        while True:
            while True:
                try:
                    item = queue.get_nowait() 
                    if item is None:
                        asr_state.eof_received = True
                        break
                    if isinstance(item, bytes):
                        asr_state.add_chunk(item)
                except asyncio.QueueEmpty:
                    break

            if asr_state.eof_received:
                if not asr_state.is_empty():
                    await flush_and_transcribe(is_final=True)
                break

            if asr_state.is_empty():
                item = await queue.get()
                queue.task_done()
                if item is None:
                    asr_state.eof_received = True
                elif isinstance(item, bytes):
                    asr_state.add_chunk(item)
                continue
            else:
                try:
                    await asyncio.wait_for(queue.get(), timeout=chunk_interval_s)
                    queue.task_done()
                    continue 
                except asyncio.TimeoutError:
                    await flush_and_transcribe(is_final=False)
                    continue
                
    except asyncio.CancelledError:
        if not asr_state.is_empty():
            await flush_and_transcribe(is_final=True)
        raise
    except Exception as exc:
        logger.exception("transcription_worker unexpected error: %s", exc)
        try:
            await safe_send_json(ws, {"type": "error", "error": str(exc)})
        except Exception:
            pass

async def safe_send_json(ws: WebSocket, obj: dict):
    try:
        await ws.send_text(json.dumps(obj))
    except Exception:
        logger.exception("Failed to send message to client")


@router.websocket("/ws/asr")
async def websocket_asr(ws: WebSocket):
    await manager.connect(ws)
    try:
        model = WHISPER_MODEL
        if model is None:
            await safe_send_json(ws, {"type": "error", "error": "ASR model not loaded on server."})
            await ws.close()
            return

        audio_queue: asyncio.Queue = asyncio.Queue()
        sample_rate = 16000

        worker_task = asyncio.create_task(transcription_worker(ws, audio_queue, model, sample_rate=sample_rate))

        while True:
            try:
                msg = await ws.receive()
                mtype = msg.get("type")
                if mtype == "websocket.receive":
                    if "bytes" in msg and msg["bytes"] is not None:
                        await audio_queue.put(msg["bytes"]) 
                    elif "text" in msg and msg["text"] is not None:
                        text = msg["text"]
                        try:
                            j = json.loads(text)
                        except Exception:
                            continue
                        event = j.get("event")
                        if event == "start":
                            await safe_send_json(ws, {"type": "info", "msg": "start acknowledged", "sample_rate": sample_rate})
                        elif event == "end":
                            await audio_queue.put(None) 
                            await safe_send_json(ws, {"type": "info", "msg": "end acknowledged"})
                elif mtype == "websocket.disconnect":
                    break
            except Exception:
                break

    except WebSocketDisconnect:
        pass
    finally:
        await audio_queue.put(None) 
        
        try:
            if 'worker_task' in locals() and worker_task:
                await asyncio.wait_for(worker_task, timeout=5.0) 
        except Exception:
             if 'worker_task' in locals() and worker_task and not worker_task.done():
                 worker_task.cancel()
                 try:
                     await worker_task 
                 except Exception:
                     pass

        await manager.disconnect(ws)
        try:
            await ws.close()
        except Exception:
            pass