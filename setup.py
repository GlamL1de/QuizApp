import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from app import app
from models import db

def setup_database():
    print("--- Автоматическая настройка базы данных ---")
    password = input("Введите пароль пользователя 'postgres' (который вы задали при установке PostgreSQL): ")
    
    # 1. Подключаемся к стандартной базе 'postgres', чтобы создать нашу 'quizdb'
    try:
        conn = psycopg2.connect(
            dbname='postgres',
            user='postgres',
            password=password,
            host='localhost',
            port='5432'
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        # Проверяем, существует ли база quizdb
        cursor.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = 'quizdb'")
        exists = cursor.fetchone()
        
        if not exists:
            cursor.execute('CREATE DATABASE quizdb')
            print("База данных 'quizdb' успешно создана!")
        else:
            print("База данных 'quizdb' уже существует.")
            
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"Ошибка при создании базы: {e}")
        print("Проверьте, запущен ли PostgreSQL и правильный ли пароль.")
        return

    # 2. Создаем таблицы через SQLAlchemy
    print("Создание таблиц...")
    with app.app_context():
        # Обновляем пароль в настройках приложения на тот, что ввел пользователь
        app.config['SQLALCHEMY_DATABASE_URI'] = f'postgresql+psycopg2://postgres:{password}@localhost:5432/quizdb'
        db.create_all()
    print("Все таблицы успешно созданы!")
    print("\n--- Настройка завершена! Теперь вы можете запустить сайт командой: python app.py ---")

if __name__ == '__main__':
    setup_database()