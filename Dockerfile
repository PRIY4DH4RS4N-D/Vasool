FROM python:3.11-slim
WORKDIR /service
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system vasool && mkdir instance && chown vasool instance
COPY *.py ./
COPY migrations migrations
COPY round2_data round2_data
COPY templates templates
COPY static static
USER vasool
CMD ["python","-m","waitress","--call","--listen=0.0.0.0:8000","app:create_app"]
