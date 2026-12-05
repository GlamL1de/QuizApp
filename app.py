import os
from datetime import timedelta
from flask import Flask, request, jsonify, render_template, redirect, url_for, session, flash
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required, get_jwt_identity, get_jwt
)
from models import db, User, Quiz, Question, Option, TokenBlocklist

app = Flask(__name__)
app.config['SECRET_KEY'] = 'ui-secret-key'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(days=1)
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
    'DATABASE_URL', 
    'postgresql+psycopg2://postgres@localhost:5432/quizdb'
)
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

# --- UI МАРШРУТЫ (РЕНДЕРИНГ СТРАНИЦ) ---

@app.route('/')
def index():
    # Если токен есть в сессии, идем на дашборд, иначе на страницу входа
    if 'access_token' in session:
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/login', methods=['POST'])
def ui_login():
    data = request.form
    user = User.query.filter_by(email=data.get('email')).first()
    if user and user.check_password(data.get('password')):
        # Создаем токен и сохраняем его в сессию браузера
        access_token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})
        session['access_token'] = access_token
        session['user_name'] = user.name
        return redirect(url_for('dashboard'))
    
    flash('Неверный email или пароль', 'danger')
    return redirect(url_for('index'))

@app.route('/register', methods=['POST'])
def ui_register():
    data = request.form
    if User.query.filter_by(email=data.get('email')).first():
        flash('Этот email уже занят', 'warning')
        return redirect(url_for('index'))
        
    user = User(email=data.get('email'), name=data.get('name'))
    user.set_password(data.get('password'))
    db.session.add(user)
    db.session.commit()
    
    flash('Аккаунт создан! Теперь войдите.', 'success')
    return redirect(url_for('index'))

@app.route('/logout', methods=['POST'])
def ui_logout():
    session.pop('access_token', None) # Удаляем токен из сессии
    session.pop('user_name', None)
    return redirect(url_for('index'))

# --- UI ДАШБОРД (ЗАЩИЩЕННЫЙ) ---

@app.route('/dashboard')
def dashboard():
    if 'access_token' not in session:
        return redirect(url_for('index'))
    
    # Получаем список квизов из БД
    quizzes = Quiz.query.all()
    return render_template('dashboard.html', quizzes=quizzes, name=session.get('user_name'))


@app.route('/quizzes/create_start', methods=['POST'])
def ui_create_start():
    if 'access_token' not in session:
        return redirect(url_for('index'))
    
    title = request.form.get('title')
    if title:
        return render_template('create_quiz.html', title=title)
    return redirect(url_for('dashboard'))

@app.route('/quizzes/save_quiz', methods=['POST'])
def ui_save_quiz():
    if 'access_token' not in session:
        return redirect(url_for('index'))
    
    title = request.form.get('title')
    questions_text = request.form.getlist('question_text[]')
    time_limits = request.form.getlist('time_limit[]')

    if not title or not questions_text:
        return "Ошибка: нет данных", 400

    from flask_jwt_extended import decode_token
    decoded = decode_token(session.get('access_token'))
    user_id = decoded['sub']
    
    quiz = Quiz(title=title, created_by=int(user_id))
    db.session.add(quiz)
    db.session.commit()

    for i in range(len(questions_text)):
        try:
            t_limit = int(time_limits[i])
            if t_limit > 0:
                if t_limit < 10: t_limit = 10
                if t_limit > 60: t_limit = 60
        except (ValueError, IndexError):
            t_limit = 0 
        
        q = Question(
            quiz_id=quiz.id, 
            text=questions_text[i], 
            time_limit=t_limit
        )
        db.session.add(q)
        db.session.commit()

        q_id = f"q_{i+1}"
        correct_option_str = request.form.get(f'correct_option_{q_id}')
        correct_idx = int(correct_option_str) - 1 if correct_option_str else 0
        
        has_correct_option = False
        
        for opt_num in range(1, 7):
            opt_text = request.form.getlist(f'option_{opt_num}[]')[i]
            if opt_text and opt_text.strip(): 
                is_correct = (opt_num - 1 == correct_idx)
                if is_correct:
                    has_correct_option = True
                o = Option(question_id=q.id, text=opt_text, is_correct=is_correct)
                db.session.add(o)
        
        if not has_correct_option:
            db.session.commit()
            if len(q.options) > 0:
                q.options[0].is_correct = True
        
        db.session.commit()

    return redirect(url_for('ui_view_quiz', quiz_id=quiz.id))


# --- ПРОСМОТР СТАТИСТИКИ КВИЗА ---

@app.route('/quizzes/<int:quiz_id>/view')
def ui_view_quiz(quiz_id):
    if 'access_token' not in session:
        return redirect(url_for('index'))
    
    quiz = db.session.get(Quiz, quiz_id)
    if not quiz:
        return "Квиз не найден", 404
        
    # Проверяем, является ли текущий пользователь создателем квиза
    from flask_jwt_extended import decode_token
    decoded = decode_token(session.get('access_token'))
    current_user_id = int(decoded['sub'])

    # Если это создатель — показываем правильные ответы (is_owner=True)
    is_owner = (quiz.created_by == current_user_id)
    
    return render_template('view_quiz.html', quiz=quiz, is_owner=is_owner)

# --- РЕДАКТИРОВАНИЕ ---

@app.route('/quizzes/<int:quiz_id>/edit_ui')
def ui_edit_quiz_ui(quiz_id):
    if 'access_token' not in session:
        return redirect(url_for('index'))
    
    quiz = db.session.get(Quiz, quiz_id)
    if not quiz:
        return "Квиз не найден", 404
        
    # Формируем данные для шаблона в том же формате, что и при создании
    questions_data = []
    for q in quiz.questions:
        options_list = []
        correct_index = 1
        for idx, opt in enumerate(q.options):
            options_list.append(opt.text)
            if opt.is_correct:
                correct_index = idx + 1
                
        questions_data.append({
            'text': q.text,
            'time_limit': q.time_limit,
            'options': options_list,
            'correct_idx': correct_index
        })
        
    return render_template('create_quiz.html', title=quiz.title, is_edit=True, quiz_id=quiz_id, existing_questions=questions_data)

@app.route('/quizzes/<int:quiz_id>/update_quiz', methods=['POST'])
def ui_update_quiz(quiz_id):
    if 'access_token' not in session:
        return redirect(url_for('index'))
    
    quiz = db.session.get(Quiz, quiz_id)
    if not quiz:
        return "Квиз не найден", 404
        
    title = request.form.get('title')
    if title:
        quiz.title = title
        
    # Удаляем старые вопросы и варианты
    for q in quiz.questions:
        db.session.delete(q)
    db.session.commit()

    # Сохраняем новые вопросы (точно так же, как при создании)
    questions_text = request.form.getlist('question_text[]')
    time_limits = request.form.getlist('time_limit[]')
    
    for i in range(len(questions_text)):
        try:
            t_limit = int(time_limits[i])
            if t_limit > 0:
                if t_limit < 10: t_limit = 10
                if t_limit > 60: t_limit = 60
        except (ValueError, IndexError):
            t_limit = 0 
        
        q = Question(quiz_id=quiz.id, text=questions_text[i], time_limit=t_limit)
        db.session.add(q)
        db.session.commit()

        q_id = f"q_{i+1}"
        correct_option_str = request.form.get(f'correct_option_{q_id}')
        correct_idx = int(correct_option_str) - 1 if correct_option_str else 0
        
        has_correct_option = False
        for opt_num in range(1, 7):
            opt_text = request.form.getlist(f'option_{opt_num}[]')[i]
            if opt_text and opt_text.strip(): 
                is_correct = (opt_num - 1 == correct_idx)
                if is_correct:
                    has_correct_option = True
                o = Option(question_id=q.id, text=opt_text, is_correct=is_correct)
                db.session.add(o)
        
        if not has_correct_option:
            db.session.commit()
            if len(q.options) > 0:
                q.options[0].is_correct = True
        db.session.commit()

    return redirect(url_for('ui_view_quiz', quiz_id=quiz.id))

@app.route('/quizzes/<int:quiz_id>/delete', methods=['POST'])
def ui_delete_quiz_full(quiz_id):
    if 'access_token' not in session:
        return redirect(url_for('index'))
    quiz = db.session.get(Quiz, quiz_id)
    if quiz:
        db.session.delete(quiz)
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/questions/<int:question_id>/delete', methods=['POST'])
def ui_delete_question(question_id):
    if 'access_token' not in session:
        return redirect(url_for('index'))
    q = db.session.get(Question, question_id)
    if q:
        quiz_id = q.quiz_id
        db.session.delete(q)
        db.session.commit()
        return redirect(url_for('ui_view_quiz', quiz_id=quiz_id))
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    
    print("Сервер запускается...") # <-- Проверка
    app.run(host='0.0.0.0', port=5000, debug=True)