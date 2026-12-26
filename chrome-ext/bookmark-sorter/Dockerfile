FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# The Claude Agent SDK drives the `claude` CLI, and the CLI is what carries
# your subscription login -- so the CLI has to be in the image. Install it
# under /opt so any uid can run it (docker-compose runs the app as you).
RUN HOME=/opt/claude bash -c 'mkdir -p /opt/claude && curl -fsSL https://claude.ai/install.sh | bash' \
 && chmod -R a+rX /opt/claude
ENV PATH=/opt/claude/.local/bin:$PATH

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config.py vault.py agent.py server.py ./

# HOME holds the mounted Claude credentials; the vault folder is bind-mounted.
ENV HOME=/home/app \
    BOOKMARK_DIR=/vault/bookmarks
RUN mkdir -p /home/app && chmod 777 /home/app

EXPOSE 8000

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
