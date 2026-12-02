FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY app ./app
COPY models ./models
COPY outputs ./outputs
COPY data ./data
COPY train_spam_model.py ./

EXPOSE 5000

CMD ["python", "app/app.py"]
