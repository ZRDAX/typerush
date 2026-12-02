FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements_typerush.txt ./
RUN pip install --no-cache-dir -r requirements_typerush.txt
COPY backend ./backend
COPY desktop ./desktop
COPY typerush_core ./typerush_core
COPY tests ./tests
COPY pyproject.toml ./

EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
