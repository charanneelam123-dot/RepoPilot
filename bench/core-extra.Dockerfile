FROM history-core
USER root
RUN pip install cached-property==1.5.2 pytest-httpbin==1.0.0 httpbin==0.7.0 'flask==1.1.4' 'werkzeug==1.0.1' 'itsdangerous==1.1.0' 'markupsafe==2.0.1' 'decorator==4.4.2' 'flasgger==0.9.5' && pip install --no-deps -t /opt/sanic11 multidict==4.7.6 httptools==0.5.0
RUN pip install -t /opt/async09 httpx==0.9.3 httpcore==0.3.0 aiofiles==0.5.0 websockets==8.1 httptools==0.5.0 multidict==4.7.6 uvloop==0.17.0 ujson==4.3.0
RUN pip install -t /opt/httpold pytest==3.10.1 "attrs<22" "pluggy==0.13.1" "requests==2.20.1"
# pytest 3.2 predates PYTEST_DISABLE_PLUGIN_AUTOLOAD. Isolate entry points.
RUN python -m venv /opt/pytest32 && /opt/pytest32/bin/pip install pytest==3.2.1 pluggy==0.13.1 attrs==21.4.0 requests==2.20.1 pytest-httpbin==1.0.0 httpbin==0.7.0 flask==1.1.4 werkzeug==1.0.1 itsdangerous==1.1.0 markupsafe==2.0.1 decorator==4.4.2 flasgger==0.9.5 mock==4.0.3 pygments==2.15.1 colorama==0.4.3 blinker==1.4 setuptools==67.8.0
USER 65534:65534
