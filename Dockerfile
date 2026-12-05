FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 GRADIO_ANALYTICS_ENABLED=False \
    RECLAMIA_HOST=0.0.0.0 RECLAMIA_PORT=7860
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e .
COPY data ./data
EXPOSE 7860 8000
# Interface web par défaut ; pour l'API : docker run ... reclamia uvicorn reclamia.api:app --host 0.0.0.0 --port 8000
CMD ["python", "-m", "reclamia.ui"]
