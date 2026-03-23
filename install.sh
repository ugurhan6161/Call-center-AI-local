#!/bin/bash
# =============================================================================
# Çağrı Merkezi Yapay Zeka - Hızlı Kurulum Betiği
# Tek komutla tüm sistemi kurar ve başlatır.
# Kullanım: bash install.sh
# =============================================================================

set -e

# Renkler
KIRMIZI='\033[0;31m'
YESIL='\033[0;32m'
SARI='\033[1;33m'
MAVI='\033[0;34m'
NC='\033[0m' # Renk Yok

PROJE_DIZINI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

baslik() {
    echo -e "\n${MAVI}══════════════════════════════════════════════════════${NC}"
    echo -e "${MAVI}  $1${NC}"
    echo -e "${MAVI}══════════════════════════════════════════════════════${NC}\n"
}

basarili() { echo -e "${YESIL}✓${NC} $1"; }
hata()     { echo -e "${KIRMIZI}✗${NC} $1"; }
bilgi()    { echo -e "${SARI}⚠${NC} $1"; }

baslik "Çağrı Merkezi Yapay Zeka - Kurulum Başlıyor"

# ── 1. Gereksinim Kontrolleri ──────────────────────────────────────────────

baslik "1. Gereksinimler Kontrol Ediliyor"

# Docker kontrolü
if command -v docker &>/dev/null; then
    basarili "Docker kurulu: $(docker --version | cut -d' ' -f3 | tr -d ',')"
else
    hata "Docker kurulu değil. Lütfen önce Docker'ı kurun: https://docs.docker.com/get-docker/"
    exit 1
fi

# Docker Compose kontrolü
if docker compose version &>/dev/null 2>&1 || command -v docker-compose &>/dev/null; then
    basarili "Docker Compose mevcut"
else
    hata "Docker Compose mevcut değil. Lütfen Docker Compose'u kurun."
    exit 1
fi

# Python kontrolü
if command -v python3 &>/dev/null; then
    PYTHON_SURUM=$(python3 --version | cut -d' ' -f2)
    basarili "Python $PYTHON_SURUM kurulu"
else
    hata "Python 3 kurulu değil. Lütfen Python 3.10 veya daha yenisini kurun."
    exit 1
fi

# ── 2. .env Yapılandırması ─────────────────────────────────────────────────

baslik "2. Ortam Yapılandırması"

if [ ! -f "$PROJE_DIZINI/.env" ]; then
    if [ -f "$PROJE_DIZINI/.env.example" ]; then
        cp "$PROJE_DIZINI/.env.example" "$PROJE_DIZINI/.env"
        basarili ".env.example dosyasından .env oluşturuldu"
        bilgi "Lütfen .env dosyasını kendi ayarlarınızla düzenleyin:"
        bilgi "  nano $PROJE_DIZINI/.env"
    else
        hata ".env.example dosyası bulunamadı. Lütfen manuel olarak .env dosyası oluşturun."
        exit 1
    fi
else
    basarili ".env dosyası zaten mevcut"
fi

# Gerekli ortam değişkeni kontrolü
if grep -q "your-secret-key-here-generate-with-make-generate-secrets" "$PROJE_DIZINI/.env" 2>/dev/null; then
    bilgi "SECRET_KEY henüz ayarlanmamış. Otomatik oluşturuluyor..."
    YENI_ANAHTAR=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
    sed -i "s|your-secret-key-here-generate-with-make-generate-secrets|$YENI_ANAHTAR|g" "$PROJE_DIZINI/.env"
    basarili "SECRET_KEY otomatik oluşturuldu"
fi

if grep -q "your-jwt-secret-here-generate-with-make-generate-secrets" "$PROJE_DIZINI/.env" 2>/dev/null; then
    JWT_ANAHTAR=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
    sed -i "s|your-jwt-secret-here-generate-with-make-generate-secrets|$JWT_ANAHTAR|g" "$PROJE_DIZINI/.env"
    basarili "JWT_SECRET_KEY otomatik oluşturuldu"
fi

# ── 3. Python Sanal Ortamı ─────────────────────────────────────────────────

baslik "3. Python Sanal Ortamı Kuruluyor"

if [ ! -d "$PROJE_DIZINI/.venv" ]; then
    python3 -m venv "$PROJE_DIZINI/.venv"
    basarili "Sanal ortam oluşturuldu: .venv"
else
    basarili "Sanal ortam zaten mevcut"
fi

source "$PROJE_DIZINI/.venv/bin/activate"
basarili "Sanal ortam etkinleştirildi"

# ── 4. Python Bağımlılıkları ───────────────────────────────────────────────

baslik "4. Python Bağımlılıkları Yükleniyor"

pip install --quiet --upgrade pip setuptools wheel
basarili "pip güncellendi"

if [ -f "$PROJE_DIZINI/requirements.txt" ]; then
    pip install --quiet -r "$PROJE_DIZINI/requirements.txt"
    basarili "Uygulama bağımlılıkları yüklendi"
fi

if [ -f "$PROJE_DIZINI/requirements-prod.txt" ]; then
    pip install --quiet -r "$PROJE_DIZINI/requirements-prod.txt"
    basarili "Üretim bağımlılıkları yüklendi"
fi

# ── 5. Dizin Yapısı ────────────────────────────────────────────────────────

baslik "5. Gerekli Dizinler Oluşturuluyor"

for DIZIN in logs cache recordings data models; do
    mkdir -p "$PROJE_DIZINI/$DIZIN"
done
basarili "Dizinler oluşturuldu: logs, cache, recordings, data, models"

# ── 6. Ollama (Yerel LLM) ──────────────────────────────────────────────────

baslik "6. Ollama Yerel LLM Servisi"

if command -v ollama &>/dev/null; then
    basarili "Ollama kurulu"
    bilgi "llama3.2:3b modeli indiriliyor (ilk seferde zaman alabilir)..."
    ollama pull llama3.2:3b 2>/dev/null && basarili "llama3.2:3b modeli hazır" || \
        bilgi "Model indirilemedi. Ollama servisinin çalıştığından emin olun."
else
    bilgi "Ollama kurulu değil. Docker ile çalıştırılacak."
    bilgi "Manuel kurulum için: https://ollama.ai/download"
fi

# ── 7. Docker Servisleri ───────────────────────────────────────────────────

baslik "7. Docker Servisleri Başlatılıyor"

DOCKER_COMPOSE_DOSYASI=""
if [ -f "$PROJE_DIZINI/deployments/docker/docker-compose.yml" ]; then
    DOCKER_COMPOSE_DOSYASI="$PROJE_DIZINI/deployments/docker/docker-compose.yml"
elif [ -f "$PROJE_DIZINI/docker-compose.yml" ]; then
    DOCKER_COMPOSE_DOSYASI="$PROJE_DIZINI/docker-compose.yml"
fi

if [ -n "$DOCKER_COMPOSE_DOSYASI" ]; then
    bilgi "Docker servisleri başlatılıyor (Redis, PostgreSQL, Ollama)..."
    cd "$PROJE_DIZINI"
    docker compose -f "$DOCKER_COMPOSE_DOSYASI" up -d --remove-orphans 2>/dev/null || \
        docker-compose -f "$DOCKER_COMPOSE_DOSYASI" up -d --remove-orphans 2>/dev/null
    basarili "Docker servisleri arka planda başlatıldı"
    cd - >/dev/null
else
    bilgi "docker-compose.yml bulunamadı. Servisler manuel başlatılmalı."
fi

# ── Tamamlandı ─────────────────────────────────────────────────────────────

echo ""
echo -e "${YESIL}══════════════════════════════════════════════════════${NC}"
echo -e "${YESIL}  ✓ Kurulum başarıyla tamamlandı!${NC}"
echo -e "${YESIL}══════════════════════════════════════════════════════${NC}"
echo ""
echo -e "Uygulamayı başlatmak için:"
echo -e "  ${SARI}source .venv/bin/activate${NC}"
echo -e "  ${SARI}uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload${NC}"
echo ""
echo -e "Veya Make komutu ile:"
echo -e "  ${SARI}make calistir-gelistirme${NC}   # Geliştirme modu"
echo -e "  ${SARI}make calistir${NC}              # Üretim modu"
echo ""
echo -e "API Dokümantasyonu: ${MAVI}http://localhost:8000/docs${NC}"
echo -e "Sağlık Kontrolü:   ${MAVI}http://localhost:8000/api/v1/health${NC}"
echo ""
bilgi "İlk kullanım için .env dosyasını düzenleyip Twilio kimlik bilgilerinizi ekleyin."
