FROM python:3.12-slim
WORKDIR /app
COPY app.py knowledge.py orchestration.py identity.py adapters.py evaluation.py observability.py ./
COPY web ./web
RUN mkdir /data && chown 65532:65532 /data
USER 65532:65532
ENV RESEARCHOS_DB=/data/researchos.db RESEARCHOS_HOST=0.0.0.0 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
CMD ["python","app.py"]
