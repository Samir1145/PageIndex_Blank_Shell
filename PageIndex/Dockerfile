FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create directories
RUN mkdir -p /app/uploads /app/results /app/data

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Environment variables
ENV PYTHONUNBUFFERED=1
ENV OLLAMA_API_BASE=http://localhost:11434
ENV GROBID_URL=http://localhost:8070
ENV DATABASE_PATH=/app/data/database.db

# Expose port
EXPOSE 8000

# Run the server
CMD ["python3", "server.py"]
