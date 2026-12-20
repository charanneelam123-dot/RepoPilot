FROM python:3.7.17-slim AS packages
RUN pip install --target /deps pytest==7.4.4
FROM python:3.7.0-slim
COPY --from=packages /deps /usr/local/lib/python3.7/site-packages/
USER 65534:65534
