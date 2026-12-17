FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY api/ api/
COPY services/ services/
COPY mocks/ mocks/
COPY postman/ postman/
COPY tests/ tests/
COPY run.py container_app.py ./
USER 10001:10001
EXPOSE 8080
CMD ["python", "container_app.py"]
