import os
from datetime import timedelta
from flask import Flask, request, jsonify, render_template, redirect, url_for, session, flash
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required, get_jwt_identity, get_jwt
)
from models import db, User, Quiz, Question, Option, TokenBlocklist, QuizAttempt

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


def create_demo_data():
    with app.app_context():
        # Проверяем, есть ли уже демо-пользователь
        user = User.query.filter_by(email='demo@test.com').first()
        if not user:
            # Если нет, создаем пользователя и квизы
            user = User(email='demo@test.com', name='Демо Пользователь')
            user.set_password('12345')
            db.session.add(user)
            db.session.commit()

            # Квиз 1: Python (5 вопросов)
            quiz1 = Quiz(title="Основы Python", created_by=user.id)
            db.session.add(quiz1)
            db.session.commit()

            python_questions = [
                {"text": "Какая функция используется для вывода текста на экран в Python?", "options": ["print()", "input()", "len()", "type()"], "correct": 0},
                {"text": "Какой тип данных используется для хранения целых чисел?", "options": ["str", "int", "float", "list"], "correct": 1},
                {"text": "Как создать список в Python?", "options": ["(1, 2, 3)", "[1, 2, 3]", "{1, 2, 3}", "<1, 2, 3>"], "correct": 1},
                {"text": "Какой оператор используется для проверки равенства?", "options": ["=", "==", "!=", "=>"], "correct": 1},
                {"text": "Что выведет код: print(2 ** 3)?", "options": ["6", "8", "9", "5"], "correct": 1}
            ]

            for q_data in python_questions:
                q = Question(quiz_id=quiz1.id, text=q_data["text"], time_limit=20)
                db.session.add(q)
                db.session.commit()
                for i, opt_text in enumerate(q_data["options"]):
                    o = Option(question_id=q.id, text=opt_text, is_correct=(i == q_data["correct"]))
                    db.session.add(o)
                db.session.commit()

            # Квиз 2: География (10 вопросов)
            quiz2 = Quiz(title="Вокруг света", created_by=user.id)
            db.session.add(quiz2)
            db.session.commit()

            geo_questions = [
                {"text": "Столица Франции?", "options": ["Лондон", "Берлин", "Париж", "Мадрид"], "correct": 2},
                {"text": "Самая длинная река в мире?", "options": ["Амазонка", "Нил", "Янцзы", "Миссисипи"], "correct": 1},
                {"text": "На каком континенте находится Египет?", "options": ["Азия", "Африка", "Европа", "Австралия"], "correct": 1},
                {"text": "Самое большое озеро в мире?", "options": ["Байкал", "Виктория", "Каспийское море", "Верхнее"], "correct": 2},
                {"text": "Какая страна имеет самую большую площадь?", "options": ["Канада", "Китай", "США", "Россия"], "correct": 3},
                {"text": "Столица Японии?", "options": ["Пекин", "Сеул", "Токио", "Бангкок"], "correct": 2},
                {"text": "В какой стране находятся пирамиды Гизы?", "options": ["Мексика", "Египет", "Перу", "Индия"], "correct": 1},
                {"text": "Какой океан самый большой?", "options": ["Атлантический", "Индийский", "Тихий", "Северный Ледовитый"], "correct": 2},
                {"text": "Столица Австралии?", "options": ["Сидней", "Мельбурн", "Канберра", "Брисбен"], "correct": 2},
                {"text": "Самая высокая гора в мире?", "options": ["Эльбрус", "Килиманджаро", "Эверест", "Монблан"], "correct": 2}
            ]

            for q_data in geo_questions:
                q = Question(quiz_id=quiz2.id, text=q_data["text"], time_limit=15)
                db.session.add(q)
                db.session.commit()
                for i, opt_text in enumerate(q_data["options"]):
                    o = Option(question_id=q.id, text=opt_text, is_correct=(i == q_data["correct"]))
                    db.session.add(o)
                db.session.commit()
            
            print("Демо-данные (2 квиза) успешно добавлены в базу!")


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
    
    search_query = request.args.get('q', '').strip()
    
    if search_query:
        # Ищем по подстроке (ilike — регистронезависимый поиск)
        quizzes = Quiz.query.filter(Quiz.title.ilike(f'%{search_query}%')).all()
    else:
        quizzes = Quiz.query.all()
        
    return render_template('dashboard.html', quizzes=quizzes, name=session.get('user_name'), search_query=search_query)

@app.route('/my_quizzes')
def my_quizzes():
    if 'access_token' not in session:
        return redirect(url_for('index'))
    
    from flask_jwt_extended import decode_token
    decoded = decode_token(session.get('access_token'))
    current_user_id = int(decoded['sub'])
    
    search_query = request.args.get('q', '').strip()
    
    # Базовый запрос (только мои квизы)
    query = Quiz.query.filter_by(created_by=current_user_id)
    
    # Если есть поисковый запрос, добавляем фильтр по названию
    if search_query:
        query = query.filter(Quiz.title.ilike(f'%{search_query}%'))
        
    user_quizzes = query.all()
    
    return render_template('my_quizzes.html', quizzes=user_quizzes, name=session.get('user_name'), search_query=search_query)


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

    return redirect(url_for('ui_view_quiz', quiz_id=quiz.id, from_my='1'))


# --- ПРОСМОТР СТАТИСТИКИ КВИЗА ---

@app.route('/quizzes/<int:quiz_id>/view')
def ui_view_quiz(quiz_id):
    if 'access_token' not in session:
        return redirect(url_for('index'))
    
    quiz = db.session.get(Quiz, quiz_id)
    if not quiz:
        return "Квиз не найден", 404
        
    from flask_jwt_extended import decode_token
    decoded = decode_token(session.get('access_token'))
    current_user_id = int(decoded['sub'])
    
    # Проверяем, является ли пользователь автором
    is_owner = (quiz.created_by == current_user_id)
    
    # Проверяем, пришел ли пользователь из раздела "Мои квизы" (через параметр ?from_my=1 в URL)
    from_my_quizzes = request.args.get('from_my') == '1'
    
    # Кнопки показываем только если это автор И он пришел из "Моих квизов"
    show_controls = is_owner and from_my_quizzes
    
    return render_template('view_quiz.html', quiz=quiz, is_owner=is_owner, show_controls=show_controls, current_user_id=current_user_id)

# --- ПРОХОЖДЕНИЕ КВИЗА ---

@app.route('/quizzes/<int:quiz_id>/play')
def ui_play_quiz(quiz_id):
    if 'access_token' not in session:
        return redirect(url_for('index'))
    quiz = db.session.get(Quiz, quiz_id)
    if not quiz:
        return "Квиз не найден", 404
    return render_template('play_quiz.html', quiz=quiz)

@app.route('/api/quizzes/<int:quiz_id>/submit', methods=['POST'])
def api_submit_quiz(quiz_id):
    if 'access_token' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    from flask_jwt_extended import decode_token
    decoded = decode_token(session.get('access_token'))
    user_id = int(decoded['sub'])
    
    data = request.json
    answers = data.get('answers', {})
    time_spent = data.get('time_spent', 0)
    
    quiz = db.session.get(Quiz, quiz_id)
    if not quiz:
        return jsonify({"error": "Quiz not found"}), 404

    score = 0
    total_q = len(quiz.questions)
    
    for q in quiz.questions:
        user_choice_id = answers.get(str(q.id))
        correct_opt = next((opt for opt in q.options if opt.is_correct), None)
        
        if correct_opt and user_choice_id == correct_opt.id:
            score += 1

    # Сохраняем результат
    attempt = QuizAttempt(
        user_id=user_id,
        quiz_id=quiz_id,
        score=score,
        total_questions=total_q,
        time_spent=time_spent
    )
    db.session.add(attempt)
    db.session.commit()

    return jsonify({
        "message": "Success", 
        "score": score, 
        "total": total_q,
        "attempt_id": attempt.id
    }), 200

@app.route('/my_results')
def my_results():
    if 'access_token' not in session:
        return redirect(url_for('index'))
    
    from flask_jwt_extended import decode_token
    decoded = decode_token(session.get('access_token'))
    user_id = int(decoded['sub'])
    
    attempts = QuizAttempt.query.filter_by(user_id=user_id).order_by(QuizAttempt.completed_at.desc()).all()
    return render_template('my_results.html', attempts=attempts, name=session.get('user_name'))

@app.route('/results/<int:attempt_id>')
def view_result_details(attempt_id):
    if 'access_token' not in session:
        return redirect(url_for('index'))
    
    attempt = db.session.get(QuizAttempt, attempt_id)
    if not attempt:
        return "Результат не найден", 404
        
    return render_template('result_details.html', attempt=attempt)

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

    return redirect(url_for('ui_view_quiz', quiz_id=quiz.id, from_my='1'))

@app.route('/quizzes/<int:quiz_id>/delete', methods=['POST'])
def ui_delete_quiz_full(quiz_id):
    if 'access_token' not in session:
        return redirect(url_for('index'))
    quiz = db.session.get(Quiz, quiz_id)
    if quiz:
        db.session.delete(quiz)
        db.session.commit()
    return redirect(url_for('my_quizzes'))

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
        db.create_all() # Создаем таблицы, если их нет
    
    create_demo_data() # Запускаем проверку и добавление демо-данных
    
    print("Сервер запускается...")
    app.run(host='0.0.0.0', port=5000, debug=True)