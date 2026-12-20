FROM history-base
USER root
RUN pip install --no-cache-dir pillow==9.5.0 && pip install --no-deps -t /opt/fa13 starlette==0.13.2 && pip install --no-deps -t /opt/fa30 starlette==0.12.7 pydantic==0.30 && pip install --no-deps -t /opt/fa32 starlette==0.12.8 pydantic==0.32.2 && pip install --no-deps -t /opt/fa18 starlette==0.10.1 pydantic==0.18.2
RUN pip install -t /opt/sanic11 httptools==0.5.0 aiofiles==0.8.0 httpx==0.11.1 httpcore==0.3.0 websockets==8.1 && pip install --no-deps -t /opt/tw20 Twisted==20.3.0
RUN pip install --no-deps -t /opt/reactor greenlet==2.0.2 pytest-twisted==1.14.0 decorator==5.1.1
RUN pip install --no-deps -t /opt/tw20ssl Twisted==20.3.0 pyOpenSSL==19.1.0 cryptography==2.9.2
USER 65534:65534
