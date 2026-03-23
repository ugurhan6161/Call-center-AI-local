#!/usr/bin/env python3
"""
Çağrı Merkezi Yapay Zeka için Twilio Köprü Servisi
Twilio API entegrasyonunu ve çağrı yönlendirmeyi yönetir
"""

import os
import logging
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Dial, Say
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TwilioBridge:
    """Bridge between Twilio and local Call Center AI services"""

    def __init__(self):
        """Initialize Twilio client with credentials from environment"""
        self.account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        self.auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        self.phone_number = os.getenv('TWILIO_PHONE_NUMBER')
        self.webhook_url = os.getenv('TWILIO_WEBHOOK_URL')

        if not all([self.account_sid, self.auth_token, self.phone_number]):
            raise ValueError("Ortam değişkenlerinde Twilio kimlik bilgileri eksik")

        self.client = Client(self.account_sid, self.auth_token)
        logger.info(f"Twilio Köprüsü {self.phone_number} numarası ile başlatıldı")

    def make_call(self, to_number, twiml_url=None):
        """Giden çağrı başlat"""
        try:
            call = self.client.calls.create(
                to=to_number,
                from_=self.phone_number,
                # FastAPI sunucumuz /twilio/voice adresini gösterir
                url=twiml_url or f"{self.webhook_url}/twilio/voice",
                method='POST'
            )
            logger.info(f"{to_number} numarasına çağrı başlatıldı, SID: {call.sid}")
            return call.sid
        except Exception as e:
            logger.error(f"Çağrı yapılırken hata: {str(e)}")
            raise

    def send_sms(self, to_number, message):
        """SMS mesajı gönder"""
        try:
            message = self.client.messages.create(
                to=to_number,
                from_=self.phone_number,
                body=message
            )
            logger.info(f"{to_number} numarasına SMS gönderildi, SID: {message.sid}")
            return message.sid
        except Exception as e:
            logger.error(f"SMS gönderilirken hata: {str(e)}")
            raise

    def create_voice_response(self, message=None, action_url=None):
        """TwiML sesli yanıt oluştur"""
        response = VoiceResponse()

        if message:
            response.say(message, voice='Polly.Filiz', language='tr-TR')

        if action_url:
            response.redirect(action_url)

        return str(response)

    def handle_incoming_call(self, from_number, call_sid):
        """Gelen çağrıyı işle"""
        logger.info(f"{from_number} numarasından gelen çağrı işleniyor, SID: {call_sid}")

        response = VoiceResponse()
        response.say(
            f"{os.getenv('COMPANY_NAME', 'Yapay Zeka Destek Merkezi')}'e hoş geldiniz. "
            "Bir temsilciye bağlanırken lütfen bekleyin.",
            voice='Polly.Filiz',
            language='tr-TR'
        )

        # Yapay zeka ajanı uç noktasına bağlan
        response.redirect(f"{self.webhook_url}/ai/agent")

        return str(response)

    def get_call_status(self, call_sid):
        """Çağrı durumunu al"""
        try:
            call = self.client.calls(call_sid).fetch()
            return {
                'status': call.status,
                'duration': call.duration,
                'from': call.from_,
                'to': call.to,
                'direction': call.direction
            }
        except Exception as e:
            logger.error(f"Çağrı durumu alınırken hata: {str(e)}")
            return None

if __name__ == "__main__":
    # Köprüyü test et
    bridge = TwilioBridge()
    print(f"Twilio Köprüsü hazır, numara: {bridge.phone_number}")