FROM python:3.14-slim

# tzdata is not part of the Debian trixie slim base, but TZ needs it for hour_of_alive_check
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pyyaml apprise

WORKDIR /app
# settings come from environment variables or a mounted config.yaml, never baked into the image
COPY doctolib_checker.py .

ENV PYTHONUNBUFFERED=1
CMD ["python", "doctolib_checker.py"]
