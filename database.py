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
            patient_id TEXT UNIQUE,
            name TEXT NOT NULL,
            age INTEGER,
            medical_history TEXT,
            allergies TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id TEXT UNIQUE,
            patient_id INTEGER,
            date_time TEXT NOT NULL,
            reason TEXT,
            status TEXT DEFAULT 'Scheduled',
            doctor_id TEXT,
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
            doctor_id TEXT UNIQUE,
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
            INSERT INTO patients (patient_id, name, age, medical_history, allergies)
            VALUES ('P001', 'John Doe', 45, 'Hypertension, Type 2 Diabetes', 'Penicillin')
        ''')
        cursor.execute('''
            INSERT INTO patients (patient_id, name, age, medical_history, allergies)
            VALUES ('P002', 'Alice Smith', 32, 'Asthma', 'None')
        ''')

    # ── Seed doctors ────────────────────────────────────────────────
    cursor.execute("SELECT COUNT(*) FROM doctors")
    if cursor.fetchone()[0] == 0:
        doctors = [
            ("D101", "Dr. Sarah Chen",     "Cardiology",        json.dumps(["2026-07-04T09:00", "2026-07-04T14:00", "2026-07-05T10:00"]), "+1-555-0101"),
            ("D102", "Dr. Michael Patel",  "General Medicine",  json.dumps(["2026-07-04T08:00", "2026-07-04T11:00", "2026-07-04T16:00"]), "+1-555-0102"),
            ("D103", "Dr. Emily Rodriguez","Neurology",         json.dumps(["2026-07-05T09:30", "2026-07-06T14:00"]),                    "+1-555-0103"),
            ("D104", "Dr. James Wilson",   "Pulmonology",       json.dumps(["2026-07-04T13:00", "2026-07-05T11:00"]),                    "+1-555-0104"),
            ("D105", "Dr. Priya Sharma",   "Endocrinology",     json.dumps(["2026-07-05T10:00", "2026-07-07T09:00"]),                    "+1-555-0105"),
            ("D106", "Dr. Robert Kim",     "Emergency Medicine",json.dumps(["2026-07-04T07:00", "2026-07-04T15:00", "2026-07-04T20:00"]),"+1-555-0106"),
            ("D107", "Dr. Lisa Thompson",  "Orthopedics",       json.dumps(["2026-07-06T09:00", "2026-07-07T14:00"]),                    "+1-555-0107"),
            ("D108", "Dr. Ahmed Hassan",   "Gastroenterology",  json.dumps(["2026-07-05T08:00", "2026-07-06T11:00"]),                    "+1-555-0108"),
        ]
        cursor.executemany(
            "INSERT INTO doctors (doctor_id, name, specialty, available_slots, contact) VALUES (?, ?, ?, ?, ?)",
            doctors
        )

    # ── Seed appointments for P001 ────────────────────────────────
    cursor.execute("SELECT COUNT(*) FROM appointments")
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT id FROM patients WHERE patient_id = 'P001'")
        john = cursor.fetchone()
        if john:
            # Seed the specific appointment A101
            cursor.execute("""
                INSERT INTO appointments (appointment_id, patient_id, date_time, reason, doctor_id, doctor_name, doctor_specialty)
                VALUES ('A101', ?, '2026-07-10 09:00', 'Routine checkup', 'D101', 'Dr. Sarah Chen', 'Cardiology')
            """, (john["id"],))

    # ── Seed lab reports for John Doe ────────────────────────────────
    cursor.execute("SELECT COUNT(*) FROM lab_reports")
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT id FROM patients WHERE patient_id = 'P001'")
        john = cursor.fetchone()
        if john:
            lab_data = [
                (john["id"], "Blood Test",     "Normal",                        "2026-06-15", "Completed"),
                (john["id"], "ECG",            "Normal sinus rhythm",           "2026-05-10", "Completed"),
            ]
            cursor.executemany(
                "INSERT INTO lab_reports (patient_id, test_name, result, date, status) VALUES (?, ?, ?, ?, ?)",
                lab_data
            )

    conn.commit()
    conn.close()


# ── Patient helpers ──────────────────────────────────────────────────

def get_patient_history(patient_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,))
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


def add_patient(patient_id: str, name: str, age: int, medical_history: str, allergies: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO patients (patient_id, name, age, medical_history, allergies) VALUES (?, ?, ?, ?, ?)",
        (patient_id, name, age, medical_history, allergies)
    )
    conn.commit()
    conn.close()
    return True


# ── Appointment helpers ──────────────────────────────────────────────

def schedule_appointment(patient_id: str, date_time: str, reason: str,
                         doctor_name: str = None, doctor_specialty: str = None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM patients WHERE patient_id = ?", (patient_id,))
    patient = cursor.fetchone()
    if patient:
        p_id = patient["id"]
    else:
        cursor.execute(
            "INSERT INTO patients (patient_id, name, age, medical_history, allergies) VALUES (?, ?, ?, ?, ?)",
            (patient_id, "Unknown", 0, "Unknown", "Unknown")
        )
        p_id = cursor.lastrowid

    cursor.execute('''
        INSERT INTO appointments (patient_id, date_time, reason, doctor_name, doctor_specialty)
        VALUES (?, ?, ?, ?, ?)
    ''', (p_id, date_time, reason, doctor_name, doctor_specialty))
    conn.commit()
    conn.close()
    return True


def get_all_appointments():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT a.id, a.appointment_id, p.patient_id, a.doctor_id, a.date_time as slot,
               p.name as patient_name, a.date_time, a.reason, a.status,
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

def get_patient_lab_reports(patient_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT lr.id, p.patient_id, lr.test_name, lr.status,
               lr.result, lr.date
        FROM lab_reports lr
        JOIN patients p ON lr.patient_id = p.id
        WHERE p.patient_id = ?
        ORDER BY lr.date DESC
    ''', (patient_id,))
    reports = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return reports


# ── Lab test (scheduling) helpers ────────────────────────────────────

def schedule_lab_test(patient_id: str, test_name: str, scheduled_date: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM patients WHERE patient_id = ?", (patient_id,))
    patient = cursor.fetchone()
    if patient:
        p_id = patient["id"]
    else:
        cursor.execute(
            "INSERT INTO patients (patient_id, name, age, medical_history, allergies) VALUES (?, ?, ?, ?, ?)",
            (patient_id, "Unknown", 0, "Unknown", "Unknown")
        )
        p_id = cursor.lastrowid

    cursor.execute(
        "INSERT INTO lab_tests (patient_id, test_name, scheduled_date) VALUES (?, ?, ?)",
        (p_id, test_name, scheduled_date)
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

def add_notification(patient_id: str, message: str, sent_at: str, channel: str = "app"):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM patients WHERE patient_id = ?", (patient_id,))
    patient = cursor.fetchone()
    if patient:
        p_id = patient["id"]
    else:
        cursor.execute(
            "INSERT INTO patients (patient_id, name, age, medical_history, allergies) VALUES (?, ?, ?, ?, ?)",
            (patient_id, "Unknown", 0, "Unknown", "Unknown")
        )
        p_id = cursor.lastrowid

    cursor.execute(
        "INSERT INTO notifications (patient_id, message, sent_at, channel) VALUES (?, ?, ?, ?)",
        (p_id, message, sent_at, channel)
    )
    conn.commit()
    conn.close()
    return True


def get_all_notifications(patient_id: str = None):
    conn = get_db_connection()
    cursor = conn.cursor()
    if patient_id:
        cursor.execute('''
            SELECT n.id, p.name as patient_name, n.message, n.sent_at, n.channel
            FROM notifications n
            JOIN patients p ON n.patient_id = p.id
            WHERE p.patient_id = ?
            ORDER BY n.sent_at DESC
        ''', (patient_id,))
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
