from flask import Flask, request, jsonify
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from models import db, User, Quiz, Question, Option

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql+psycopg2://postgres@localhost:5432/quizdb'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JSON_AS_ASCII'] = False

# Настройка JWT
app.config['JWT_SECRET_KEY'] = 'super-secret-key'  # В реальном проекте храните в переменных окружения!
jwt = JWTManager(app)

db.init_app(app)

# --- АУТЕНТИФИКАЦИЯ ---

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    if not data or not data.get('email') or not data.get('password'):
        return jsonify({"error": "Не хватает данных"}), 400
    if User.query.filter_by(email=data['email']).first():
        return jsonify({"error": "Email уже занят"}), 409

    user = User(email=data['email'], name=data.get('name', 'Игрок'), role=data.get('role', 'host'))
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()
    return jsonify({"message": "Пользователь создан", "user": user.to_dict()}), 201

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    user = User.query.filter_by(email=data.get('email')).first()
    if user and user.check_password(data.get('password')):
        access_token = create_access_token(identity=str(user.id))
        return jsonify({"access_token": access_token}), 200
    return jsonify({"error": "Неверный email или пароль"}), 401

# --- CRUD ДЛЯ КВИЗОВ (Защищено токеном) ---

@app.route('/api/quizzes', methods=['GET'])
def get_quizzes():
    quizzes = Quiz.query.all()
    return jsonify([q.to_dict() for q in quizzes]), 200

@app.route('/api/quizzes/<int:quiz_id>', methods=['GET'])
def get_quiz(quiz_id):
    quiz = db.session.get(Quiz, quiz_id)
    if not quiz:
        return jsonify({"error": "Квиз не найден"}), 404
    return jsonify(quiz.to_dict()), 200

@app.route('/api/quizzes', methods=['POST'])
@jwt_required()
def create_quiz():
    current_user_id = get_jwt_identity()
    data = request.json
    if not data or not data.get('title'):
        return jsonify({"error": "Название квиза обязательно"}), 400
        
    quiz = Quiz(title=data['title'], created_by=current_user_id)
    db.session.add(quiz)
    db.session.commit()
    return jsonify(quiz.to_dict()), 201

@app.route('/api/quizzes/<int:quiz_id>', methods=['PUT'])
@jwt_required()
def update_quiz(quiz_id):
    quiz = db.session.get(Quiz, quiz_id)
    if not quiz:
        return jsonify({"error": "Квиз не найден"}), 404
        
    data = request.json
    quiz.title = data.get('title', quiz.title)
    db.session.commit()
    return jsonify(quiz.to_dict()), 200

@app.route('/api/quizzes/<int:quiz_id>', methods=['DELETE'])
@jwt_required()
def delete_quiz(quiz_id):
    quiz = db.session.get(Quiz, quiz_id)
    if not quiz:
        return jsonify({"error": "Квиз не найден"}), 404
        
    db.session.delete(quiz)
    db.session.commit()
    return jsonify({"message": "Квиз удален"}), 200

# --- CRUD ДЛЯ ВОПРОСОВ ---

@app.route('/api/quizzes/<int:quiz_id>/questions', methods=['POST'])
@jwt_required()
def create_question(quiz_id):
    data = request.json
    question = Question(quiz_id=quiz_id, text=data.get('text'))
    db.session.add(question)
    db.session.commit()
    return jsonify(question.to_dict()), 201

# --- ЗАПУСК СЕРВЕРА ---
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='127.0.0.1', port=5000, debug=True)