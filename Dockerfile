FROM python:3.13.5-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 LOTLINK_STATE=/state
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY lotlink/ lotlink/
COPY scripts/ scripts/
COPY data/ data/
COPY models/ models/
COPY sql/ sql/
RUN mkdir -p /state
CMD ["python","-m","uvicorn","lotlink.web:app","--host","0.0.0.0","--port","8501"]
