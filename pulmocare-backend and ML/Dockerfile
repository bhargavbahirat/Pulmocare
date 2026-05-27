FROM python:3.10-slim

WORKDIR /app

# Install system dependencies needed for librosa and audio processing
RUN apt-get update && apt-get install -y \
    libsndfile1 \
    ffmpeg \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all backend files
COPY . .

# Hugging Face Spaces uses port 7860
EXPOSE 7860

CMD ["python", "app.py"]
