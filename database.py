import sqlite3
import json
import os

DB_NAME = "healthcare.db"


def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # ── Existing tables ─────────────────────────────────────────────
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            age INTEGER,
            medical_history TEXT,
            allergies TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            date_time TEXT NOT NULL,
            reason TEXT,
            status TEXT DEFAULT 'Scheduled',
            doctor_name TEXT,
            doctor_specialty TEXT,
            FOREIGN KEY (patient_id) REFERENCES patients (id)
        )
    ''')

    # Migrate old appointments table if doctor columns are missing
    try:
        cursor.execute("ALTER TABLE appointments ADD COLUMN doctor_name TEXT")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE appointments ADD COLUMN doctor_specialty TEXT")
    except Exception:
        pass

    # ── New tables ──────────────────────────────────────────────────
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialty TEXT NOT NULL,
            available_slots TEXT,
            contact TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS lab_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            test_name TEXT NOT NULL,
            result TEXT,
            date TEXT,
            status TEXT DEFAULT 'Normal',
            FOREIGN KEY (patient_id) REFERENCES patients (id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS lab_tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            test_name TEXT NOT NULL,
            scheduled_date TEXT,
            status TEXT DEFAULT 'Pending',
            FOREIGN KEY (patient_id) REFERENCES patients (id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            message TEXT NOT NULL,
            sent_at TEXT,
            channel TEXT DEFAULT 'app',
            FOREIGN KEY (patient_id) REFERENCES patients (id)
        )
    ''')

    # ── Seed patients ───────────────────────────────────────────────
    cursor.execute("SELECT COUNT(*) FROM patients")
    if cursor.fetchone()[0] == 0:
        cursor.execute('''
            INSERT INTO patients (name, age, medical_history, allergies)
            VALUES ('John Doe', 45, 'Hypertension, Type 2 Diabetes', 'Penicillin')
        ''')
        cursor.execute('''
            INSERT INTO patients (name, age, medical_history, allergies)
            VALUES ('Jane Smith', 32, 'Asthma', 'None')
        ''')

    # ── Seed doctors ────────────────────────────────────────────────
    cursor.execute("SELECT COUNT(*) FROM doctors")
    if cursor.fetchone()[0] == 0:
        doctors = [
            ("Dr. Sarah Chen",     "Cardiology",        json.dumps(["2026-07-04T09:00", "2026-07-04T14:00", "2026-07-05T10:00"]), "+1-555-0101"),
            ("Dr. Michael Patel",  "General Medicine",  json.dumps(["2026-07-04T08:00", "2026-07-04T11:00", "2026-07-04T16:00"]), "+1-555-0102"),
            ("Dr. Emily Rodriguez","Neurology",         json.dumps(["2026-07-05T09:30", "2026-07-06T14:00"]),                    "+1-555-0103"),
            ("Dr. James Wilson",   "Pulmonology",       json.dumps(["2026-07-04T13:00", "2026-07-05T11:00"]),                    "+1-555-0104"),
            ("Dr. Priya Sharma",   "Endocrinology",     json.dumps(["2026-07-05T10:00", "2026-07-07T09:00"]),                    "+1-555-0105"),
            ("Dr. Robert Kim",     "Emergency Medicine",json.dumps(["2026-07-04T07:00", "2026-07-04T15:00", "2026-07-04T20:00"]),"+1-555-0106"),
            ("Dr. Lisa Thompson",  "Orthopedics",       json.dumps(["2026-07-06T09:00", "2026-07-07T14:00"]),                    "+1-555-0107"),
            ("Dr. Ahmed Hassan",   "Gastroenterology",  json.dumps(["2026-07-05T08:00", "2026-07-06T11:00"]),                    "+1-555-0108"),
        ]
        cursor.executemany(
            "INSERT INTO doctors (name, specialty, available_slots, contact) VALUES (?, ?, ?, ?)",
            doctors
        )

    # ── Seed lab reports for John Doe ────────────────────────────────
    cursor.execute("SELECT COUNT(*) FROM lab_reports")
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT id FROM patients WHERE name = 'John Doe'")
        john = cursor.fetchone()
        if john:
            lab_data = [
                (john["id"], "Blood Glucose",  "128 mg/dL (Slightly elevated)", "2026-06-15", "Borderline"),
                (john["id"], "HbA1c",          "7.2%",                          "2026-06-15", "Borderline"),
                (john["id"], "Blood Pressure", "142/88 mmHg",                   "2026-06-20", "Elevated"),
                (john["id"], "Cholesterol",    "195 mg/dL",                     "2026-06-15", "Normal"),
                (john["id"], "ECG",            "Normal sinus rhythm",           "2026-05-10", "Normal"),
            ]
            cursor.executemany(
                "INSERT INTO lab_reports (patient_id, test_name, result, date, status) VALUES (?, ?, ?, ?, ?)",
                lab_data
            )

    conn.commit()
    conn.close()


# ── Patient helpers ──────────────────────────────────────────────────

def get_patient_history(name: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM patients WHERE name LIKE ?", ('%' + name + '%',))
    patient = cursor.fetchone()
    conn.close()
    return dict(patient) if patient else None


def get_all_patients():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM patients")
    patients = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return patients


def add_patient(name: str, age: int, medical_history: str, allergies: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO patients (name, age, medical_history, allergies) VALUES (?, ?, ?, ?)",
        (name, age, medical_history, allergies)
    )
    conn.commit()
    conn.close()
    return True


# ── Appointment helpers ──────────────────────────────────────────────

def schedule_appointment(patient_name: str, date_time: str, reason: str,
                         doctor_name: str = None, doctor_specialty: str = None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM patients WHERE name LIKE ?", ('%' + patient_name + '%',))
    patient = cursor.fetchone()
    if patient:
        patient_id = patient["id"]
    else:
        cursor.execute(
            "INSERT INTO patients (name, age, medical_history, allergies) VALUES (?, ?, ?, ?)",
            (patient_name, 0, "Unknown", "Unknown")
        )
        patient_id = cursor.lastrowid

    cursor.execute('''
        INSERT INTO appointments (patient_id, date_time, reason, doctor_name, doctor_specialty)
        VALUES (?, ?, ?, ?, ?)
    ''', (patient_id, date_time, reason, doctor_name, doctor_specialty))
    conn.commit()
    conn.close()
    return True


def get_all_appointments():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT a.id, p.name as patient_name, a.date_time, a.reason, a.status,
               a.doctor_name, a.doctor_specialty
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        ORDER BY a.date_time DESC
    ''')
    appointments = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return appointments


# ── Doctor helpers ───────────────────────────────────────────────────

def get_all_doctors():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM doctors")
    doctors = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return doctors


# ── Lab report helpers ───────────────────────────────────────────────

def get_patient_lab_reports(patient_name: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT lr.id, lr.test_name, lr.result, lr.date, lr.status
        FROM lab_reports lr
        JOIN patients p ON lr.patient_id = p.id
        WHERE p.name LIKE ?
        ORDER BY lr.date DESC
    ''', ('%' + patient_name + '%',))
    reports = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return reports


# ── Lab test (scheduling) helpers ────────────────────────────────────

def schedule_lab_test(patient_name: str, test_name: str, scheduled_date: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM patients WHERE name LIKE ?", ('%' + patient_name + '%',))
    patient = cursor.fetchone()
    if patient:
        patient_id = patient["id"]
    else:
        cursor.execute(
            "INSERT INTO patients (name, age, medical_history, allergies) VALUES (?, ?, ?, ?)",
            (patient_name, 0, "Unknown", "Unknown")
        )
        patient_id = cursor.lastrowid

    cursor.execute(
        "INSERT INTO lab_tests (patient_id, test_name, scheduled_date) VALUES (?, ?, ?)",
        (patient_id, test_name, scheduled_date)
    )
    conn.commit()
    test_id = cursor.lastrowid
    conn.close()
    return test_id


def get_all_lab_tests():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT lt.id, p.name as patient_name, lt.test_name, lt.scheduled_date, lt.status
        FROM lab_tests lt
        JOIN patients p ON lt.patient_id = p.id
        ORDER BY lt.scheduled_date DESC
    ''')
    tests = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return tests


# ── Notification helpers ─────────────────────────────────────────────

def add_notification(patient_name: str, message: str, sent_at: str, channel: str = "app"):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM patients WHERE name LIKE ?", ('%' + patient_name + '%',))
    patient = cursor.fetchone()
    if patient:
        patient_id = patient["id"]
    else:
        cursor.execute(
            "INSERT INTO patients (name, age, medical_history, allergies) VALUES (?, ?, ?, ?)",
            (patient_name, 0, "Unknown", "Unknown")
        )
        patient_id = cursor.lastrowid

    cursor.execute(
        "INSERT INTO notifications (patient_id, message, sent_at, channel) VALUES (?, ?, ?, ?)",
        (patient_id, message, sent_at, channel)
    )
    conn.commit()
    conn.close()
    return True


def get_all_notifications(patient_name: str = None):
    conn = get_db_connection()
    cursor = conn.cursor()
    if patient_name:
        cursor.execute('''
            SELECT n.id, p.name as patient_name, n.message, n.sent_at, n.channel
            FROM notifications n
            JOIN patients p ON n.patient_id = p.id
            WHERE p.name LIKE ?
            ORDER BY n.sent_at DESC
        ''', ('%' + patient_name + '%',))
    else:
        cursor.execute('''
            SELECT n.id, p.name as patient_name, n.message, n.sent_at, n.channel
            FROM notifications n
            JOIN patients p ON n.patient_id = p.id
            ORDER BY n.sent_at DESC
        ''')
    notifications = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return notifications
