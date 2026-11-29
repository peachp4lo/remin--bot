# Use lightweight Python 3.11 base image
FROM python:3.11-slim

# Set timezone to Asia/Jakarta (WIB)
ENV TZ=Asia/Jakarta
ENV PYTHONUNBUFFERED=1

RUN apt-get update && \
    apt-get install -y --no-install-recommends tzdata && \
    ln -fs /usr/share/zoneinfo/$TZ /etc/localtime && \
    echo $TZ > /etc/timezone && \
    rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY . .

# Create volume for persistent SQLite storage
VOLUME ["/app/database"]

# Command to run bot
CMD ["python", "main.py"]
