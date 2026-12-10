FROM python:3.11-slim
WORKDIR /gallery
COPY src src
COPY fixtures fixtures
ENV PYTHONPATH=/gallery/src PYTHONDONTWRITEBYTECODE=1
EXPOSE 19140
CMD ["python", "-m", "sandglass", "--shelf", "/state", "serve", "--host", "0.0.0.0", "--port", "19140"]
