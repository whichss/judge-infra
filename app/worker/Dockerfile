FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY worker.py .
COPY problems/ problems/
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION PYTHONUNBUFFERED=1
RUN useradd -u 10001 -M app
USER 10001
EXPOSE 9100
CMD ["python", "worker.py"]
