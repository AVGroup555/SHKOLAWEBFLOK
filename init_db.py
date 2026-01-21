from app import app, db
from app import Class, Subject, Teacher, Student, Attendance, Grade
from datetime import datetime, timedelta
import random

with app.app_context():
    # Очистка и создание таблиц
    db.drop_all()
    db.create_all()

    # Добавление тестовых данных
    # Сначала создаём классы
    classes = [
        Class(name='10А'),
        Class(name='11Б'),

    ]

    # Добавляем классы в сессию и сохраняем их в базе данных
    db.session.add_all(classes)
    db.session.commit()

    # Создаём предметы
    subjects = [
        Subject(name='Математика'),
        Subject(name='Русский язык'),
        Subject(name='География')
    ]

    # Создаём учителя
    teacher = Teacher(username='teacherudh', password='password123', full_name='Иванов Иван Иванович')

    # Добавляем учеников в классы
    students = [
        Student(full_name='Иванов Иван', class_id=classes[0].id),
        Student(full_name='Петров Петр', class_id=classes[0].id),
        Student(full_name='Сидоров Сидор', class_id=classes[1].id),
        Student(full_name='Алексеев Алексей', class_id=classes[1].id),
        Student(full_name='Смирнов Сергей', class_id=classes[0].id),
        Student(full_name='Козлов Кирилл', class_id=classes[1].id),
        Student(full_name='Морозов Максим', class_id=classes[0].id),
        Student(full_name='Васильев Виктор', class_id=classes[1].id),
        Student(full_name='Егоров Евгений', class_id=classes[0].id),
        Student(full_name='Фёдоров Фёдор', class_id=classes[1].id),
        Student(full_name='Николаев Николай', class_id=classes[0].id),
        Student(full_name='Дмитриев Дмитрий', class_id=classes[1].id)
    ]

    # Добавляем всё в сессию
    db.session.add_all(subjects)
    db.session.add(teacher)
    db.session.add_all(students)
    db.session.commit()

    # Добавляем тестовые данные для посещаемости и оценок
    # Создаём записи за последние 5 учебных дней
    base_date = datetime.now().date() - timedelta(days=7)
    for day in range(20):
        current_date = base_date + timedelta(days=day)
        # Пропускаем выходные дни (суббота и воскресенье)
        if current_date.weekday() >= 5:
            continue

        for student in students:
            for subject in subjects:
                # Посещаемость (80% вероятность присутствия)
                is_present = random.random() < 0.8
                attendance = Attendance(
                    date=current_date,
                    present=is_present,
                    student_id=student.id,
                    subject_id=subject.id
                )
                db.session.add(attendance)

                # Оценки (80% вероятность получения оценки в день)
                if random.random() < 0.8:
                    grade_value = random.randint(2, 5)  # Оценки от 2 до 5
                    grade = Grade(
                        value=grade_value,
                        date=current_date,
                        student_id=student.id,
                        subject_id=subject.id
                    )
                    db.session.add(grade)

    # Фиксируем все изменения
    db.session.commit()

    print("Тестовые данные успешно добавлены, включая посещаемость и оценки!")