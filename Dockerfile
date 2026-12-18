FROM python:3.12-slim
WORKDIR /app
COPY backend/pyproject.toml /app/backend/pyproject.toml
COPY backend /app/backend
RUN pip install --no-cache-dir fastapi uvicorn httpx
ENV PYTHONPATH=/app/backend:/app/backend/vendor
EXPOSE 8000
CMD ["uvicorn","city.api:create_app","--factory","--host","0.0.0.0","--port","8000"]
