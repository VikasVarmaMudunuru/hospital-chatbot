FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GRADIO_SERVER_NAME="0.0.0.0" \
    GRADIO_SERVER_PORT="7860"

WORKDIR /app

COPY hospital-chatbot/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY hospital-chatbot/ .

RUN python eda.py

EXPOSE 7860

CMD ["python", "app.py"]
