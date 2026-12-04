FROM python:3.12-slim
WORKDIR /app
LABEL org.opencontainers.image.version="2.4" org.opencontainers.image.title="ResearchOS-TECT independent reference platform"
COPY app.py knowledge.py orchestration.py identity.py adapters.py evaluation.py observability.py operations.py runtime.py exchange.py pilot.py grounding.py lifecycle.py workspaces.py ranking.py experimentation.py strategy.py search_index.py security_controls.py model_gateway.py federation.py audit_chain.py ./
COPY web ./web
RUN mkdir /data && chown 65532:65532 /data
USER 65532:65532
ENV RESEARCHOS_DB=/data/researchos.db RESEARCHOS_HOST=0.0.0.0 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready',timeout=4).close()"]
CMD ["python","app.py"]
