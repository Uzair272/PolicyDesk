FROM python:3.12-slim
WORKDIR /app
COPY server.py knowledge.json ./
COPY static ./static
RUN mkdir /app/data && chown -R 10001:10001 /app
USER 10001:10001
ENV POLICYDESK_HOST=0.0.0.0 POLICYDESK_PORT=8000 PYTHONDONTWRITEBYTECODE=1
VOLUME ["/app/data"]
EXPOSE 8000
CMD ["python", "server.py"]
