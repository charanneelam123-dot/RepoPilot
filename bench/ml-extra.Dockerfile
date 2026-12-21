FROM history-base
USER root
RUN pip install 'pillow==9.5.0' 'pandas==1.1.5' 'flaky==3.7.0' 'PyYAML==5.4.1' && pip install --no-deps -t /opt/legacykeras keras-applications==1.0.7 keras-preprocessing==1.0.9
USER 65534:65534
