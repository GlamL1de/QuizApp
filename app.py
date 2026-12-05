from flask import Flask, request, jsonify
from models import db, User, Quiz, Question, Option

app = Flask(__name__)
app.config['JSON_AS_ASCII'] = False
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql+psycopg2://postgres@localhost:5432/quizdb'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# --- API ЭНДПОИНТЫ ---

# 1. Получить список всех квизов
@app.route('/api/quizzes', methods=['GET'])
def get_quizzes():
    quizzes = Quiz.query.all()
    return jsonify([{"id": q.id, "title": q.title} for q in quizzes])

# 2. Получить вопросы для конкретного квиза (без правильных ответов)
@app.route('/api/quizzes/<int:quiz_id>/questions', methods=['GET'])
def get_questions(quiz_id):
    questions = Question.query.filter_by(quiz_id=quiz_id).all()
    result = []
    for q in questions:
        result.append({
            'id': q.id,
            'text': q.text,
            'options': [{'id': o.id, 'text': o.text} for o in q.options]
        })
    return jsonify(result)

# 3. Регистрация нового пользователя
@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    if not data or not data.get('email') or not data.get('password'):
        return jsonify({"error": "Не хватает данных"}), 400
        
    user = User(email=data['email'], name=data.get('name', 'Игрок'))
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()
    return jsonify({"message": "Пользователь создан", "id": user.id}), 201

# --- ЗАПУСК СЕРВЕРА ---
if __name__ == '__main__':
    with app.app_context():
        db.create_all() # На случай, если таблиц нет
    
    print("Сервер запущен. Откройте http://127.0.0.1:5000/api/quizzes в браузере")
    app.run(host='127.0.0.1', port=5000, debug=True)