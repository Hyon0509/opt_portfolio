FROM python:3.12-slim

# 시스템 패키지 설치 (nginx + supervisor)
RUN apt-get update && apt-get install -y --no-install-recommends \
    nginx \
    supervisor \
    && rm -rf /var/lib/apt/lists/*

# Python 앱 설정
WORKDIR /app

# 의존성 먼저 설치 (캐시 활용)
# requirements.txt가 없을 경우를 대비해 주요 패키지 직접 설치
COPY requirements.txt* ./
RUN pip install --no-cache-dir -r requirements.txt

# 앱 소스 복사
COPY . .

# nginx 설정
COPY docker/nginx.conf /etc/nginx/sites-available/default

# supervisord 설정
COPY docker/supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# 데이터 캐시용 볼륨 (CACHE.DB_PATH = .cache/market_data.duckdb)
VOLUME ["/app/.cache"]

# nginx(80) + streamlit(8501) 포트
EXPOSE 80 8501

CMD ["supervisord", "-n"]
