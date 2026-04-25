from datetime import date, datetime, time, timedelta

from .auth import hash_password
from .database import Base, SessionLocal, engine
from .models import Attendance, Batch, BatchStudent, BatchTrainer, Session, User


def run_seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            print("Seed skipped: users already exist.")
            return

        institution_users = [
            User(
                name="Institution One Admin",
                email="institution1@skillbridge.local",
                hashed_password=hash_password("Password123!"),
                role="institution",
                institution_id=1,
            ),
            User(
                name="Institution Two Admin",
                email="institution2@skillbridge.local",
                hashed_password=hash_password("Password123!"),
                role="institution",
                institution_id=2,
            ),
        ]
        db.add_all(institution_users)

        pm = User(
            name="Programme Manager",
            email="pm@skillbridge.local",
            hashed_password=hash_password("Password123!"),
            role="programme_manager",
            institution_id=None,
        )
        mo = User(
            name="Monitoring Officer",
            email="monitor@skillbridge.local",
            hashed_password=hash_password("Password123!"),
            role="monitoring_officer",
            institution_id=None,
        )
        db.add_all([pm, mo])
        db.flush()

        trainers = []
        for i in range(1, 5):
            trainers.append(
                User(
                    name=f"Trainer {i}",
                    email=f"trainer{i}@skillbridge.local",
                    hashed_password=hash_password("Password123!"),
                    role="trainer",
                    institution_id=1 if i <= 2 else 2,
                )
            )
        db.add_all(trainers)
        db.flush()

        students = []
        for i in range(1, 16):
            students.append(
                User(
                    name=f"Student {i}",
                    email=f"student{i}@skillbridge.local",
                    hashed_password=hash_password("Password123!"),
                    role="student",
                    institution_id=1 if i <= 8 else 2,
                )
            )
        db.add_all(students)
        db.flush()

        batches = [
            Batch(name="Batch A", institution_id=1),
            Batch(name="Batch B", institution_id=1),
            Batch(name="Batch C", institution_id=2),
        ]
        db.add_all(batches)
        db.flush()

        db.add_all(
            [
                BatchTrainer(batch_id=batches[0].id, trainer_id=trainers[0].id),
                BatchTrainer(batch_id=batches[0].id, trainer_id=trainers[1].id),
                BatchTrainer(batch_id=batches[1].id, trainer_id=trainers[1].id),
                BatchTrainer(batch_id=batches[2].id, trainer_id=trainers[2].id),
                BatchTrainer(batch_id=batches[2].id, trainer_id=trainers[3].id),
            ]
        )

        for idx, student in enumerate(students):
            target_batch = batches[0] if idx < 6 else batches[1] if idx < 10 else batches[2]
            db.add(BatchStudent(batch_id=target_batch.id, student_id=student.id))

        today = date.today()
        session_specs = [
            ("Intro", batches[0].id, trainers[0].id, today - timedelta(days=2)),
            ("Basics", batches[0].id, trainers[1].id, today - timedelta(days=1)),
            ("Hands-on", batches[0].id, trainers[0].id, today),
            ("Advanced", batches[1].id, trainers[1].id, today - timedelta(days=3)),
            ("Project", batches[1].id, trainers[1].id, today - timedelta(days=1)),
            ("Kickoff", batches[2].id, trainers[2].id, today - timedelta(days=2)),
            ("Workshop", batches[2].id, trainers[3].id, today - timedelta(days=1)),
            ("Review", batches[2].id, trainers[2].id, today),
        ]
        sessions = []
        for title, batch_id, trainer_id, session_date in session_specs:
            sessions.append(
                Session(
                    title=title,
                    batch_id=batch_id,
                    trainer_id=trainer_id,
                    date=session_date,
                    start_time=time(10, 0),
                    end_time=time(11, 30),
                )
            )
        db.add_all(sessions)
        db.flush()

        batch_students = db.query(BatchStudent).all()
        for sess in sessions:
            for bs in batch_students:
                if bs.batch_id == sess.batch_id:
                    status = "present" if (bs.student_id + sess.id) % 3 != 0 else "late"
                    db.add(
                        Attendance(
                            session_id=sess.id,
                            student_id=bs.student_id,
                            status=status,
                            marked_at=datetime.utcnow() - timedelta(days=1),
                        )
                    )

        db.commit()
        print("Seed complete: 2 institutions, 4 trainers, 15 students, 3 batches, 8 sessions.")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
