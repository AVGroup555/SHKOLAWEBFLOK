import os
import sys
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import random
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from flask import send_file
import io
from functools import wraps
import numpy as np
import webbrowser
import threading

# Определяем директорию для базы данных (рядом с .exe или в текущей директории)
if getattr(sys, 'frozen', False):
    # Если запущено как .exe, используем директорию .exe
    base_dir = os.path.dirname(sys.executable)
else:
    # Если запущено как скрипт, используем текущую директорию
    base_dir = os.path.dirname(os.path.abspath(__file__))

# Путь к базе данных
db_path = os.path.join(base_dir, 'schoolroom.db')

# Инициализация Flask
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SECRET_KEY'] = 'your-secret-key'
app.config['SESSION_PERMANENT'] = False
app.config['SESSION_TYPE'] = 'filesystem'
db = SQLAlchemy(app)

# Модели
class Teacher(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), nullable=False, unique=True)
    password = db.Column(db.String(100), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)

class Class(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    students = db.relationship('Student', backref='class', lazy=True)

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'))
    attendances = db.relationship('Attendance', backref='student', lazy=True, cascade="all, delete-orphan")
    grades = db.relationship('Grade', backref='student', lazy=True, cascade="all, delete-orphan")

class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    present = db.Column(db.Boolean, default=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'))

class Grade(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    value = db.Column(db.Integer, nullable=False)
    date = db.Column(db.Date)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'))

# Инициализация базы данных и тестовых данных при первом запуске
with app.app_context():
    if not os.path.exists(db_path):
        print("База данных не найдена, выполняется инициализация...")
        # Создаём таблицы
        db.create_all()

        # Добавление тестовых данных (логика из init_db.py)
        classes = [
            Class(name='10А'),
            Class(name='11Б'),
        ]
        db.session.add_all(classes)
        db.session.commit()

        subjects = [
            Subject(name='Математика'),
            Subject(name='Русский язык'),
            Subject(name='География')
        ]
        teacher = Teacher(username='teacherudh', password='password123', full_name='Иванов Иван Иванович')
        students = [
            Student(full_name='Иванов Иван', class_id=1),
            Student(full_name='Петров Петр', class_id=1),
            Student(full_name='Сидоров Сидор', class_id=2),
            Student(full_name='Алексеев Алексей', class_id=2),
            Student(full_name='Смирнов Сергей', class_id=1),
            Student(full_name='Козлов Кирилл', class_id=2),
            Student(full_name='Морозов Максим', class_id=1),
            Student(full_name='Васильев Виктор', class_id=2),
            Student(full_name='Егоров Евгений', class_id=1),
            Student(full_name='Фёдоров Фёдор', class_id=2),
            Student(full_name='Николаев Николай', class_id=1),
            Student(full_name='Дмитриев Дмитрий', class_id=2)
        ]
        db.session.add_all(subjects)
        db.session.add(teacher)
        db.session.add_all(students)
        db.session.commit()

        base_date = datetime.now().date() - timedelta(days=7)
        for day in range(20):
            current_date = base_date + timedelta(days=day)
            if current_date.weekday() >= 5:
                continue
            for student in students:
                for subject in subjects:
                    is_present = random.random() < 0.8
                    attendance = Attendance(
                        date=current_date,
                        present=is_present,
                        student_id=student.id,
                        subject_id=subject.id
                    )
                    db.session.add(attendance)
                    if random.random() < 0.8:
                        grade_value = random.randint(2, 5)
                        grade = Grade(
                            value=grade_value,
                            date=current_date,
                            student_id=student.id,
                            subject_id=subject.id
                        )
                        db.session.add(grade)
        db.session.commit()
        print("Тестовые данные успешно добавлены!")
    else:
        # Если база данных существует, просто создаём таблицы (если их нет)
        db.create_all()

# Функция для проверки авторизации
def login_required(f):
    def wrapper(*args, **kwargs):
        if 'teacher_id' not in session:
            flash('Пожалуйста, войдите в систему.', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

# Очистка сессии при каждом запросе к главной странице
@app.before_request
def clear_session_on_index():
    if request.endpoint == 'index':
        session.clear()

# Маршруты
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        teacher = Teacher.query.filter_by(username=username, password=password).first()
        if teacher:
            session['teacher_id'] = teacher.id
            flash('Вход успешен!', 'success')
            return redirect(url_for('class_list'))
        else:
            flash('Неверный логин или пароль.', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        full_name = request.form['full_name']
        if Teacher.query.filter_by(username=username).first():
            flash('Пользователь с таким логином уже существует.', 'danger')
        else:
            new_teacher = Teacher(username=username, password=password, full_name=full_name)
            db.session.add(new_teacher)
            db.session.commit()
            session['teacher_id'] = new_teacher.id
            flash('Регистрация успешна!', 'success')
            return redirect(url_for('class_list'))
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Вы вышли из системы.', 'success')
    return redirect(url_for('index'))

@app.route('/classes')
@login_required
def class_list():
    classes = Class.query.all()
    return render_template('classes.html', classes=classes)

@app.route('/class/<int:class_id>')
@login_required
def class_detail(class_id):
    class_ = Class.query.get_or_404(class_id)
    students = sorted(class_.students, key=lambda student: student.full_name)
    return render_template('class_detail.html', class_=class_, students=students)

@app.route('/student/add', methods=['GET', 'POST'])
@login_required
def add_student():
    if request.method == 'POST':
        try:
            full_name = request.form['full_name']
            class_id = request.form['class_id']
            new_student = Student(
                full_name=full_name,
                class_id=class_id
            )
            db.session.add(new_student)
            db.session.commit()
            flash('Ученик успешно добавлен', 'success')
            return redirect(url_for('class_detail', class_id=class_id))
        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка: {str(e)}', 'error')
    classes = Class.query.all()
    return render_template('student_form.html', classes=classes)

@app.route('/student/delete/<int:student_id>', methods=['POST'])
@login_required
def delete_student(student_id):
    student = Student.query.get_or_404(student_id)
    class_id = student.class_id
    try:
        db.session.delete(student)
        db.session.commit()
        flash('Ученик успешно удалён', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при удалении: {str(e)}', 'error')
    return redirect(url_for('class_detail', class_id=class_id))

@app.route('/attendance', methods=['GET', 'POST'])
@login_required
def attendance():
    classes = Class.query.all()
    subjects = Subject.query.all()
    selected_class = None
    selected_subject = None
    selected_date = None
    students = []
    attendance_records = {}

    if request.method == 'POST':
        try:
            class_id = request.form.get('class_id')
            subject_id = request.form.get('subject_id')
            selected_date = request.form.get('date')

            if not class_id or not subject_id or not selected_date:
                flash('Пожалуйста, выберите класс, предмет и дату.', 'danger')
                return redirect(url_for('attendance'))

            date = datetime.strptime(selected_date, '%Y-%m-%d').date()
            selected_class = Class.query.get_or_404(class_id)
            selected_subject = Subject.query.get_or_404(subject_id)
            students = sorted(selected_class.students, key=lambda student: student.full_name)

            for student in students:
                attendance_record = Attendance.query.filter_by(
                    student_id=student.id,
                    subject_id=subject_id,
                    date=date
                ).first()
                attendance_records[student.id] = attendance_record

            if 'submit_attendance' in request.form:
                for student in students:
                    present = f'present_{student.id}' in request.form
                    print(f"Student {student.full_name} (ID: {student.id}), Present: {present}")

                    attendance_record = Attendance.query.filter_by(
                        student_id=student.id,
                        subject_id=subject_id,
                        date=date
                    ).first()

                    if attendance_record:
                        attendance_record.present = present
                        print(f"Updated attendance for {student.full_name}: Present = {present}")
                    else:
                        new_attendance = Attendance(
                            date=date,
                            present=present,
                            student_id=student.id,
                            subject_id=subject_id
                        )
                        db.session.add(new_attendance)
                        print(f"Added new attendance for {student.full_name}: Present = {present}")

                db.session.commit()
                saved_records = Attendance.query.filter_by(subject_id=subject_id, date=date).all()
                print(f"Saved attendance records: {[(rec.student_id, rec.present) for rec in saved_records]}")
                flash('Посещаемость успешно сохранена.', 'success')
                return redirect(url_for('attendance'))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка: {str(e)}', 'error')
            print(f"Error: {str(e)}")

    return render_template(
        'attendance.html',
        classes=classes,
        subjects=subjects,
        selected_class=selected_class,
        selected_subject=selected_subject,
        selected_date=selected_date,
        students=students,
        attendance_records=attendance_records
    )

@app.route('/grades', methods=['GET', 'POST'])
@login_required
def grades():
    classes = Class.query.all()
    subjects = Subject.query.all()
    selected_class = None
    selected_subject = None
    selected_date = None
    students = []
    grade_records = {}

    if request.method == 'POST':
        try:
            class_id = request.form.get('class_id')
            subject_id = request.form.get('subject_id')
            selected_date = request.form.get('date')

            if not class_id or not subject_id or not selected_date:
                flash('Пожалуйста, выберите класс, предмет и дату.', 'danger')
                return redirect(url_for('grades'))

            date = datetime.strptime(selected_date, '%Y-%m-%d').date()
            selected_class = Class.query.get_or_404(class_id)
            selected_subject = Subject.query.get_or_404(subject_id)
            students = sorted(selected_class.students, key=lambda student: student.full_name)

            for student in students:
                grade_record = Grade.query.filter_by(
                    student_id=student.id,
                    subject_id=subject_id,
                    date=date
                ).first()
                grade_records[student.id] = grade_record

            if 'submit_grades' in request.form:
                for student in students:
                    grade_value = request.form.get(f'grade_{student.id}')
                    if grade_value and grade_value.isdigit():
                        grade_value = int(grade_value)
                        grade_record = Grade.query.filter_by(
                            student_id=student.id,
                            subject_id=subject_id,
                            date=date
                        ).first()

                        if grade_record:
                            grade_record.value = grade_value
                        else:
                            new_grade = Grade(
                                value=grade_value,
                                date=date,
                                student_id=student.id,
                                subject_id=subject_id
                            )
                            db.session.add(new_grade)

                db.session.commit()
                flash('Оценки успешно сохранены.', 'success')
                return redirect(url_for('grades'))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка: {str(e)}', 'error')

    return render_template(
        'grades.html',
        classes=classes,
        subjects=subjects,
        selected_class=selected_class,
        selected_subject=selected_subject,
        selected_date=selected_date,
        students=students,
        grade_records=grade_records
    )

@app.route('/reports', methods=['GET', 'POST'])
@login_required
def reports():
    classes = Class.query.all()
    subjects = Subject.query.all()
    selected_class = None
    selected_subject = None
    student_data = []

    if request.method == 'POST':
        try:
            class_id = request.form.get('class_id')
            subject_id = request.form.get('subject_id')
            start_date = request.form.get('start_date')
            end_date = request.form.get('end_date')

            if not class_id or not subject_id or not start_date or not end_date:
                flash('Пожалуйста, выберите класс, предмет и диапазон дат.', 'danger')
                return redirect(url_for('reports'))

            selected_class = Class.query.get_or_404(class_id)
            selected_subject = Subject.query.get_or_404(subject_id)
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
            students = sorted(selected_class.students, key=lambda student: student.full_name)

            for student in students:
                attendance_records = Attendance.query.filter(
                    Attendance.student_id == student.id,
                    Attendance.subject_id == subject_id,
                    Attendance.date >= start_date,
                    Attendance.date <= end_date
                ).all()
                total_days = len(attendance_records)
                present_days = sum(1 for record in attendance_records if record.present)
                attendance_percentage = (present_days / total_days * 100) if total_days > 0 else 0

                print(f"Student: {student.full_name}, Total Days: {total_days}, Present Days: {present_days}, Percentage: {attendance_percentage}%")

                grades = Grade.query.filter(
                    Grade.student_id == student.id,
                    Grade.subject_id == subject_id,
                    Grade.date >= start_date,
                    Grade.date <= end_date
                ).all()
                grade_values = [grade.value for grade in grades]
                average_grade = sum(grade_values) / len(grade_values) if grade_values else None

                student_data.append({
                    'full_name': student.full_name,
                    'attendance_percentage': round(attendance_percentage, 2),
                    'grades': grade_values,
                    'average_grade': round(average_grade, 2) if average_grade else None,
                    'total_days': total_days,
                    'present_days': present_days
                })

            if 'export_pdf' in request.form:
                output = io.BytesIO()
                doc = SimpleDocTemplate(output, pagesize=letter)
                styles = getSampleStyleSheet()
                elements = []

                from reportlab.pdfbase import pdfmetrics
                from reportlab.pdfbase.ttfonts import TTFont
                pdfmetrics.registerFont(TTFont('DejaVuSans', 'DejaVuSans.ttf'))

                styles['Title'].fontName = 'DejaVuSans'
                styles['Normal'].fontName = 'DejaVuSans'

                title = Paragraph(
                    f"Отчёт по классу {selected_class.name} ({selected_subject.name}) с {start_date} по {end_date}",
                    styles['Title'])
                elements.append(title)

                table_data = [['ФИО', 'Посещаемость (%)', 'Оценки', 'Средняя оценка']]
                for student in student_data:
                    table_data.append([
                        student['full_name'],
                        f"{student['attendance_percentage']}%",
                        ', '.join(map(str, student['grades'])) if student['grades'] else 'Нет оценок',
                        str(student['average_grade']) if student['average_grade'] else 'Нет оценок'
                    ])

                table = Table(table_data)
                table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, -1), 'DejaVuSans'),
                    ('FONTSIZE', (0, 0), (-1, 0), 14),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                    ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
                    ('FONTSIZE', (0, 1), (-1, -1), 12),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black)
                ]))
                elements.append(table)

                doc.build(elements)
                output.seek(0)
                return send_file(output, as_attachment=True,
                                 download_name=f"report_{selected_class.name}_{selected_subject.name}.pdf",
                                 mimetype='application/pdf')

        except Exception as e:
            flash(f'Ошибка: {str(e)}', 'error')

    return render_template(
        'reports.html',
        classes=classes,
        subjects=subjects,
        selected_class=selected_class,
        selected_subject=selected_subject,
        student_data=student_data if student_data else None,
        start_date=start_date.strftime('%Y-%m-%d') if 'start_date' in locals() else '',
        end_date=end_date.strftime('%Y-%m-%d') if 'end_date' in locals() else ''
    )

@app.route('/forecast', methods=['GET'])
@login_required
def forecast():
    students = Student.query.all()
    subjects = Subject.query.all()
    selected_student = None
    selected_subject = None
    table_data = []
    future_forecast = None
    mean_absolute_error = None
    mean_squared_error = None
    chart_labels = []
    chart_actuals = []
    chart_forecasts = []

    student_id = request.args.get('student_id')
    subject_id = request.args.get('subject_id')

    if student_id and subject_id:
        selected_student = Student.query.get_or_404(student_id)
        selected_subject = Subject.query.get_or_404(subject_id)
        grades = Grade.query.filter_by(student_id=student_id, subject_id=subject_id).order_by(Grade.date).all()

        if grades:
            values = [grade.value for grade in grades]
            dates = [grade.date for grade in grades]
            n = len(values)
            window_size = 3

            forecasts = [None] * window_size
            if n >= window_size:
                for i in range(window_size, n):
                    forecast_i = sum(values[i-window_size:i]) / window_size
                    forecasts.append(forecast_i)
                future_forecast = sum(values[-window_size:]) / window_size
            else:
                forecasts = [None] * n

            table_data = [{
                'date': date,
                'actual': value,
                'forecast': forecasts[i] if i >= window_size else None,
                'error': value - forecasts[i] if i >= window_size else None,
                'abs_error': abs(value - forecasts[i]) if i >= window_size else None,
                'squared_error': (value - forecasts[i]) ** 2 if i >= window_size else None
            } for i, (value, date) in enumerate(zip(values, dates))]

            if n > window_size:
                abs_errors = [row['abs_error'] for row in table_data if row['abs_error'] is not None]
                squared_errors = [row['squared_error'] for row in table_data if row['squared_error'] is not None]
                mean_absolute_error = sum(abs_errors) / len(abs_errors) if abs_errors else None
                mean_squared_error = sum(squared_errors) / len(squared_errors) if squared_errors else None
            else:
                if n < window_size:
                    flash(f'Недостаточно данных для прогноза (нужно минимум {window_size} оценки).', 'warning')

            chart_labels = [str(date) for date in dates]
            chart_actuals = values
            chart_forecasts = [f if f is not None else None for f in forecasts]

    return render_template('forecast.html',
                          students=students,
                          subjects=subjects,
                          selected_student=selected_student,
                          selected_subject=selected_subject,
                          table_data=table_data,
                          future_forecast=future_forecast,
                          mean_absolute_error=mean_absolute_error,
                          mean_squared_error=mean_squared_error,
                          chart_labels=chart_labels,
                          chart_actuals=chart_actuals,
                          chart_forecasts=chart_forecasts)

@app.route('/student_search', methods=['GET'])
@login_required
def student_search():
    query = request.args.get('query', '').strip()
    if not query:
        flash('Пожалуйста, введите фамилию ученика для поиска.', 'danger')
        return redirect(url_for('class_list'))

    student = Student.query.filter(Student.full_name.ilike(f'{query}%')).first()
    if not student:
        flash(f'Ученик с фамилией "{query}" не найден.', 'warning')
        return redirect(url_for('class_list'))

    student_class = Class.query.get(student.class_id)
    grades = Grade.query.filter_by(student_id=student.id).order_by(Grade.date).all()
    subjects = Subject.query.all()
    grades_by_subject = {subject.name: [] for subject in subjects}
    for grade in grades:
        subject = Subject.query.get(grade.subject_id)
        grades_by_subject[subject.name].append({
            'date': grade.date,
            'value': grade.value
        })

    attendances = Attendance.query.filter_by(student_id=student.id).order_by(Attendance.date).all()
    attendance_by_subject = {subject.name: [] for subject in subjects}
    for attendance in attendances:
        subject = Subject.query.get(attendance.subject_id)
        attendance_by_subject[subject.name].append({
            'date': attendance.date,
            'present': attendance.present
        })

    return render_template('student_search.html',
                          student=student,
                          student_class=student_class,
                          grades_by_subject=grades_by_subject,
                          attendance_by_subject=attendance_by_subject,
                          subjects=subjects)

@app.route('/class/add', methods=['GET', 'POST'])
@login_required
def add_class():
    if request.method == 'POST':
        try:
            name = request.form['name']
            if Class.query.filter_by(name=name).first():
                flash('Класс с таким названием уже существует.', 'danger')
            else:
                new_class = Class(name=name)
                db.session.add(new_class)
                db.session.commit()
                flash('Класс успешно добавлен.', 'success')
                return redirect(url_for('class_list'))
        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка: {str(e)}', 'error')
    return render_template('class_form.html')

if __name__ == '__main__':
    def run_flask():
        app.run(debug=False, host='127.0.0.1', port=5000)

    flask_thread = threading.Thread(target=run_flask)
    flask_thread.daemon = True
    flask_thread.start()

    webbrowser.open('http://127.0.0.1:5000')

    try:
        while True:
            pass
    except KeyboardInterrupt:
        print("Приложение закрыто.")