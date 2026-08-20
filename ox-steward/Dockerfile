FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY scenes scenes
COPY skills skills
COPY overlay/renderer overlay/renderer
COPY .env.example .env
ENV PYTHONPATH=/app AI_MOCK_MODE=true OX_OVERLAY=0
EXPOSE 8765
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8765"]
