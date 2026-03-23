# Yerel Çağrı Merkezi Yapay Zeka

Yapay zeka destekli, tamamen yerel çalışan, üretime hazır bir çağrı merkezi çözümü. Bu proje, [Microsoft'un Call Center AI](https://github.com/microsoft/call-center-ai) projesinden ilham alınarak geliştirilmiş olup bulut servislerine bağımlı olmadan tamamen şirket içinde çalışacak şekilde yeniden tasarlanmıştır.

## İçindekiler

- [Genel Bakış](#genel-bakış)
- [Mimari](#mimari)
- [Özellikler](#özellikler)
- [Teknoloji Yığını](#teknoloji-yığını)
- [Gereksinimler](#gereksinimler)
- [Hızlı Kurulum (Tek Komut)](#hızlı-kurulum-tek-komut)
- [Adım Adım Kurulum](#adım-adım-kurulum)
- [Yapılandırma](#yapılandırma)
- [Uygulamayı Çalıştırma](#uygulamayı-çalıştırma)
- [API Kullanımı](#api-kullanımı)
- [İzleme ve Gözlemlenebilirlik](#i̇zleme-ve-gözlemlenebilirlik)
- [Sorun Giderme](#sorun-giderme)
- [Katkıda Bulunma](#katkıda-bulunma)
- [Lisans](#lisans)

---

## Genel Bakış

Yerel Çağrı Merkezi Yapay Zeka, otomatik müşteri hizmetleri aramaları için kurumsal düzeyde, şirket içi bir çözümdür. Azure servislerine dayanan orijinal Microsoft uygulamasının aksine, bu uygulama tamamen yerel altyapıda çalışarak şunları sağlar:

- **Tam Veri Gizliliği**: Tüm işlemler şirket içinde gerçekleşir
- **Maliyet Verimliliği**: İlk kurulumdan sonra bulut servis ücreti yok
- **Düşük Gecikme**: Sesli etkileşimler için 200ms altı yanıt süreleri
- **Özelleştirilebilirlik**: Modeller ve işleme hattı üzerinde tam kontrol

### Microsoft Uygulamasıyla Karşılaştırma

| Özellik | Microsoft Call Center AI | Yerel Çağrı Merkezi Yapay Zeka |
|---------|-------------------------|-------------------------------|
| Konuşmadan Metne | Azure AI Speech | OpenAI Whisper-tiny (yerel) |
| Metinden Konuşmaya | Azure AI Speech | Kokoro TTS (yerel) |
| Büyük Dil Modeli | Azure OpenAI | Ollama (llama3.2:3b) |
| Telefoni | Azure Communication Services | Twilio/Asterisk |
| Altyapı | Azure Container Apps | Docker/Kubernetes |
| Veri Depolama | Azure Cosmos DB | Redis/PostgreSQL |
| Arama | Azure AI Search | Yerel vektör veritabanı |

---

## Mimari

```mermaid
graph TB
    subgraph "Telefoni Katmanı"
        A[PSTN/SIP] -->|Ses| B[Twilio/Asterisk]
    end
    
    subgraph "Uygulama Katmanı"
        B -->|WebSocket| C[FastAPI Sunucusu]
        C --> D[Ses İşleyici]
        D --> E[Whisper STT]
        D --> F[Kokoro TTS]
        C --> G[Konuşma Yöneticisi]
        G --> H[Ollama LLM]
        G --> I[Bağlam Deposu]
    end
    
    subgraph "Veri Katmanı"
        I --> J[Redis Önbellek]
        I --> K[PostgreSQL]
        H --> L[Vektör DB]
    end
    
    subgraph "İzleme"
        M[Prometheus] --> N[Grafana]
        O[OpenTelemetry] --> M
        C --> O
    end
```

---

## Özellikler

### Temel Yetenekler

- **Gerçek Zamanlı Ses İşleme**
  - Uyarlanabilir eşiklerle Ses Aktivite Algılama (VAD)
  - Eko iptali ve gürültü bastırma
  - Otomatik kazanç kontrolü
  - 8kHz μ-law (telefoni) ve 16kHz PCM desteği

- **Doğal Dil Anlama**
  - Bellekli bağlam farkında konuşmalar
  - Çok turlu diyalog yönetimi
  - Niyet tanıma ve varlık çıkarma
  - Birden fazla dil desteği (yapılandırılabilir)

- **Akıllı Yanıt Üretme**
  - Düşük gecikme için akış halinde LLM yanıtları
  - Konuşma geçmişi takibi
  - Bağlama göre dinamik yanıt ayarı
  - Yapılandırılabilir kişilikler ve bilgi tabanları

- **Üretim Özellikleri**
  - Yatay ölçekleme desteği
  - Devre kesiciler ve yeniden deneme mekanizmaları
  - Sağlık kontrolleri ve hazırlık araştırmaları
  - Kapsamlı kayıt ve izleme

---

## Teknoloji Yığını

### Temel Bileşenler

- **Programlama Dili**: Python 3.12+
- **Web Çerçevesi**: WebSocket destekli FastAPI
- **Konuşma Tanıma**: OpenAI Whisper (düşük gecikme için tiny model)
- **Konuşma Sentezi**: Kokoro TTS
- **Dil Modeli**: Ollama ile llama3.2:3b
- **Telefoni**: Twilio API / Asterisk PBX
- **Mesaj Kuyruğu**: Redis Streams
- **Veritabanı**: pgvector ile PostgreSQL 15+
- **Önbellek**: Redis 7+
- **Konteyner Çalışma Zamanı**: Docker 24+
- **Orkestrasyon**: Kubernetes 1.28+ (isteğe bağlı)

### İzleme Yığını

- **Metrikler**: Prometheus + Grafana
- **İzleme**: OpenTelemetry + Jaeger
- **Kayıtlama**: Fluentd + Elasticsearch
- **Uyarılar**: AlertManager

---

## Gereksinimler

### Donanım Gereksinimleri

**Minimum (Geliştirme)**:
- CPU: 8 çekirdek (x86_64 veya ARM64)
- RAM: 16GB
- Depolama: 50GB SSD
- GPU: İsteğe bağlı (Whisper performansını artırır)

**Önerilen (Üretim)**:
- CPU: AVX2 destekli 16+ çekirdek
- RAM: 32GB+
- Depolama: 200GB+ NVMe SSD
- GPU: NVIDIA T4 veya daha iyisi (Whisper hızlandırma için)
- Ağ: 1Gbps+ düşük gecikmeli

### Yazılım Gereksinimleri

- Ubuntu 22.04 LTS veya RHEL 8+
- Docker 24.0+
- Docker Compose 2.20+
- Python 3.12+
- CUDA 12.0+ (GPU hızlandırma kullanılacaksa)

---

## Hızlı Kurulum (Tek Komut)

Aşağıdaki **tek komut** ile tüm sistemi otomatik olarak kurun:

```bash
git clone https://github.com/ugurhan6161/Call-center-AI-local.git
cd Call-center-AI-local
bash install.sh
```

Bu komut sırasıyla şunları yapar:
1. Gereksinimler (Docker, Python) kontrol edilir
2. `.env` yapılandırma dosyası oluşturulur ve gizli anahtarlar otomatik üretilir
3. Python sanal ortamı oluşturulup bağımlılıklar yüklenir
4. Gerekli dizinler oluşturulur
5. Ollama LLM modeli indirilir (varsa)
6. Docker servisleri (Redis, PostgreSQL, Ollama) arka planda başlatılır

> **Not**: Kurulum tamamlandıktan sonra `.env` dosyasını açarak Twilio kimlik bilgilerinizi ekleyin.

---

## Adım Adım Kurulum

### Geliştirme Ortamı

```bash
# 1. Depoyu klonlayın
git clone https://github.com/ugurhan6161/Call-center-AI-local.git
cd Call-center-AI-local

# 2. Yapılandırma dosyasını oluşturun
cp .env.example .env
# .env dosyasını kendi ayarlarınıza göre düzenleyin
nano .env

# 3. Python sanal ortamı oluşturun ve bağımlılıkları yükleyin
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 4. Docker servislerini başlatın
docker compose -f deployments/docker/docker-compose.yml up -d

# 5. Uygulamayı geliştirme modunda başlatın
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Üretim Ortamı

```bash
# 1. Sistem bağımlılıklarını yükleyin
sudo apt update && sudo apt install -y \
    docker.io docker-compose \
    python3.12 python3.12-venv \
    build-essential pkg-config \
    libssl-dev libffi-dev

# 2. Depoyu klonlayın
git clone https://github.com/ugurhan6161/Call-center-AI-local.git
cd Call-center-AI-local

# 3. Sanal ortam oluşturun
python3.12 -m venv .venv
source .venv/bin/activate

# 4. Bağımlılıkları yükleyin
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
pip install -r requirements-prod.txt

# 5. Yapılandırmayı ayarlayın
cp .env.example .env
nano .env  # Zorunlu alanları doldurun

# 6. Docker imajını derleyin ve servisleri başlatın
docker compose -f deployments/docker/docker-compose.prod.yml up -d

# Veya Make ile:
make calistir
```

### Ollama Modeli Kurulumu

LLM servisini yerel olarak çalıştırmak için Ollama'yı kurun:

```bash
# Ollama'yı kurun
curl -fsSL https://ollama.ai/install.sh | sh

# llama3.2:3b modelini indirin (~2GB)
ollama pull llama3.2:3b

# Modelin çalıştığını doğrulayın
ollama run llama3.2:3b "Merhaba, nasılsın?"
```

---

## Yapılandırma

### Ortam Değişkenleri

`.env` dosyasını aşağıdaki ayarlarla oluşturun:

```bash
# Uygulama Ayarları
ENVIRONMENT=production
DEBUG=false
APP_NAME="Çağrı Merkezi Yapay Zeka"
LOG_LEVEL=INFO

# Sunucu Yapılandırması
HOST=0.0.0.0
PORT=8000
PUBLIC_URL=https://alan-adiniz.com

# Güvenlik (Otomatik üretilir veya kendiniz belirleyin)
SECRET_KEY=gizli-anahtariniz
JWT_SECRET_KEY=jwt-gizli-anahtariniz

# Telefoni Yapılandırması
TELEPHONY_PROVIDER=twilio
TWILIO_ACCOUNT_SID=twilio-hesap-sid
TWILIO_AUTH_TOKEN=twilio-auth-token
TWILIO_PHONE_NUMBER=+1234567890
TWILIO_WEBHOOK_URL=https://alan-adiniz.com/api/v1/webhooks/voice

# Yapay Zeka Model Yapılandırması
WHISPER_MODEL=openai/whisper-tiny
WHISPER_DEVICE=cpu          # GPU için: cuda
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
TTS_MODEL=kokoro
TTS_VOICE=af_heart
AGENT_NAME=Yapay Zeka Asistanı

# Veritabanı
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=callcenter
POSTGRES_USER=callcenter_kullanici
POSTGRES_PASSWORD=guvenli-sifre

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_PASSWORD=redis-sifresi

# Ses İşleme
VAD_SENSITIVITY=3           # 1-5, yüksek = daha hassas
MIN_SPEECH_DURATION_MS=250
MAX_SPEECH_DURATION_MS=30000
SILENCE_DURATION_MS=1500

# Performans
MAX_CONCURRENT_CALLS=100
RESPONSE_TIMEOUT_MS=5000

# İzleme
ENABLE_METRICS=true
ENABLE_TRACING=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
```

---

## Uygulamayı Çalıştırma

### Make Komutları ile

```bash
# Geliştirme modunda çalıştır (otomatik yeniden yükleme ile)
make calistir-gelistirme

# Üretim modunda çalıştır
make calistir

# Docker ile çalıştır
make run-docker

# Docker servislerini durdur
make stop-docker
```

### Manuel Çalıştırma

```bash
# Sanal ortamı etkinleştir
source .venv/bin/activate

# Geliştirme sunucusu (--reload ile)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --log-level debug

# Üretim sunucusu (çoklu işçi ile)
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

### Uygulama Erişim Adresleri

Uygulama başlatıldıktan sonra aşağıdaki adreslere erişebilirsiniz:

| Servis | Adres |
|--------|-------|
| API Kök | http://localhost:8000 |
| API Dokümantasyonu | http://localhost:8000/docs |
| Sağlık Kontrolü | http://localhost:8000/api/v1/health |
| Hazırlık Kontrolü | http://localhost:8000/api/v1/ready |
| Prometheus Metrikleri | http://localhost:9090 |
| Grafana Panosu | http://localhost:3000 |

---

## API Kullanımı

### REST API Uç Noktaları

```bash
# Sağlık Kontrolü
GET /api/v1/health

# Yeni Çağrı Başlat
POST /api/v1/calls
{
  "to_number": "+905551234567",
  "from_number": "+905559876543",
  "context": {
    "musteri_id": "123",
    "sebep": "destek"
  }
}

# Çağrı Durumunu Sorgula
GET /api/v1/calls/{cagri_id}

# Çağrıyı Listele
GET /api/v1/calls?limit=10&skip=0

# Çağrıyı Sonlandır
DELETE /api/v1/calls/{cagri_id}

# Çağrı Dökümünü Al
GET /api/v1/calls/{cagri_id}/transcript

# Çağrı Kaydını Al
GET /api/v1/calls/{cagri_id}/recording

# WebSocket Ses Uç Noktası
WS /api/v1/ws/audio/{cagri_id}
```

### WebSocket Protokolü

```javascript
// WebSocket bağlantısı kur
const ws = new WebSocket('wss://alan-adiniz.com/api/v1/ws/audio/cagri123');

// Ses verisi gönder
ws.send(JSON.stringify({
  event: 'media',
  media: {
    payload: 'base64_kodlu_ses',
    timestamp: Date.now()
  }
}));

// Transkripsiyon al
ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  if (data.event === 'transcript') {
    console.log('Kullanıcı dedi:', data.text);
  }
};
```

### Örnek cURL Komutları

```bash
# Sağlık kontrolü yap
curl http://localhost:8000/api/v1/health

# Yeni çağrı başlat
curl -X POST http://localhost:8000/api/v1/calls \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TOKEN" \
  -d '{"to_number": "+905551234567", "from_number": "+905559876543"}'

# Çağrı durumunu sorgula
curl http://localhost:8000/api/v1/calls/CAGRI_ID \
  -H "Authorization: Bearer TOKEN"
```

---

## İzleme ve Gözlemlenebilirlik

### Temel Metrikler

| Metrik | Hedef | Uyarı Eşiği |
|--------|-------|-------------|
| Yanıt Gecikmesi | <200ms | >500ms |
| Transkripsiyon Doğruluğu | >%95 | <%90 |
| Çağrı Başarı Oranı | >%99 | <%95 |
| CPU Kullanımı | <%70 | >%85 |
| Bellek Kullanımı | <%80 | >%90 |

### İzleme Panolarına Erişim

```bash
# İzleme servislerini başlat
make monitoring-up

# Panolara erişim:
# Grafana:    http://localhost:3000  (admin/admin)
# Prometheus: http://localhost:9090
# Jaeger:     http://localhost:16686
```

---

## Sorun Giderme

### Sık Karşılaşılan Sorunlar

**1. Yüksek Gecikme**
- Model yükleme sürelerini kontrol edin
- GPU hızlandırmanın etkin olduğunu doğrulayın (`WHISPER_DEVICE=cuda`)
- Ağ gecikmesini kontrol edin
- CPU kısıtlaması olup olmadığını kontrol edin

**2. Düşük Transkripsiyon Kalitesi**
- Ses kalitesini doğrulayın (minimum 8kHz)
- Arka plan gürültüsünü kontrol edin
- VAD hassasiyetini ayarlayın (`VAD_SENSITIVITY=3`)
- Whisper modelini güncelleyin

**3. Bellek Sızıntısı**
- İşlem bellek kullanımını izleyin
- Kapatılmamış bağlantıları kontrol edin
- Model yükleme/boşaltmayı gözden geçirin

**4. Bağlantı Kopmaları**
- Güvenlik duvarı kurallarını kontrol edin
- WebSocket zaman aşımı ayarlarını doğrulayın
- Proxy yapılandırmalarını gözden geçirin

### Hata Ayıklama Modu

```bash
# Hata ayıklama kaydını etkinleştir
export LOG_LEVEL=DEBUG
export DEBUG=true

# Hata ayıklama ile çalıştır
python -m debugpy --listen 5678 --wait-for-client -m uvicorn app.main:app

# Logları görüntüle
tail -f logs/app.log
```

### Servis Durumu Kontrolleri

```bash
# Tüm Docker servislerini listele
docker compose ps

# Redis bağlantısını test et
docker compose exec redis redis-cli ping

# PostgreSQL bağlantısını test et
docker compose exec postgres psql -U callcenter_kullanici -c "SELECT 1;"

# Ollama modelini test et
curl http://localhost:11434/api/generate \
  -d '{"model": "llama3.2:3b", "prompt": "Merhaba"}'
```

---

## Katkıda Bulunma

Katkılarınızı memnuniyetle karşılıyoruz! Detaylar için [Katkı Kılavuzumuza](CONTRIBUTING.md) bakın.

### Geliştirme Ortamı Kurulumu

```bash
# Geliştirme bağımlılıklarını yükle
make kurulum-gelistirme

# Testleri çalıştır
make test

# Kod denetimi
make lint

# Kodu formatla
make format
```

### Kod Standartları

- PEP 8 stil kılavuzuna uyun
- >%90 test kapsamını koruyun
- Tüm genel API'leri belgeleyin
- Tüm fonksiyonlara tip ipuçları ekleyin

---

## Lisans

Bu proje Apache Lisansı 2.0 kapsamında lisanslanmıştır. Ayrıntılar için [LICENSE](LICENSE) dosyasına bakın.

## Teşekkürler

Bu proje, [Microsoft'un Call Center AI](https://github.com/microsoft/call-center-ai) projesinden ilham alınarak geliştirilmiştir. Şirket içi dağıtım için uyarlanmış olup temel kavramlar ve mimari korunmuştur.

Özel teşekkürler:
- Orijinal uygulama için Microsoft ekibine
- Whisper modelleri için OpenAI'ye
- Yerel LLM desteği için Ollama ekibine
- Açık kaynak topluluğuna

---

Ticari destek ve kurumsal özellikler için iletişim: heshamharoon19@gmail.com

