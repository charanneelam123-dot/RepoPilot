FROM python:3.8.3
COPY --from=history-base /usr/local/lib/python3.8/site-packages/ /usr/local/lib/python3.8/site-packages/
USER 65534:65534
