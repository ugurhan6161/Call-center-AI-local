#!/usr/bin/env python3
"""
Çağrı Merkezi Yapay Zeka için Twilio Ses İşleyicisi
Gerçek zamanlı ses işleme, transkripsiyon ve yapay zeka yanıtlarını yönetir
"""

import os
import json
import asyncio
import logging
import aiohttp
import websockets
import base64
import time
import numpy as np
from typing import Optional, Dict, Any, List
from datetime import datetime
from twilio.twiml.voice_response import VoiceResponse, Stream, Say, Gather
from dotenv import load_dotenv

# Local audio processing (Whisper-tiny STT + Kokoro TTS)
from app.services.audio_processor import AudioProcessor

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)  # Temporarily set to DEBUG for troubleshooting

class TwilioVoiceHandler:
    """Handles real-time voice processing for Twilio calls"""

    def __init__(self):
        """Initialize the voice handler with service configurations"""
        # Twilio settings
        self.account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        self.auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        self.phone_number = os.getenv('TWILIO_PHONE_NUMBER')

        # Service URLs (LLM only; STT/TTS are handled locally via AudioProcessor)
        self.whisper_url = os.getenv('WHISPER_URL', 'http://localhost:9000')
        self.piper_host = os.getenv('PIPER_HOST', 'localhost')
        self.piper_port = int(os.getenv('PIPER_PORT', '10200'))
        self.ollama_host = os.getenv('OLLAMA_HOST', 'http://localhost:11434')

        # Model settings (LLM only; STT/TTS model config lives in AudioProcessor)
        self.whisper_model = os.getenv('WHISPER_MODEL', 'base')
        self.whisper_language = os.getenv('WHISPER_LANGUAGE', 'en')
        self.ollama_model = os.getenv('OLLAMA_MODEL', 'llama3.2:3b')
        self.piper_voice = os.getenv('PIPER_VOICE', 'en_US-amy-medium')

        # Audio settings
        self.sample_rate = int(os.getenv('AUDIO_SAMPLE_RATE', '8000'))
        self.channels = int(os.getenv('AUDIO_CHANNELS', '1'))
        self.chunk_size = int(os.getenv('AUDIO_CHUNK_SIZE', '320'))
        self.silence_threshold = int(os.getenv('AUDIO_SILENCE_THRESHOLD', '10'))

        # Agent settings
        self.agent_name = os.getenv('AGENT_NAME', 'Yapay Zeka')
        self.company_name = os.getenv('COMPANY_NAME', 'Yapay Zeka Destek Merkezi')
        self.personality = os.getenv('AGENT_PERSONALITY', 'profesyonel, yardımsever, empatik')

        # Conversation settings
        self.context_turns = int(os.getenv('CONVERSATION_CONTEXT_TURNS', '3'))
        self.max_duration = int(os.getenv('MAX_CALL_DURATION', '3600'))

        # Active sessions
        self.sessions: Dict[str, Dict[str, Any]] = {}

        # Local audio processor (Whisper-tiny STT + Kokoro TTS)
        self.audio_processor = AudioProcessor()

        logger.info("Twilio Ses İşleyicisi başlatıldı")

    async def create_stream_response(self, call_sid: str) -> str:
        """Create a TwiML response with media streaming"""
        response = VoiceResponse()

        # Initial greeting – use a Twilio-supported voice (do NOT derive from agent name)
        response.say(
            f"Merhaba, ben {self.agent_name}, {self.company_name}'den. Size nasıl yardımcı olabilirim?",
            voice="Polly.Filiz",
            language="tr-TR",
        )

        # Build a valid WebSocket URL for Twilio Media Streams
        public_url = os.getenv("PUBLIC_URL", "localhost:8000")
        # Strip any scheme if the env mistakenly includes http/https
        public_url = public_url.replace("https://", "").replace("http://", "").strip("/")

        # Start media stream for real-time audio processing.
        # Use Twilio-recommended structure: <Connect><Stream>...</Stream></Connect>
        from twilio.twiml.voice_response import Connect  # local import to avoid unused when not used

        connect = Connect()
        stream = Stream(url=f"wss://{public_url}/ws/audio/{call_sid}")
        stream.parameter(name="audioTrack", value="inbound")
        connect.append(stream)
        response.append(connect)

        # Optional: keep the call alive in case stream disconnects
        response.pause(length=self.max_duration)

        return str(response)

    async def handle_audio_stream(self, websocket, path):
        """Twilio'dan gelen WebSocket ses akışını işle"""
        call_sid = path.split('/')[-1]
        logger.info(f"Çağrı için ses akışı bağlandı: {call_sid}")

        # Initialize session
        self.sessions[call_sid] = {
            'start_time': datetime.now(),
            'conversation': [],
            'audio_buffer': bytearray(),
            'is_speaking': False,
            'last_activity': datetime.now()
        }

        try:
            async for message in websocket:
                data = json.loads(message)
                event = data.get('event')

                if event == 'connected':
                    logger.info(f"{call_sid} çağrısı için akış bağlandı")
                    await self._send_greeting(websocket, call_sid)

                elif event == 'media':
                    # Gelen sesi işle
                    await self._process_audio_chunk(
                        websocket,
                        call_sid,
                        data['media']['payload']
                    )

                elif event == 'stop':
                    logger.info(f"{call_sid} çağrısı için akış durduruldu")
                    break

        except Exception as e:
            logger.error(f"{call_sid} için ses akışında hata: {str(e)}")
        finally:
            # Oturumu temizle
            if call_sid in self.sessions:
                del self.sessions[call_sid]
            logger.info(f"Çağrı için ses akışı kapatıldı: {call_sid}")

    async def _process_audio_chunk(self, websocket, call_sid: str, audio_payload: str):
        """Gelen ses parçasını işle - TEST İÇİN BASİTLEŞTİRİLMİŞ"""
        logger.debug(f"_process_audio_chunk {call_sid} için çağrıldı")
        try:
            session = self.sessions.get(call_sid)
            if not session:
                logger.error(f"{call_sid} için oturum bulunamadı")
                logger.error(f"Mevcut oturumlar: {list(self.sessions.keys())}")
                return
            logger.debug(f"{call_sid} için oturum bulundu")

            # Decode audio
            audio_data = base64.b64decode(audio_payload)
            
            # İlk parçayı kaydet
            if not session.get('first_chunk_logged'):
                logger.info(f"İlk ses parçası alındı: {len(audio_data)} bayt, çağrı: {call_sid}")
                session['first_chunk_logged'] = True
            else:
                logger.debug(f"Ses parçası {len(audio_data)} bayt, çağrı: {call_sid}")
        
            # Skip processing if assistant is speaking
            if session.get('is_speaking', False):
                return
                
            # Add to buffer
            session['audio_buffer'].extend(audio_data)
            current_time = time.time()
            
            # Initialize simple timer
            if 'test_timer' not in session:
                session['test_timer'] = current_time
                logger.info(f"{call_sid} çağrısı için zamanlayıcı başlatıldı")
        
            # Process every 3 seconds for testing
            time_elapsed = current_time - session['test_timer']
            buffer_size = len(session['audio_buffer'])
            
            logger.debug(f"Zamanlayıcı kontrolü: geçen={time_elapsed:.1f}s, tampon_boyutu={buffer_size}")
            
            if time_elapsed >= 3.0 and buffer_size >= 16000:  # 3 saniye ve en az 2 saniyelik ses
                logger.info(f"TEST MODU: {time_elapsed:.1f}s sonra işleniyor, tampon: {buffer_size} bayt")
                
                # Reset timer
                session['test_timer'] = current_time
                
                # Extract audio
                audio_to_process = bytes(session['audio_buffer'])
                session['audio_buffer'] = bytearray()
                
                # Mark as speaking
                session['is_speaking'] = True
                
                try:
                    # Check audio energy before sending to Whisper
                    audio_array = np.frombuffer(audio_to_process, dtype=np.uint8)
                    energy = np.mean(np.abs(audio_array.astype(np.float32) - 128))
                    logger.info(f"Ses enerjisi: {energy:.2f}, tampon boyutu: {len(audio_to_process)} bayt")
                    
                    # Whisper'a gönder
                    logger.info(f"Whisper'a {len(audio_to_process)} bayt gönderiliyor")
                    transcript = await self._transcribe_audio(audio_to_process)
                    logger.info(f"Whisper sonucu: '{transcript}'")
                    
                    if transcript and transcript.strip():
                        # Add to conversation
                        session['conversation'].append({
                            'role': 'user',
                            'content': transcript,
                            'timestamp': datetime.now().isoformat()
                        })
                        
                        # Yapay zeka yanıtı al
                        logger.info(f"Şu transkripsiyon için yapay zeka yanıtı alınıyor: '{transcript}'")
                        response = await self._get_ai_response(session['conversation'])
                        
                        if response:
                            # Konuşmaya ekle
                            session['conversation'].append({
                                'role': 'assistant',
                                'content': response,
                                'timestamp': datetime.now().isoformat()
                            })
                            
                            # TTS gönder
                            logger.info(f"TTS yanıtı gönderiliyor: '{response}'")
                            await self._send_speech_response(websocket, call_sid, response)
                            
                            # Wait dynamically based on response length
                            words = len(response.split())
                            wait_time = max(2.0, words / 2.5 + 1.0)
                            logger.debug(f"Yanıt sonrası {wait_time:.1f}s bekleniyor")
                            await asyncio.sleep(wait_time)
                    else:
                        logger.warning("Transkripsiyon alınamadı veya boş")
                        
                except Exception as e:
                    logger.error(f"İşleme hatası: {str(e)}", exc_info=True)
                finally:
                    session['is_speaking'] = False
                    
                return  # Skip all the complex VAD logic
            
            # COMMENTED OUT FOR TESTING - Complex VAD logic below
            return  # Early return for testing
            
            """
        # Initialize tracking variables
        if 'vad_state' not in session:
            session['vad_state'] = {
                'speech_active': False,
                'speech_start_time': None,
                'silence_start_time': None,
                'last_speech_time': None,
                'consecutive_silence_chunks': 0,
                'consecutive_speech_chunks': 0,
                'min_speech_chunks': 5,  # ~0.5 seconds of speech
                'min_silence_chunks': 15  # ~1.5 seconds of silence
            }
            
        vad = session['vad_state']
        
        # Analyze audio chunk for speech/silence
        # Convert μ-law to linear for analysis
        chunk_has_speech = False
        if len(audio_data) >= 80:  # At least 10ms of audio
            # Sample every 10th byte for efficiency
            samples = [abs(b - 128) for b in audio_data[::10]]
            if samples:
                avg_amplitude = sum(samples) / len(samples)
                max_amplitude = max(samples)
                # Dynamic thresholds for better detection
                chunk_has_speech = avg_amplitude > 3 or max_amplitude > 25
        
        # Update VAD state
        if chunk_has_speech:
            vad['consecutive_speech_chunks'] += 1
            vad['consecutive_silence_chunks'] = 0
            vad['last_speech_time'] = current_time
            
            # Start of speech detection
            if not vad['speech_active'] and vad['consecutive_speech_chunks'] >= vad['min_speech_chunks']:
                vad['speech_active'] = True
                vad['speech_start_time'] = current_time
                vad['silence_start_time'] = None
                logger.info(f"Speech started for call {call_sid}")
        else:
            vad['consecutive_silence_chunks'] += 1
            vad['consecutive_speech_chunks'] = 0
            
            # Start silence timer if speech was active
            if vad['speech_active'] and vad['silence_start_time'] is None:
                vad['silence_start_time'] = current_time
                
        # Calculate durations
        buffer_size = len(session['audio_buffer'])
        buffer_duration = buffer_size / 8000.0
        
        # Determine if we should process
        should_process = False
        reason = ""
        
        if vad['speech_active']:
            if vad['consecutive_silence_chunks'] >= vad['min_silence_chunks']:
                # Enough silence after speech
                should_process = True
                reason = "End of speech detected"
            elif buffer_duration >= 7.0:
                # Buffer getting too large
                should_process = True
                reason = "Buffer limit reached"
                
        # Debug logging
        if vad['speech_active'] and vad['consecutive_silence_chunks'] > 0:
            silence_duration = vad['consecutive_silence_chunks'] * 0.1  # approx seconds
            logger.debug(
                f"Call {call_sid} - Buffer: {buffer_duration:.1f}s, "
                f"Silence chunks: {vad['consecutive_silence_chunks']}, "
                f"Silence: {silence_duration:.1f}s"
            )
        
        # Process if conditions are met
        if should_process and buffer_size >= 4000:  # At least 0.5 seconds
            logger.info(f"Processing audio for call {call_sid} - Reason: {reason}")
            
            # Extract audio and reset state
            audio_to_process = bytes(session['audio_buffer'])
            session['audio_buffer'] = bytearray()
            
            # Reset VAD state
            vad['speech_active'] = False
            vad['speech_start_time'] = None
            vad['silence_start_time'] = None
            vad['consecutive_silence_chunks'] = 0
            vad['consecutive_speech_chunks'] = 0
            
            # Mark as speaking to prevent interruptions
            session['is_speaking'] = True
            
            try:
                # Check if audio has enough energy (not just silence)
                # Sample check - convert a portion to check energy
                sample_size = min(1600, len(audio_to_process))  # 0.2 seconds
                if sample_size > 0:
                    samples = [abs(b - 128) for b in audio_to_process[:sample_size]]
                    avg_energy = sum(samples) / len(samples) if samples else 0
                    
                    if avg_energy < 2:
                        logger.warning(f"Audio energy too low ({avg_energy:.2f}), skipping transcription")
                        return
                
                # Send to Whisper for transcription
                logger.debug(f"Sending {len(audio_to_process)} bytes to Whisper (avg energy: {avg_energy:.2f})")
                transcript = await self._transcribe_audio(audio_to_process)
                logger.debug(f"Whisper returned: '{transcript}'")

                if transcript and transcript.strip() and len(transcript.strip()) > 1:
                    logger.info(f"User said: {transcript}")

                    # Add to conversation
                    session['conversation'].append({
                        'role': 'user',
                        'content': transcript,
                        'timestamp': datetime.now().isoformat()
                    })

                    # Get AI response
                    response = await self._get_ai_response(session['conversation'])

                    if response:
                        # Add to conversation
                        session['conversation'].append({
                            'role': 'assistant',
                            'content': response,
                            'timestamp': datetime.now().isoformat()
                        })

                        # Convert to speech and send
                        await self._send_speech_response(websocket, call_sid, response)
                        
                        # Wait for audio to finish playing (estimate based on response length)
                        # Rough estimate: ~150 words per minute = 2.5 words per second
                        words = len(response.split())
                        wait_time = max(2.0, words / 2.5 + 1.0)  # At least 2 seconds
                        await asyncio.sleep(wait_time)
                else:
                    logger.warning(f"No valid transcript from audio of {len(audio_to_process)} bytes")
                        
            finally:
                # Always clear speaking flag
                session['is_speaking'] = False
                
        # Prevent buffer from growing too large
        elif buffer_size > 32000:  # 4 seconds max
            # Keep last 2 seconds
            session['audio_buffer'] = session['audio_buffer'][-16000:]
        """  # End of commented VAD logic
            
        except Exception as e:
            logger.error(f"Ses parçası işlenirken hata: {str(e)}", exc_info=True)

    async def _transcribe_audio(self, audio_data: bytearray) -> Optional[str]:
        """Sesi AudioProcessor aracılığıyla yerel Whisper-tiny ile metne dönüştür."""
        try:
            # Twilio varsayılan olarak μ-law 8kHz ses gönderir; AudioProcessor bunu işlemeyi bilir.
            text = await self.audio_processor.transcribe_audio(
                bytes(audio_data),
                is_ulaw=True,
            )
            return text or None

        except Exception as e:
            logger.error(f"Transkripsiyon hatası: {str(e)}")
            return None

    async def _get_ai_response(self, conversation: List[Dict]) -> Optional[str]:
        """Ollama LLM'den yanıt al"""
        try:
            async with aiohttp.ClientSession() as session:
                # Konuşma bağlamını hazırla
                messages = []

                # Sistem istemi
                messages.append({
                    'role': 'system',
                    'content': f"""Sen {self.company_name}'de müşteri hizmetleri temsilcisi olan {self.agent_name}'sin.
Kişiliğin: {self.personality}

KRİTİK TALİMATLAR:
- Yanıtları ÇOK KISA tut - maksimum 1-2 cümle
- Yalnızca gerektiğinde konuş
- Müşterinin düşüncesini tamamlamasını bekle
- Aşırı açıklama yapma veya uzun konuşma
- "Evet", "Anlıyorum", "Tabii" gibi basit onaylar mükemmeldir
- Ayrıntılı bilgiyi yalnızca sorulduğunda ver
- Az önce söylediğini tekrarlama
- Doğal ve sohbet havasında ol, robotik olma

Unutma: Bu bir telefon görüşmesi. Yalnızca kısa ve doğal yanıtlar ver."""
                })

                # Add recent conversation (limited by context_turns)
                recent_turns = conversation[-self.context_turns * 2:] if len(conversation) > self.context_turns * 2 else conversation
                for turn in recent_turns:
                    messages.append({
                        'role': turn['role'],
                        'content': turn['content']
                    })

                # Get response from Ollama
                async with session.post(
                    f"{self.ollama_host}/api/chat",
                    json={
                        'model': self.ollama_model,
                        'messages': messages,
                        'stream': False,
                        'options': {
                            'temperature': 0.7,
                            'max_tokens': 50,  # Much shorter responses
                            'top_p': 0.9
                        }
                    }
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        # Ollama'nın ne döndürdüğünü görmek için hata ayıklama kaydı
                        logger.debug(f"Ollama yanıtı: {result}")
                        
                        # Farklı yanıt formatlarını işle
                        if isinstance(result.get('message'), dict):
                            return result.get('message', {}).get('content', '').strip()
                        elif isinstance(result.get('message'), str):
                            return result.get('message', '').strip()
                        elif 'response' in result:
                            return result.get('response', '').strip()
                        else:
                            logger.error(f"Beklenmeyen Ollama yanıt formatı: {result}")
                            return "Bunu işlemekte güçlük çekiyorum."
                    else:
                        logger.error(f"Ollama hatası: {response.status}")
                        return None

        except Exception as e:
            logger.error(f"Yapay zeka yanıt hatası: {str(e)}")
            return "Anlamakta güçlük çekiyorum. Lütfen tekrar söyler misiniz?"

    async def _send_speech_response(self, websocket, call_sid: str, text: str):
        """Metni konuşmaya dönüştür (yerel Kokoro) ve WebSocket aracılığıyla gönder."""
        try:
            # AudioProcessor (Kokoro TTS) kullanarak μ-law 8kHz ses üret.
            logger.debug(f"Metin için konuşma sentezleniyor: {text[:50]}...")
            audio_data = await self.audio_processor.synthesize_speech(
                text,
                voice="af_heart",
            )
            logger.debug(f"Ses verisi türü: {type(audio_data)}, uzunluk: {len(audio_data) if audio_data else 0}")

            if audio_data:
                # Send audio to Twilio via WebSocket
                import base64

                # Twilio expects μ-law 8kHz audio
                # Get the stream SID from the session
                session = self.sessions.get(call_sid, {})
                stream_sid = session.get('stream_sid')
                
                if not stream_sid:
                    logger.warning(f"{call_sid} için stream_sid bulunamadı, call_sid yedek olarak kullanılıyor")
                    stream_sid = call_sid
                
                payload = base64.b64encode(audio_data).decode("utf-8")
                message = {
                    "event": "media",
                    "streamSid": stream_sid,
                    "media": {
                        "payload": payload,
                    },
                }

                await websocket.send_text(json.dumps(message))
                logger.info("%s çağrısı için konuşma yanıtı gönderildi", call_sid)
                
                # Send a mark event to know when audio finishes playing
                mark_message = {
                    "event": "mark",
                    "streamSid": stream_sid,
                    "mark": {
                        "name": f"audio_{call_sid}_{len(audio_data)}"
                    }
                }
                await websocket.send_text(json.dumps(mark_message))
                logger.debug(f"{call_sid} çağrısı için işaret olayı gönderildi")

        except Exception as e:
            logger.error(f"Konuşma yanıtı hatası: {str(e)}", exc_info=True)

    async def _text_to_speech(self, text: str) -> Optional[bytes]:
        """
        Geriye dönük uyumlu sarmalayıcı: AudioProcessor tabanlı TTS'ye yönlendir.

        Olası yeniden kullanım için tutuldu; ana akış doğrudan _send_speech_response'ı çağırır.
        """
        try:
            return await self.audio_processor.synthesize_speech(
                text,
                voice="af_heart",
            )
        except Exception as e:
            logger.error(f"TTS hatası: {str(e)}")
            return None

    async def _send_greeting(self, websocket, call_sid: str):
        """İlk karşılama mesajını gönder"""
        greeting = f"Merhaba, ben {self.agent_name}. Size nasıl yardımcı olabilirim?"
        await self._send_speech_response(websocket, call_sid, greeting)

    def handle_gather_input(self, digits: str, call_sid: str) -> str:
        """Kullanıcıdan gelen DTMF girişini işle"""
        response = VoiceResponse()

        # Rakamlara göre işle
        if digits == "1":
            response.say("Satış departmanına bağlanıyorsunuz.", voice='Polly.Filiz', language='tr-TR')
            response.dial("+1234567890")  # Gerçek numara ile değiştirin
        elif digits == "2":
            response.say("Destek departmanına bağlanıyorsunuz.", voice='Polly.Filiz', language='tr-TR')
            response.redirect(f"/ai/agent/{call_sid}")
        elif digits == "3":
            response.say("Bip sesinden sonra mesajınızı bırakabilirsiniz.", voice='Polly.Filiz', language='tr-TR')
            response.record(max_length=60, action="/voicemail/save")
        else:
            response.say("Geçersiz seçenek. Lütfen tekrar deneyin.", voice='Polly.Filiz', language='tr-TR')
            response.redirect("/menu")

        return str(response)

    def create_menu_response(self) -> str:
        """IVR menüsü oluştur"""
        response = VoiceResponse()

        gather = Gather(
            num_digits=1,
            action='/menu/process',
            method='POST',
            timeout=10
        )

        gather.say(
            f"{self.company_name}'e hoş geldiniz. "
            "Satış için 1'e, destek için 2'ye veya mesaj bırakmak için 3'e basın.",
            voice='Polly.Filiz',
            language='tr-TR'
        )

        response.append(gather)

        # If no input, repeat
        response.redirect('/menu')

        return str(response)

    async def get_call_summary(self, call_sid: str) -> Dict[str, Any]:
        """Çağrı oturumunun özetini al"""
        if call_sid not in self.sessions:
            return {'hata': 'Oturum bulunamadı'}

        session = self.sessions[call_sid]

        # Yapay zeka kullanarak özet üret
        summary_prompt = f"""Bu müşteri hizmetleri görüşmesini özetle:

{json.dumps(session['conversation'], indent=2)}

Şunları belirt:
1. Ana sorun/talep
2. Sağlanan çözüm
3. Müşteri duygu durumu
4. Takip gerekli mi (evet/hayır)
"""

        summary = await self._get_ai_response([{
            'role': 'user',
            'content': summary_prompt
        }])

        return {
            'call_sid': call_sid,
            'duration': (datetime.now() - session['start_time']).total_seconds(),
            'turns': len(session['conversation']),
            'summary': summary,
            'conversation': session['conversation']
        }

    def handle_voicemail(self, recording_url: str, call_sid: str) -> str:
        """Sesli posta kaydını işle"""
        response = VoiceResponse()
        response.say(
            "Mesajınız için teşekkürler. En kısa sürede geri döneceğiz.",
            voice='Polly.Filiz',
            language='tr-TR'
        )
        response.hangup()

        # TODO: Sesli postayı işle (transkripsiyon, kaydet, bildir)
        logger.info(f"{call_sid} çağrısı için sesli posta alındı: {recording_url}")

        return str(response)


class CallManager:
    """Çağrı yaşam döngüsünü ve yönlendirmesini yönetir"""

    def __init__(self, voice_handler: TwilioVoiceHandler):
        self.voice_handler = voice_handler
        self.active_calls: Dict[str, Dict[str, Any]] = {}

    async def start_call(self, call_sid: str, from_number: str, to_number: str):
        """Yeni bir çağrı başlat"""
        self.active_calls[call_sid] = {
            'from': from_number,
            'to': to_number,
            'start_time': datetime.now(),
            'status': 'başlatıldı'
        }
        logger.info(f"Çağrı başladı: {call_sid}, {from_number}'den {to_number}'e")

    async def end_call(self, call_sid: str):
        """Çağrıyı sonlandır ve temizle"""
        if call_sid in self.active_calls:
            call_data = self.active_calls[call_sid]
            call_data['end_time'] = datetime.now()
            call_data['status'] = 'tamamlandı'

            # Çağrı özetini al
            summary = await self.voice_handler.get_call_summary(call_sid)

            # TODO: Veritabanına kaydet
            logger.info(f"Çağrı sona erdi: {call_sid}, süre: {summary.get('duration')} saniye")

            # Temizle
            del self.active_calls[call_sid]


if __name__ == "__main__":
    # Test başlatma
    handler = TwilioVoiceHandler()
    manager = CallManager(handler)

    print(f"Ses İşleyicisi başlatıldı: {handler.company_name}")
    print(f"Ajan: {handler.agent_name}")
    print(f"Kullanılan Whisper modeli: {handler.whisper_model}")
    print(f"Kullanılan Ollama modeli: {handler.ollama_model}")
    print(f"Kullanılan Piper sesi: {handler.piper_voice}")