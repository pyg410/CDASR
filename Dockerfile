FROM python:3.12-slim
WORKDIR /app
COPY requirements.lock pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.lock
COPY . .
RUN pip install --no-deps .
ENV MPLCONFIGDIR=/tmp/matplotlib
CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000"]
