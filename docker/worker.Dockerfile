FROM python:3.11-slim

WORKDIR /app

# Install system-level dependencies for video processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire project
COPY . .

# Default command: run Celery worker with 1 concurrency (GPU-safe)
CMD ["celery", "-A", "apps.api.workers.celery_app", "worker", "--loglevel=info", "--concurrency=1"]
