FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PORT=8080

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libreoffice-writer-nogui \
    fonts-liberation \
    fontconfig \
    && rm -rf /var/lib/apt/lists/*

COPY ["Server/Requirements.txt", "Server/Requirements.txt"]
RUN pip install --no-cache-dir -r Server/Requirements.txt

COPY README.md ./
COPY ["Installation and Update CN.md", "Installation and Update EN.md", "./"]
COPY Lib ./Lib
COPY Skills ./Skills
COPY Guides ./Guides
COPY Templates ./Templates
COPY ["CV Template", "./CV Template"]
COPY ["Config/Config.example.yaml", "Config/Config.example.yaml"]
COPY Server ./Server
COPY Client ./Client

RUN mkdir -p /usr/local/share/fonts/jobseeker \
    && cp "CV Template/Fonts/"*.ttf /usr/local/share/fonts/jobseeker/ \
    && fc-cache -f

EXPOSE 8080

CMD ["sh", "-c", "uvicorn Server.App:app --host 0.0.0.0 --port ${PORT:-8080}"]
