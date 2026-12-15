FROM python:3.12-slim
WORKDIR /opt/app
ENV PYTHONPATH=/opt/app/backend PYTHONUNBUFFERED=1 APPLYPILOT_HOME=/var/applypilot
COPY backend/requirements.txt backend/optional.txt ./backend/
RUN pip install --no-cache-dir -r backend/requirements.txt -r backend/optional.txt
COPY backend ./backend
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--workers","1"]
