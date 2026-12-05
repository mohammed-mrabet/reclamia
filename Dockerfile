FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 GRADIO_ANALYTICS_ENABLED=False
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e .
COPY data ./data
COPY app.py ./
EXPOSE 7860
# Interface web (démo). Pour l'API : docker run ... uvicorn reclamia.api:app --host 0.0.0.0 --port 8000
CMD ["python", "app.py"]
