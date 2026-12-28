FROM python:3.12-slim
WORKDIR /app
COPY server.py .
COPY docs/ docs/
RUN mkdir /data && chown -R 10001:10001 /data /app
USER 10001:10001
ENV HOST=0.0.0.0 PORT=8000 RSVP_DB=/data/rsvp.sqlite3
EXPOSE 8000
VOLUME ["/data"]
CMD ["python","server.py"]
