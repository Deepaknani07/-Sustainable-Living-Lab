from datetime import date, datetime, time
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


VALID_ROLES = [
    "student",
    "trainer",
    "institution",
    "programme_manager",
    "monitoring_officer",
]

VALID_STATUSES = ["present", "absent", "late"]


class UserSignup(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    role: str
    institution_id: Optional[int] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MonitoringTokenRequest(BaseModel):
    key: str


class BatchCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    institution_id: int


class InviteResponse(BaseModel):
    invite_token: str
    expires_at: datetime


class JoinBatchRequest(BaseModel):
    token: str


class SessionCreate(BaseModel):
    batch_id: int
    title: str = Field(min_length=2, max_length=200)
    date: date
    start_time: time
    end_time: time


class AttendanceMark(BaseModel):
    session_id: int
    status: str


class MessageResponse(BaseModel):
    message: str


class SessionAttendanceRow(BaseModel):
    student_id: int
    student_name: str
    status: str
    marked_at: datetime


class SessionAttendanceResponse(BaseModel):
    session_id: int
    rows: list[SessionAttendanceRow]


class SummaryResponse(BaseModel):
    total_sessions: int
    total_marks: int
    present_count: int
    absent_count: int
    late_count: int
    attendance_rate: float


class MonitoringAttendanceRow(BaseModel):
    session_id: int
    session_title: str
    batch_id: int
    student_id: int
    student_name: str
    status: str
    marked_at: datetime


class MonitoringAttendanceResponse(BaseModel):
    rows: list[MonitoringAttendanceRow]
