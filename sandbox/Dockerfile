FROM node:22-alpine
RUN apk add --no-cache python3 strace
COPY runner.py /runner.py
CMD ["python3","-u","/runner.py"]
