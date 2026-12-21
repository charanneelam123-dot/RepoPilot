FROM history-core
USER root
RUN pip install cached-property==1.5.2 pytest-httpbin==1.0.0 httpbin==0.7.0 'flask==1.1.4' 'werkzeug==1.0.1' 'itsdangerous==1.1.0' 'markupsafe==2.0.1' 'decorator==4.4.2' 'flasgger==0.9.5' && pip install --no-deps -t /opt/sanic11 multidict==4.7.6 httptools==0.5.0
USER 65534:65534
