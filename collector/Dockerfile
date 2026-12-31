# MZAPDataAnalytics — Produkční Dockerfile pro Azure Container Apps Job / GitHub Actions
# Cíl: 0 Kč provoz (scale-to-zero, běh ~10-20 s každou hodinu) + podpora Azure SQL Free (ODBC 18)

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

# Systémové závislosti pro Microsoft ODBC Driver 18 (připojení k Azure SQL Database Free Offer)
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        gnupg2 \
        unixodbc \
        unixodbc-dev \
        ca-certificates \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

COPY collector/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY docs/schema.sql ./docs/schema.sql
COPY docs/schema.azure.sql ./docs/schema.azure.sql
COPY projects.json ./projects.json
COPY collector/src ./src

# Výchozí příkaz pro cron běh (Azure Container Apps Job):
# inicializuje schéma (idempotentně), zkontroluje/obnoví tokeny a stáhne hodinové snapshoty.
CMD ["python", "-m", "mzap_collector.cli", "collect"]
