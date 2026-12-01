FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHON_DOTENV_DISABLED=1 LANGGRAPH_RUNTIME_EDITION=pg PORT=10000
WORKDIR /app
COPY requirements.txt constraints-langhost.txt ./
RUN python -m pip install --no-cache-dir -c constraints-langhost.txt -r requirements.txt 'langhost==0.11.1.post1' && python -m pip check
COPY agent ./agent
COPY fastapi ./fastapi
RUN python -m pip install --no-cache-dir --no-deps ./agent ./fastapi && python -m pip check
COPY app.py auth.py http_settings.py serve.py langgraph.json ./
COPY certs/supabase-root.crt /usr/local/share/ca-certificates/supabase-root.crt
RUN update-ca-certificates
RUN useradd --create-home appuser
USER appuser
EXPOSE 10000
CMD ["python", "serve.py"]
