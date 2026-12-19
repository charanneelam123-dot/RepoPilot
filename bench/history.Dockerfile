ARG PY=3.8.20
FROM python:${PY}
RUN pip install --no-cache-dir pytest==7.4.4 pytest-mock==3.11.1 mock==4.0.3 requests==2.31.0 six==1.16.0 nose==1.3.7 packaging==23.2 "click==7.1.2" "setuptools==67.8.0" "attrs==22.2.0" "pytest-asyncio==0.21.2" "pyyaml==6.0.1"
ARG GROUP
RUN if [ "${GROUP#native}" != "$GROUP" ]; then pip install --no-cache-dir numpy==1.18.4 Cython==0.29.21 pytz==2020.5 python-dateutil==2.8.2 hypothesis==5.49.0 matplotlib==3.2.2 scipy==1.5.4 "pillow<10" "pyparsing<3" "setuptools==59.8.0"; elif [ "$GROUP" = data ]; then pip install --no-cache-dir numpy==1.19.5 pandas==1.0.5 matplotlib==3.2.2 scipy==1.5.4 openpyxl==3.0.10 xlrd==1.2.0 xlwt==1.3.0 xlsxwriter==3.1.0 hypothesis==5.49.0 pytz==2020.5 "pillow<10" "pyparsing<3" && pip install --no-deps -t /opt/pd11 pandas==1.1.5 && pip install --no-deps -t /opt/pd025 pandas==0.25.3 && pip install --no-deps -t /opt/pd110 pandas==1.1.0 && pip install --no-deps -t /opt/pd100 pandas==1.0.0; \
elif [ "$GROUP" = ml ]; then pip install --no-cache-dir numpy==1.18.5 scipy==1.5.4 tensorflow==1.15.5 "protobuf<3.21" keras-applications==1.0.8 keras-preprocessing==1.1.2 scikit-learn==0.24.2 "h5py==2.10.0" && pip install --no-cache-dir --only-binary=:all: spacy==2.3.9 "typing-extensions==4.7.1"; \
else pip install --no-cache-dir "tornado==6.1" "twisted==22.10.0" "scrapy==2.6.3" "lxml==4.9.4" "pyopenssl==23.2.0" "service-identity==21.1.0" "w3lib==1.22.0" "parsel==1.6.0" "cssselect==1.2.0" "queuelib==1.6.2" "pydantic==1.6.2" "starlette==0.13.6" python-multipart==0.0.6 "httpx==0.23.3" "jinja2==2.11.3" "markupsafe==2.0.1" "cookiecutter==1.7.3" "colorama" "psutil" "decorator<5" "pyte" "pathlib2" "pygments" "pathspec" "appdirs" "typed-ast" "toml" "regex" "lockfile" "boto" "boto3" "sqlalchemy<1.4" "python-daemon==2.3.2" "tenacity" "docutils" "termcolor" "pytest-cov==4.1.0" "freezegun" "responses" "httpretty" "requests-toolbelt" "pytest-timeout==2.3.1" "future" "pytest==7.4.4" "click==7.1.2" aiohttp==3.8.6 aiohttp-cors==0.7.0 testfixtures==6.18.5 mypy-extensions==0.4.3 python-toolbox==1.2.7 && \
    pip install --no-deps -t /opt/httpie requests==2.0.0 && pip install -t /opt/oldpytest pytest-mock==1.10.4 pytest==3.10.1 "attrs<22" "pluggy==0.13.1" && \
    pip install -t /opt/legacy pydantic==0.26 starlette==0.12.0 && \
    pip install -t /opt/forms pydantic==1.5.1 starlette==0.12.9 && \
    pip install -t /opt/sanic requests-async==0.2.4 "websockets==8.1" httptools==0.5.0 aiofiles==0.8.0; fi
WORKDIR /tmp
USER 65534:65534
