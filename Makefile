# Makefile for Call Center AI Local (Çağrı Merkezi Yapay Zeka)

.PHONY: help kurulum kurulum-gelistirme test lint format temizle calistir calistir-gelistirme derle dagit

# Varsayılan hedef
help:
	@echo "Kullanılabilir komutlar:"
	@echo "  make kurulum          - Üretim bağımlılıklarını yükle"
	@echo "  make kurulum-gelistirme - Geliştirme bağımlılıklarını yükle"
	@echo "  make test             - Testleri çalıştır"
	@echo "  make lint             - Kod denetleyicileri çalıştır"
	@echo "  make format           - Kodu formatla"
	@echo "  make temizle          - Önbellek ve geçici dosyaları temizle"
	@echo "  make calistir         - Uygulamayı çalıştır"
	@echo "  make calistir-gelistirme - Geliştirme modunda çalıştır"
	@echo "  make derle            - Docker imajı oluştur"
	@echo "  make dagit            - Üretime dağıt"

# Kurulum
kurulum:
	pip install --upgrade pip setuptools wheel
	pip install -r requirements.txt
	pip install -r requirements-prod.txt

kurulum-gelistirme: kurulum
	pip install -r requirements-dev.txt
	pre-commit install

# Keep English aliases for compatibility
install: kurulum
install-dev: kurulum-gelistirme

# Test
test:
	pytest tests/ -v --cov=app --cov-report=html --cov-report=term

test-unit:
	pytest tests/unit/ -v

test-integration:
	pytest tests/integration/ -v

test-e2e:
	pytest tests/e2e/ -v

test-performance:
	locust -f tests/performance/locustfile.py --headless -u 10 -r 2 -t 30s

# Kod kalitesi
lint:
	black --check app/ tests/
	flake8 app/ tests/
	mypy app/
	bandit -r app/ -ll
	safety check

format:
	black app/ tests/
	isort app/ tests/

# Temizleme
temizle:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	rm -rf htmlcov/
	rm -rf dist/
	rm -rf build/
	rm -rf *.egg-info

# Keep English alias
clean: temizle

# Çalıştırma
calistir:
	uvicorn app.main:app --host 0.0.0.0 --port 8000

calistir-gelistirme:
	uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --log-level debug

# Keep English aliases
run: calistir
run-dev: calistir-gelistirme

run-prod:
	gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000

# Docker
derle:
	docker build -t call-center-ai:latest -f deployments/docker/Dockerfile .

# Keep English alias
build: derle

build-prod:
	docker build -t call-center-ai:latest --target runtime -f deployments/docker/Dockerfile .

run-docker:
	docker-compose -f deployments/docker/docker-compose.yml up

run-docker-prod:
	docker-compose -f deployments/docker/docker-compose.prod.yml up -d

stop-docker:
	docker-compose -f deployments/docker/docker-compose.yml down

# Database
db-init:
	python scripts/database/init_db.py

db-migrate:
	alembic upgrade head

db-rollback:
	alembic downgrade -1

db-reset: db-rollback db-migrate

# Monitoring
monitoring-up:
	docker-compose -f monitoring/docker-compose.monitoring.yml up -d

monitoring-down:
	docker-compose -f monitoring/docker-compose.monitoring.yml down

# Dağıtım
dagit: deploy-production
deploy-staging:
	./scripts/deployment/deploy.sh staging

deploy-production:
	./scripts/deployment/deploy.sh production

# Keep English alias
deploy: dagit

rollback:
	./scripts/deployment/rollback.sh

# Development helpers
shell:
	python -i -c "from app.main import app; from app.core.config import settings"

docs:
	mkdocs serve

docs-build:
	mkdocs build

# Security
security-scan:
	trivy image call-center-ai:latest
	grype call-center-ai:latest

generate-secrets:
	python -c "import secrets; print(f'SECRET_KEY={secrets.token_urlsafe(32)}')"
	python -c "import secrets; print(f'JWT_SECRET_KEY={secrets.token_urlsafe(32)}')"

# Performance
profile:
	py-spy record -o profile.svg -- python -m uvicorn app.main:app

benchmark:
	python -m pytest tests/performance/ -v --benchmark-only
