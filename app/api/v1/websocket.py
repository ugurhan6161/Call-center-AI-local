"""
Gerçek zamanlı ses akışı için WebSocket işleyicileri
"""
import json
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from typing import Optional

from app.services.call_manager import CallManager
from app.services.telephony.twilio_handler import TwilioVoiceHandler
from app.api.deps import get_call_manager, get_voice_handler
from app.core.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


@router.websocket("/ws/audio/{call_sid}")
async def audio_websocket(
    websocket: WebSocket,
    call_sid: str,
    call_manager: CallManager = Depends(get_call_manager),
    voice_handler: TwilioVoiceHandler = Depends(get_voice_handler)
):
    """Twilio Medya Akışları için WebSocket uç noktası"""
    await websocket.accept()
    logger.info(f"{call_sid} çağrısı için WebSocket bağlandı")
    
    # Oturumu başlat
    voice_handler.sessions[call_sid] = {
        "start_time": __import__("datetime").datetime.now(),
        "conversation": [],
        "audio_buffer": bytearray(),
        "is_speaking": False,
        "last_activity": __import__("datetime").datetime.now(),
    }
    
    stream_sid = None
    
    try:
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            event = data.get("event")
            
            logger.debug(f"Olay alındı: {event}")
            
            if event == "connected":
                logger.info(f"{call_sid} çağrısı için Twilio WebSocket bağlandı")
                
            elif event == "start":
                stream_sid = data.get("streamSid")
                if stream_sid:
                    voice_handler.sessions[call_sid]["stream_sid"] = stream_sid
                    logger.info(f"{call_sid} çağrısı için Twilio akışı {stream_sid} akış kimliği ile başladı")
                    await voice_handler._send_greeting(websocket, call_sid)
                    
            elif event == "media":
                media = data.get("media") or {}
                payload = media.get("payload")
                if payload:
                    logger.debug(f"{call_sid} için ses parçası işleniyor")
                    await voice_handler._process_audio_chunk(
                        websocket,
                        call_sid,
                        payload,
                    )
                    
            elif event == "stop":
                logger.info(f"{call_sid} çağrısı için Twilio akışı durduruldu")
                break
                
    except WebSocketDisconnect:
        logger.info(f"{call_sid} çağrısı için WebSocket bağlantısı kesildi")
    except Exception as e:
        logger.error(f"{call_sid} çağrısında WebSocket hatası: {e}", exc_info=True)
    finally:
        # Oturumu temizle
        if call_sid in voice_handler.sessions:
            del voice_handler.sessions[call_sid]
        await call_manager.end_call(call_sid)
        logger.info(f"{call_sid} çağrısı için WebSocket kapatıldı")


@router.websocket("/ws/client/{session_id}")
async def client_websocket(
    websocket: WebSocket,
    session_id: str
):
    """Web istemcileri için WebSocket uç noktası (gelecek özellik)"""
    await websocket.accept()
    logger.info(f"İstemci WebSocket bağlandı: {session_id}")
    
    try:
        while True:
            # İstemci mesajlarını işle
            data = await websocket.receive_json()
            message_type = data.get("type")
            
            if message_type == "audio":
                # İstemciden gelen sesi işle
                pass
            elif message_type == "control":
                # Kontrol mesajlarını işle
                pass
                
    except WebSocketDisconnect:
        logger.info(f"İstemci WebSocket bağlantısı kesildi: {session_id}")
    except Exception as e:
        logger.error(f"İstemci WebSocket {session_id} hatası: {e}", exc_info=True)
