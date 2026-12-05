from app import app
from models import db, User, Quiz, Question, Option

with app.app_context():
    # Создаем ведущего
    host = User(email='host@test.com', name='Quiz Master', role='host')
    host.set_password('12345')
    db.session.add(host)
    db.session.commit() # Сохраняем, чтобы получить ID

    # Создаем квиз
    quiz = Quiz(title='Мой первый квиз', created_by=host.id)
    db.session.add(quiz)
    db.session.commit()

    # Создаем вопрос и ответы
    q1 = Question(quiz_id=quiz.id, text='Сколько будет 2+2?')
    db.session.add(q1)
    db.session.commit()

    db.session.add_all([
        Option(question_id=q1.id, text='4', is_correct=True),
        Option(question_id=q1.id, text='5', is_correct=False),
        Option(question_id=q1.id, text='3', is_correct=False)
    ])
    db.session.commit()
    print("Тестовые данные успешно добавлены!")