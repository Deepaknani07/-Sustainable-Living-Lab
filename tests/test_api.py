def _token(client, email, password):
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_student_signup_and_login_returns_jwt(client):
    signup = client.post(
        "/auth/signup",
        json={
            "name": "New Student",
            "email": "newstudent@test.com",
            "password": "secret123",
            "role": "student",
            "institution_id": 1,
        },
    )
    assert signup.status_code == 200
    assert "access_token" in signup.json()

    login = client.post("/auth/login", json={"email": "newstudent@test.com", "password": "secret123"})
    assert login.status_code == 200
    assert isinstance(login.json().get("access_token"), str)


def test_trainer_creates_session_successfully(client):
    token = _token(client, "trainer@test.com", "secret123")
    res = client.post(
        "/sessions",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "batch_id": 1,
            "title": "New Training Session",
            "date": "2030-01-01",
            "start_time": "09:00:00",
            "end_time": "10:00:00",
        },
    )
    assert res.status_code == 200
    assert "Session created" in res.json()["message"]


def test_student_marks_own_attendance_successfully(client):
    token = _token(client, "student@test.com", "secret123")
    res = client.post(
        "/attendance/mark",
        headers={"Authorization": f"Bearer {token}"},
        json={"session_id": 1, "status": "present"},
    )
    assert res.status_code == 200
    assert "Attendance" in res.json()["message"]


def test_post_to_monitoring_attendance_returns_405(client):
    res = client.post("/monitoring/attendance")
    assert res.status_code == 405


def test_protected_endpoint_without_token_returns_401(client):
    res = client.post(
        "/sessions",
        json={
            "batch_id": 1,
            "title": "No Token Session",
            "date": "2030-01-01",
            "start_time": "09:00:00",
            "end_time": "10:00:00",
        },
    )
    assert res.status_code == 401
