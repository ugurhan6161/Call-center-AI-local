"""
Twilio entegrasyonu için webhook'lar
"""
import logging
from fastapi import APIRouter, Request, Response
from fastapi.responses import PlainTextResponse
from twilio.twiml.voice_response import VoiceResponse, Connect, Stream

from app.core.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/voice")
async def twilio_voice_webhook(request: Request) -> Response:
    """Gelen Twilio sesli webhook'unu işle"""
    form_data = await request.form()
    call_sid = form_data.get("CallSid")
    from_number = form_data.get("From")
    to_number = form_data.get("To")
    
    logger.info(f"{from_number} numarasından {to_number} numarasına gelen çağrı: {call_sid}")
    
    # TwiML yanıtı oluştur
    response = VoiceResponse()
    
    # İlk karşılama mesajını söyle
    response.say(
        f"Merhaba, ben {settings.agent_name or 'yapay zeka asistanınız'}. Size nasıl yardımcı olabilirim?",
        voice="Polly.Filiz",
        language="tr-TR"
    )
    
    # WebSocket akışı için bağlan
    connect = Connect()
    stream = Stream(
        url=f"wss://{settings.public_url.replace('http://', '').replace('https://', '')}/api/v1/ws/audio/{call_sid}"
    )
    stream.parameter(name="audioTrack", value="inbound")
    connect.append(stream)
    response.append(connect)
    
    # Çağrıyı canlı tut
    response.pause(length=3600)
    
    return Response(content=str(response), media_type="application/xml")


@router.post("/status")
async def twilio_status_webhook(request: Request) -> Response:
    """Twilio çağrı durum güncellemelerini işle"""
    form_data = await request.form()
    call_sid = form_data.get("CallSid")
    call_status = form_data.get("CallStatus")
    
    logger.info(f"{call_sid} çağrısı durum güncellemesi: {call_status}")
    
    # TODO: Veritabanındaki çağrı kaydını güncelle
    
    return PlainTextResponse("OK")


@router.post("/recording")
async def twilio_recording_webhook(request: Request) -> Response:
    """Twilio kayıt durumunu işle"""
    form_data = await request.form()
    recording_sid = form_data.get("RecordingSid")
    recording_url = form_data.get("RecordingUrl")
    call_sid = form_data.get("CallSid")
    
    logger.info(f"{call_sid} çağrısına ait {recording_sid} kaydı {recording_url} adresinde mevcut")
    
    # TODO: Kayıt URL'sini veritabanında sakla
    
    return PlainTextResponse("OK")
