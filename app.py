from flask import Flask, request, jsonify
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required, get_jwt_identity, get_jwt
)
from models import db, User, Quiz, Question, Option, TokenBlocklist

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql+psycopg2://postgres@localhost:5432/quizdb'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JSON_AS_ASCII'] = False
app.config['JWT_SECRET_KEY'] = 'super-secret-key'

jwt = JWTManager(app)
db.init_app(app)

# --- ПРОВЕРКА BLACKLIST ---
@jwt.token_in_blocklist_loader
def check_if_token_revoked(jwt_header, jwt_payload: dict) -> bool:
    jti = jwt_payload["jti"]
    token = db.session.query(TokenBlocklist.id).filter_by(jti=jti).scalar()
    return token is not None

# --- АУТЕНТИФИКАЦИЯ ---

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    if not data or not data.get('email') or not data.get('password'):
        return jsonify({"error": "Не хватает данных"}), 400
    if User.query.filter_by(email=data['email']).first():
        return jsonify({"error": "Email уже занят"}), 409

    user = User(email=data['email'], name=data.get('name', 'Игрок'), role=data.get('role', 'participant'))
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()
    return jsonify({"message": "Пользователь создан", "user": user.to_dict()}), 201

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    user = User.query.filter_by(email=data.get('email')).first()
    if user and user.check_password(data.get('password')):
        # Добавляем роль в токен
        additional_claims = {"role": user.role}
        access_token = create_access_token(identity=str(user.id), additional_claims=additional_claims)
        return jsonify({"access_token": access_token}), 200
    return jsonify({"error": "Неверный email или пароль"}), 401

# --- УПРАВЛЕНИЕ ПОЛЬЗОВАТЕЛЕМ ---

@app.route('/api/logout', methods=['POST'])
@jwt_required()
def logout():
    jti = get_jwt()["jti"]
    db.session.add(TokenBlocklist(jti=jti))
    db.session.commit()
    return jsonify({"message": "Токен отозван. Выход выполнен."}), 200

@app.route('/api/change-password', methods=['PUT'])
@jwt_required()
def change_password():
    current_user_id = get_jwt_identity()
    user = db.session.get(User, current_user_id)
    data = request.json
    
    if not user.check_password(data.get('old_password')):
        return jsonify({"error": "Неверный текущий пароль"}), 401
        
    user.set_password(data.get('new_password'))
    db.session.commit()
    return jsonify({"message": "Пароль успешно изменен"}), 200

# --- CRUD ДЛЯ КВИЗОВ (С проверкой ролей) ---

@app.route('/api/quizzes', methods=['GET'])
def get_quizzes():
    quizzes = Quiz.query.all()
    return jsonify([q.to_dict() for q in quizzes]), 200

@app.route('/api/quizzes', methods=['POST'])
@jwt_required()
def create_quiz():
    current_user_id = get_jwt_identity()
    data = request.json
    quiz = Quiz(title=data['title'], created_by=current_user_id)
    db.session.add(quiz)
    db.session.commit()
    return jsonify(quiz.to_dict()), 201

@app.route('/api/quizzes/<int:quiz_id>', methods=['DELETE'])
@jwt_required()
def delete_quiz(quiz_id):
    current_user_id = get_jwt_identity()
    claims = get_jwt() # Получаем данные токена (включая роль)
    
    quiz = db.session.get(Quiz, quiz_id)
    if not quiz:
        return jsonify({"error": "Квиз не найден"}), 404
        
    # Проверка прав: удалить может только создатель ИЛИ администратор (если роль host)
    if quiz.created_by != int(current_user_id) and claims.get("role") != "admin":
        return jsonify({"error": "У вас нет прав на удаление этого квиза"}), 403
        
    db.session.delete(quiz)
    db.session.commit()
    return jsonify({"message": "Квиз удален"}), 200

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='127.0.0.1', port=5000, debug=True)