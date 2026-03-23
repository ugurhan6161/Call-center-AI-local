#!/bin/bash

# Yerel Çağrı Merkezi Yapay Zeka geliştirme ortamı kurulum betiği

set -e

echo "Yerel Çağrı Merkezi Yapay Zeka ortamı kuruluyor..."

# Çıktı renkleri
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # Renk Yok

# Betik dizinini al
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# Ortam değişkenlerini yükle
if [ -f "$PROJECT_DIR/.env" ]; then
    export $(cat "$PROJECT_DIR/.env" | grep -v '^#' | xargs)
    echo -e "${GREEN}✓${NC} Ortam değişkenleri .env dosyasından yüklendi"
else
    echo -e "${YELLOW}⚠${NC} .env dosyası bulunamadı. Lütfen .env.example dosyasından oluşturun"
    exit 1
fi

# Gerekli servisleri kontrol et
echo -e "\n${YELLOW}Gerekli servisler kontrol ediliyor...${NC}"

# Docker kontrolü
if command -v docker &> /dev/null; then
    echo -e "${GREEN}✓${NC} Docker kurulu"
else
    echo -e "${RED}✗${NC} Docker kurulu değil. Lütfen önce Docker'ı kurun."
    exit 1
fi

# Docker Compose kontrolü
if command -v docker-compose &> /dev/null || docker compose version &> /dev/null; then
    echo -e "${GREEN}✓${NC} Docker Compose mevcut"
else
    echo -e "${RED}✗${NC} Docker Compose mevcut değil. Lütfen Docker Compose'u kurun."
    exit 1
fi

# Python kontrolü
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
    echo -e "${GREEN}✓${NC} Python $PYTHON_VERSION kurulu"
else
    echo -e "${RED}✗${NC} Python 3 kurulu değil. Lütfen Python 3.10 veya daha yenisini kurun."
    exit 1
fi

# Sanal ortam yoksa oluştur
if [ ! -d "$PROJECT_DIR/.venv" ]; then
    echo -e "\n${YELLOW}Sanal ortam oluşturuluyor...${NC}"
    python3 -m venv "$PROJECT_DIR/.venv"
    echo -e "${GREEN}✓${NC} Sanal ortam oluşturuldu"
fi

# Sanal ortamı etkinleştir
echo -e "\n${YELLOW}Sanal ortam etkinleştiriliyor...${NC}"
source "$PROJECT_DIR/.venv/bin/activate"
echo -e "${GREEN}✓${NC} Sanal ortam etkinleştirildi"

# Python bağımlılıklarını yükle
if [ -f "$PROJECT_DIR/requirements.txt" ]; then
    echo -e "\n${YELLOW}Python bağımlılıkları yükleniyor...${NC}"
    pip install --quiet --upgrade pip
    pip install --quiet -r "$PROJECT_DIR/requirements.txt"
    echo -e "${GREEN}✓${NC} Python bağımlılıkları yüklendi"
fi

# Gerekli dizinleri oluştur
echo -e "\n${YELLOW}Gerekli dizinler oluşturuluyor...${NC}"
mkdir -p "$PROJECT_DIR/logs"
mkdir -p "$PROJECT_DIR/recordings"
mkdir -p "$PROJECT_DIR/data"
echo -e "${GREEN}✓${NC} Dizinler oluşturuldu"

# Yapılandırmayı kontrol et
if [ -f "$PROJECT_DIR/config.yaml" ]; then
    echo -e "${GREEN}✓${NC} Yapılandırma dosyası mevcut"
else
    echo -e "${YELLOW}⚠${NC} config.yaml bulunamadı. Örnekten oluşturuluyor..."
    if [ -f "$PROJECT_DIR/config-example.yaml" ]; then
        cp "$PROJECT_DIR/config-example.yaml" "$PROJECT_DIR/config.yaml"
        echo -e "${GREEN}✓${NC} Yapılandırma dosyası örnekten oluşturuldu"
    else
        echo -e "${RED}✗${NC} Yapılandırma örneği bulunamadı"
    fi
fi

# Twilio kimlik bilgilerini test et (yapılandırılmışsa)
if [ ! -z "$TWILIO_ACCOUNT_SID" ] && [ ! -z "$TWILIO_AUTH_TOKEN" ]; then
    echo -e "\n${YELLOW}Twilio kimlik bilgileri test ediliyor...${NC}"
    python3 -c "
from twilio.rest import Client
import os
try:
    client = Client(os.getenv('TWILIO_ACCOUNT_SID'), os.getenv('TWILIO_AUTH_TOKEN'))
    account = client.api.accounts(os.getenv('TWILIO_ACCOUNT_SID')).fetch()
    print('Hesap Durumu:', account.status)
    if account.status == 'active':
        print('✓ Twilio kimlik bilgileri geçerli')
    else:
        print('⚠ Twilio hesabı aktif değil')
except Exception as e:
    print('✗ Twilio kimlik bilgisi testi başarısız:', str(e))
"
fi

echo -e "\n${GREEN}═══════════════════════════════════════════════${NC}"
echo -e "${GREEN}Yerel ortam kurulumu tamamlandı!${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
echo -e "\nSonraki adımlar:"
echo -e "1. Servisleri başlat: ${YELLOW}./scripts/start-services.sh${NC}"
echo -e "2. Kurulumu test et: ${YELLOW}python run-tests.py${NC}"
echo -e "3. Test araması yap: ${YELLOW}./make-call.sh +1234567890${NC}"
echo -e "\n${YELLOW}Not:${NC} Test etmeden önce tüm gerekli servislerin çalıştığından emin olun."