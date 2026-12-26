FROM python:3.12-slim
RUN pip install --no-cache-dir numpy==2.2.6
COPY evaluate.py /evaluate.py
USER 65534:65534
ENTRYPOINT ["python","-I","-B","/evaluate.py"]
