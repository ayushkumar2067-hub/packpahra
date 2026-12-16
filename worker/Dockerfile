FROM python:3.12-slim
WORKDIR /worker
RUN pip install --no-cache-dir nats-py==2.10.0 httpx==0.28.1
COPY worker.py .
CMD ["python","-u","worker.py"]
