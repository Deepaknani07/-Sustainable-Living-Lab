import secrets
from datetime import datetime, timedelta

from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from .auth import (
    create_access_token,
    create_monitoring_token,
    hash_password,
    is_valid_monitoring_api_key,
    verify_password,
)
from .database import Base, engine, get_db
from .dependencies import require_roles, validate_monitoring_token
from .models import Attendance, Batch, BatchInvite, BatchStudent, BatchTrainer, Session as TrainingSession, User
from .schemas import (
    AttendanceMark,
    BatchCreate,
    InviteResponse,
    JoinBatchRequest,
    MessageResponse,
    MonitoringAttendanceResponse,
    MonitoringAttendanceRow,
    MonitoringTokenRequest,
    SessionAttendanceResponse,
    SessionAttendanceRow,
    SessionCreate,
    SummaryResponse,
    TokenResponse,
    UserLogin,
    UserSignup,
    VALID_ROLES,
    VALID_STATUSES,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="SkillBridge Attendance API")


@app.get("/health")
def health():
    return {"status": "ok"}


def _assert_role(role: str):
    if role not in VALID_ROLES:
        raise HTTPException(status_code=422, detail=f"Invalid role. Allowed: {', '.join(VALID_ROLES)}")


def _summary_from_query(db: Session, query):
    counts = (
        query.with_entities(
            func.count(Attendance.id),
            func.sum(case((Attendance.status == "present", 1), else_=0)),
            func.sum(case((Attendance.status == "absent", 1), else_=0)),
            func.sum(case((Attendance.status == "late", 1), else_=0)),
        )
        .first()
    )
    total_marks = counts[0] or 0
    present = counts[1] or 0
    absent = counts[2] or 0
    late = counts[3] or 0
    total_sessions = query.with_entities(TrainingSession.id).distinct().count()
    attendance_rate = round((present / total_marks) * 100, 2) if total_marks else 0.0
    return SummaryResponse(
        total_sessions=total_sessions,
        total_marks=total_marks,
        present_count=present,
        absent_count=absent,
        late_count=late,
        attendance_rate=attendance_rate,
    )


@app.post("/auth/signup", response_model=TokenResponse)
def signup(payload: UserSignup, db: Session = Depends(get_db)):
    _assert_role(payload.role)
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already exists")
    user = User(
        name=payload.name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        institution_id=payload.institution_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(user.id, user.role))


@app.post("/auth/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return TokenResponse(access_token=create_access_token(user.id, user.role))


@app.post("/auth/monitoring-token", response_model=TokenResponse)
def create_monitoring_read_token(
    payload: MonitoringTokenRequest,
    user: User = Depends(require_roles("monitoring_officer")),
):
    if not is_valid_monitoring_api_key(payload.key):
        raise HTTPException(status_code=401, detail="Invalid monitoring API key")
    return TokenResponse(access_token=create_monitoring_token(user.id, user.role))


@app.post("/batches", response_model=MessageResponse)
def create_batch(
    payload: BatchCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("trainer", "institution")),
):
    batch = Batch(name=payload.name, institution_id=payload.institution_id)
    db.add(batch)
    db.commit()
    db.refresh(batch)
    if user.role == "trainer":
        db.add(BatchTrainer(batch_id=batch.id, trainer_id=user.id))
        db.commit()
    return MessageResponse(message=f"Batch created with id={batch.id}")


@app.post("/batches/{batch_id}/invite", response_model=InviteResponse)
def create_batch_invite(
    batch_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("trainer")),
):
    trainer_link = db.query(BatchTrainer).filter(
        BatchTrainer.batch_id == batch_id, BatchTrainer.trainer_id == user.id
    ).first()
    if not trainer_link:
        raise HTTPException(status_code=403, detail="Trainer not assigned to this batch")
    invite = BatchInvite(
        batch_id=batch_id,
        token=secrets.token_urlsafe(32),
        created_by=user.id,
        expires_at=datetime.utcnow() + timedelta(days=2),
        used=False,
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)
    return InviteResponse(invite_token=invite.token, expires_at=invite.expires_at)


@app.post("/batches/join", response_model=MessageResponse)
def join_batch(
    payload: JoinBatchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("student")),
):
    invite = db.query(BatchInvite).filter(BatchInvite.token == payload.token).first()
    if not invite:
        raise HTTPException(status_code=404, detail="Invite token not found")
    if invite.used:
        raise HTTPException(status_code=400, detail="Invite already used")
    if invite.expires_at < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Invite expired")
    existing = db.query(BatchStudent).filter(
        BatchStudent.batch_id == invite.batch_id, BatchStudent.student_id == user.id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Student already in batch")
    db.add(BatchStudent(batch_id=invite.batch_id, student_id=user.id))
    invite.used = True
    db.commit()
    return MessageResponse(message=f"Joined batch {invite.batch_id}")


@app.post("/sessions", response_model=MessageResponse)
def create_session(
    payload: SessionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("trainer")),
):
    batch = db.query(Batch).filter(Batch.id == payload.batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    trainer_link = db.query(BatchTrainer).filter(
        BatchTrainer.batch_id == payload.batch_id, BatchTrainer.trainer_id == user.id
    ).first()
    if not trainer_link:
        raise HTTPException(status_code=403, detail="Trainer not assigned to this batch")
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=422, detail="end_time must be after start_time")
    session = TrainingSession(
        batch_id=payload.batch_id,
        trainer_id=user.id,
        title=payload.title,
        date=payload.date,
        start_time=payload.start_time,
        end_time=payload.end_time,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return MessageResponse(message=f"Session created with id={session.id}")


@app.post("/attendance/mark", response_model=MessageResponse)
def mark_attendance(
    payload: AttendanceMark,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("student")),
):
    if payload.status not in VALID_STATUSES:
        raise HTTPException(status_code=422, detail=f"Invalid status. Allowed: {', '.join(VALID_STATUSES)}")
    session = db.query(TrainingSession).filter(TrainingSession.id == payload.session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    enrollment = db.query(BatchStudent).filter(
        BatchStudent.batch_id == session.batch_id, BatchStudent.student_id == user.id
    ).first()
    if not enrollment:
        raise HTTPException(status_code=403, detail="Student is not enrolled in this batch")

    now = datetime.utcnow()
    if session.date != now.date() or not (session.start_time <= now.time() <= session.end_time):
        raise HTTPException(status_code=403, detail="Session is not currently active")

    existing = db.query(Attendance).filter(
        Attendance.session_id == payload.session_id, Attendance.student_id == user.id
    ).first()
    if existing:
        existing.status = payload.status
        existing.marked_at = now
        db.commit()
        return MessageResponse(message="Attendance updated")

    db.add(Attendance(session_id=payload.session_id, student_id=user.id, status=payload.status, marked_at=now))
    db.commit()
    return MessageResponse(message="Attendance marked")


@app.get("/sessions/{session_id}/attendance", response_model=SessionAttendanceResponse)
def session_attendance(
    session_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("trainer")),
):
    session = db.query(TrainingSession).filter(TrainingSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.trainer_id != user.id:
        raise HTTPException(status_code=403, detail="Trainer can only view own session")

    rows = (
        db.query(Attendance, User)
        .join(User, User.id == Attendance.student_id)
        .filter(Attendance.session_id == session_id)
        .all()
    )
    return SessionAttendanceResponse(
        session_id=session_id,
        rows=[
            SessionAttendanceRow(
                student_id=row[1].id,
                student_name=row[1].name,
                status=row[0].status,
                marked_at=row[0].marked_at,
            )
            for row in rows
        ],
    )


@app.get("/batches/{batch_id}/summary", response_model=SummaryResponse)
def batch_summary(
    batch_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("institution")),
):
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    query = (
        db.query(Attendance)
        .join(TrainingSession, TrainingSession.id == Attendance.session_id)
        .filter(TrainingSession.batch_id == batch_id)
    )
    return _summary_from_query(db, query)


@app.get("/institutions/{institution_id}/summary", response_model=SummaryResponse)
def institution_summary(
    institution_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("programme_manager")),
):
    query = (
        db.query(Attendance)
        .join(TrainingSession, TrainingSession.id == Attendance.session_id)
        .join(Batch, Batch.id == TrainingSession.batch_id)
        .filter(Batch.institution_id == institution_id)
    )
    return _summary_from_query(db, query)


@app.get("/programme/summary", response_model=SummaryResponse)
def programme_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("programme_manager")),
):
    query = db.query(Attendance).join(TrainingSession, TrainingSession.id == Attendance.session_id)
    return _summary_from_query(db, query)


@app.get("/monitoring/attendance", response_model=MonitoringAttendanceResponse)
def monitoring_attendance(
    db: Session = Depends(get_db),
    _payload: dict = Depends(validate_monitoring_token),
):
    rows = (
        db.query(Attendance, TrainingSession, User)
        .join(TrainingSession, TrainingSession.id == Attendance.session_id)
        .join(User, User.id == Attendance.student_id)
        .order_by(Attendance.marked_at.desc())
        .all()
    )
    return MonitoringAttendanceResponse(
        rows=[
            MonitoringAttendanceRow(
                session_id=attendance.session_id,
                session_title=session.title,
                batch_id=session.batch_id,
                student_id=student.id,
                student_name=student.name,
                status=attendance.status,
                marked_at=attendance.marked_at,
            )
            for attendance, session, student in rows
        ]
    )
