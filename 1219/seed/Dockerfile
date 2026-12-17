FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /seed
COPY seed/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY seed/ .
CMD ["python", "seed.py"]
