#!/usr/bin/env python3
"""
Çağrı merkezi için gerekli tüm yapay zeka modellerini indir
"""
import os
import sys
import logging
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.config import settings
from app.services.ai.model_manager import model_manager

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def download_models():
    """Gerekli tüm modelleri indir"""
    try:
        logger.info("Model indirme başlıyor...")
        
        # Tüm modelleri yükle (bu indirmeleri tetikler)
        await model_manager.load_models()
        
        # Modelleri doğrula
        status = model_manager.get_status()
        logger.info(f"Model durumu: {status}")
        
        # Sağlık kontrolü yap
        health = await model_manager.health_check()
        logger.info(f"Model sağlığı: {health}")
        
        if health["status"] == "healthy":
            logger.info("✅ Tüm modeller başarıyla indirildi ve doğrulandı!")
        else:
            logger.warning("⚠️ Bazı modellerde sorun olabilir. Yukarıdaki sağlık raporunu kontrol edin.")
        
        # Model boyutlarını al
        model_dir = settings.models_path
        total_size = 0
        
        for subdir in ["whisper", "llm", "tts"]:
            dir_path = model_dir / subdir
            if dir_path.exists():
                size = sum(f.stat().st_size for f in dir_path.rglob("*") if f.is_file())
                size_mb = size / (1024 * 1024)
                logger.info(f"{subdir}: {size_mb:.1f} MB")
                total_size += size
        
        total_size_gb = total_size / (1024 * 1024 * 1024)
        logger.info(f"Toplam model boyutu: {total_size_gb:.2f} GB")
        
    except Exception as e:
        logger.error(f"Modeller indirilemedi: {e}", exc_info=True)
        sys.exit(1)
    finally:
        # Temizle
        await model_manager.unload_models()


if __name__ == "__main__":
    import asyncio
    
    print("=" * 60)
    print("Çağrı Merkezi Yapay Zeka - Model İndirici")
    print("=" * 60)
    print()
    print("Aşağıdaki modeller indirilecek:")
    print(f"- Whisper STT: {settings.whisper_model}")
    print(f"- Ollama LLM: {settings.ollama_model}")
    print(f"- Kokoro TTS: {settings.tts_model}")
    print()
    print("Tahmini toplam boyut: ~3 GB")
    print()
    
    response = input("Devam edilsin mi? [E/h]: ").strip().lower()
    if response and response not in ["e", "evet", "y", "yes"]:
        print("İndirme iptal edildi.")
        sys.exit(0)
    
    asyncio.run(download_models())
