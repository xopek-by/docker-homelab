# ffmpeg build with libx265 and libvmaf (Ubuntu based)
FROM lscr.io/linuxserver/ffmpeg:9.0.2-cli-ls93

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-psycopg \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY squeeze /app/squeeze

ENV PYTHONUNBUFFERED=1 \
    STATE_DIR=/data \
    WORK_DIR=/work \
    QUARANTINE_DIR=/quarantine

ENTRYPOINT ["python3", "-m", "squeeze"]
CMD ["run"]
