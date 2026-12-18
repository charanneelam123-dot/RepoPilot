FROM python:3.12-slim
RUN pip install --no-cache-dir pytest==8.4.2
USER 65534:65534
WORKDIR /tmp
ENTRYPOINT ["python","-I","-c","import tarfile,sys,subprocess; tarfile.open(fileobj=sys.stdin.buffer,mode='r|').extractall(filter='data'); sys.exit(subprocess.call([sys.executable,'-B','-m','pytest','-v','--tb=short','-p','no:cacheprovider']))"]
