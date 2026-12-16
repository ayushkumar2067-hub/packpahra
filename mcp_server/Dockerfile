FROM python:3.12-slim
RUN pip install --no-cache-dir mcp==1.12.4 pydantic==2.11.7 pydantic-settings==2.10.1 httpx==0.28.1 packaging==26.4
WORKDIR /app
COPY server.py .
USER 65534
CMD ["python","server.py"]
