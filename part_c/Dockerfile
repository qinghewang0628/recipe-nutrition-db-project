FROM python:3.11-slim
WORKDIR /service
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY __init__.py app.py business.py response.py inputs.py db.py search.py ./part_c/
COPY sql/ ./part_c/sql/
USER 65534:65534
CMD ["python", "-m", "uvicorn", "part_c.app:app", "--host", "0.0.0.0", "--port", "8503"]

