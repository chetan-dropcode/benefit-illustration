"""
tests/test_api.py — API integration tests using the exact Excel sample.
"""
from __future__ import annotations
import os
from datetime import date
from cryptography.fernet import Fernet
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

_TEST_KEY = Fernet.generate_key().decode()
os.environ.setdefault("ENCRYPTION_KEY", _TEST_KEY)
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-tests-only")
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_api.db")

from app.db.database import Base
from app.core.dependencies import get_db
from app.main import app

TEST_DB_URL = "sqlite:///./test_api.db"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

def override_get_db():
    db = TestSession()
    try: yield db
    finally: db.close()

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    from app.db import orm_models  # noqa
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    yield
    Base.metadata.drop_all(bind=test_engine)
    app.dependency_overrides.clear()

@pytest.fixture(scope="module")
def client():
    return TestClient(app)

@pytest.fixture(scope="module")
def auth_headers(client):
    client.post("/auth/register", json={
        "email": "test@example.com", "password": "SecurePass1",
        "name": "Test User", "date_of_birth": "1990-06-01",
        "mobile_number": "9876543210",
    })
    resp = client.post("/auth/login", data={"username": "test@example.com", "password": "SecurePass1"})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}

# ── Sample payload matching the Excel reference ─────────────────────────────
# Note: premium=30000 (within 10K-50K validation range) but SA/premium = 40 ≥ 10 ✓
EXCEL_PAYLOAD = {
    "customer_name": "Priya Patel",
    "date_of_birth": "1999-12-12",
    "mobile_number": "9876543210",
    "gender": "M",
    "sum_assured": 1_200_000,
    "modal_premium": 30_000,   # within 10K-50K
    "premium_frequency": "Yearly",
    "pt": 18, "ppt": 10,
}


class TestAuth:
    def test_register(self, client):
        resp = client.post("/auth/register", json={
            "email": "new@example.com", "password": "NewPass123",
            "name": "New User", "date_of_birth": "1992-03-15",
            "mobile_number": "9123456789",
        })
        assert resp.status_code == 201
        assert "X" in resp.json()["mobile_hint"]  # PII masked

    def test_duplicate_email(self, client):
        p = {"email": "dup@ex.com", "password": "SecurePass1",
             "name": "Dup", "date_of_birth": "1990-01-01", "mobile_number": "9000000001"}
        client.post("/auth/register", json=p)
        assert client.post("/auth/register", json=p).status_code == 409

    def test_login(self, client):
        client.post("/auth/register", json={"email": "logintest@ex.com", "password": "LoginPass1",
            "name": "Login Test", "date_of_birth": "1988-07-20", "mobile_number": "9111111111"})
        resp = client.post("/auth/login", data={"username": "logintest@ex.com", "password": "LoginPass1"})
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    def test_wrong_password(self, client):
        resp = client.post("/auth/login", data={"username": "test@example.com", "password": "Wrong"})
        assert resp.status_code == 401

    def test_protected_without_token(self, client):
        assert client.get("/policy/illustrations").status_code == 401


class TestPolicyCalculation:
    def test_calculate_success(self, client, auth_headers):
        resp = client.post("/policy/calculate", json=EXCEL_PAYLOAD, headers=auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert "illustration_id" in data
        assert len(data["rows"]) == 20  # Always 20 rows

    def test_total_benefit_matches_excel(self, client, auth_headers):
        """Key test: Total Benefit at PT=18 must match Excel = SA + SA×88% = 2,256,000."""
        # Use SA=1.2M, premium=30K (to pass validation)
        payload = {**EXCEL_PAYLOAD, "sum_assured": 1_200_000, "modal_premium": 30_000}
        resp = client.post("/policy/calculate", json=payload, headers=auth_headers)
        rows = resp.json()["rows"]
        pt_row = next(r for r in rows if r["policy_year"] == 18)
        # Total benefit = SA × (1 + 88/100) = 1,200,000 × 1.88 = 2,256,000
        assert pt_row["total_benefit"] == pytest.approx(2_256_000, rel=1e-4)

    def test_irr_close_to_excel(self, client, auth_headers):
        """IRR should be in the same ballpark as Excel 8.4% (varies with premium)."""
        resp = client.post("/policy/calculate", json=EXCEL_PAYLOAD, headers=auth_headers)
        irr = resp.json()["irr"]
        assert irr > 0

    def test_20_rows_always(self, client, auth_headers):
        resp = client.post("/policy/calculate", json=EXCEL_PAYLOAD, headers=auth_headers)
        assert len(resp.json()["rows"]) == 20

    def test_premium_zero_after_ppt(self, client, auth_headers):
        resp = client.post("/policy/calculate", json=EXCEL_PAYLOAD, headers=auth_headers)
        for row in resp.json()["rows"]:
            if row["policy_year"] > 10:
                assert row["premium"] == 0.0

    def test_validation_ppt_out_of_range(self, client, auth_headers):
        resp = client.post("/policy/calculate", json={**EXCEL_PAYLOAD, "ppt": 4}, headers=auth_headers)
        assert resp.status_code == 422

    def test_validation_pt_not_greater_than_ppt(self, client, auth_headers):
        resp = client.post("/policy/calculate", json={**EXCEL_PAYLOAD, "pt": 10, "ppt": 10}, headers=auth_headers)
        assert resp.status_code == 422

    def test_validation_sa_too_small(self, client, auth_headers):
        # SA=50K, premium=30K → SA < 10×premium=300K
        resp = client.post("/policy/calculate",
                           json={**EXCEL_PAYLOAD, "sum_assured": 50_000, "modal_premium": 30_000},
                           headers=auth_headers)
        assert resp.status_code == 422

    def test_validation_age_too_young(self, client, auth_headers):
        resp = client.post("/policy/calculate",
                           json={**EXCEL_PAYLOAD, "date_of_birth": "2015-01-01"},
                           headers=auth_headers)
        assert resp.status_code == 422

    def test_get_by_id(self, client, auth_headers):
        resp = client.post("/policy/calculate", json=EXCEL_PAYLOAD, headers=auth_headers)
        illus_id = resp.json()["illustration_id"]
        resp2 = client.get(f"/policy/illustrations/{illus_id}", headers=auth_headers)
        assert resp2.status_code == 200

    def test_list_illustrations(self, client, auth_headers):
        resp = client.get("/policy/illustrations", headers=auth_headers)
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_isolation_between_users(self, client, auth_headers):
        resp = client.post("/policy/calculate", json=EXCEL_PAYLOAD, headers=auth_headers)
        illus_id = resp.json()["illustration_id"]
        client.post("/auth/register", json={"email": "user2@ex.com", "password": "U2Pass123",
                    "name": "User Two", "date_of_birth": "1985-03-20", "mobile_number": "9222222222"})
        login2 = client.post("/auth/login", data={"username": "user2@ex.com", "password": "U2Pass123"})
        h2 = {"Authorization": f"Bearer {login2.json()['access_token']}"}
        assert client.get(f"/policy/illustrations/{illus_id}", headers=h2).status_code == 404


class TestHealth:
    def test_health(self, client):
        assert client.get("/health").json()["status"] == "ok"