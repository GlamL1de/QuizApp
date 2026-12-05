# Используем официальный легкий образ Python
FROM python:3.11-slim

# Устанавливаем рабочую директорию внутри контейнера
WORKDIR /app

# Копируем файл зависимостей и устанавливаем их
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем весь остальной код проекта
COPY . .

# Открываем порт, на котором работает Flask
EXPOSE 5000

# Команда для запуска приложения (host 0.0.0.0 обязателен для Docker)
CMD ["python", "app.py"]