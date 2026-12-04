FROM python:3.12-alpine
WORKDIR /app
COPY service.py .
USER 65534:65534
CMD ["python","service.py"]
