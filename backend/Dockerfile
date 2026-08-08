FROM python:3.11-slim

# Set environment variables to optimize Python for containerized environments
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Set the working directory
WORKDIR /app

# Install system dependencies (ffmpeg is required for Whisper and video/audio processing)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency definitions first to leverage Docker layer caching
COPY requirements.txt .

# Install dependencies with an increased timeout AND force the CPU-only PyTorch registry
RUN pip install --default-timeout=1000 --no-cache-dir -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu

# Copy the rest of the backend source code
COPY . .

# Expose FastAPI default port
EXPOSE 8000

ENV MEDIA_URL=/api/media

# Start FastAPI application with Uvicorn
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]