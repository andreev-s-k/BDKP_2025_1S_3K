import sys
import psycopg2
from psycopg2 import sql, OperationalError, extras
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Any
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLabel, QLineEdit,
                             QTableWidget, QTableWidgetItem, QHeaderView,
                             QStackedWidget, QFrame, QMessageBox, QSizePolicy,
                             QScrollArea, QDateEdit, QComboBox, QFormLayout,
                             QDialog, QDialogButtonBox, QGridLayout, QSpacerItem,
                             QDoubleSpinBox, QSpinBox, QTabWidget, QCheckBox,
                             QGroupBox, QTextEdit, QListWidget, QListWidgetItem)
from PyQt6.QtCore import Qt, pyqtSignal, QDate, QSize, QTimer
from PyQt6.QtGui import QFont, QColor
DB_CONFIG = {
    'host': '5942e-rw.db.pub.dbaas.postgrespro.ru',
    'port': 5432,
    'database': 'dbproject',
    'user': 'andreev_sk',
    'password': 'a0$q82Z$$G4'
}
ACCESS_MATRIX = {
    'admin': {
        'tables': ['employees', 'room_types', 'rooms', 'guests', 'bookings',
                   'stays', 'services', 'bills', 'bill_items', 'audit_log'],
        'operations': ['SELECT', 'INSERT', 'UPDATE', 'DELETE'],
        'pages': ['dashboard', 'rooms', 'guests', 'bookings', 'billing', 'services', 'employees', 'audit']
    },
    'reception': {
        'tables': ['room_types', 'rooms', 'guests', 'bookings', 'stays', 'bills', 'bill_items', 'services'],
        'operations': ['SELECT', 'INSERT', 'UPDATE'],
        'pages': ['dashboard', 'rooms', 'guests', 'bookings', 'billing']
    },
    'accounting': {
        'tables': ['bills', 'bill_items', 'bookings', 'stays', 'guests', 'rooms'],
        'operations': ['SELECT', 'UPDATE'],
        'pages': ['dashboard', 'billing', 'reports']
    },
    'service': {
        'tables': ['rooms', 'services', 'stays'],
        'operations': ['SELECT', 'UPDATE'],
        'pages': ['dashboard', 'rooms', 'services']
    },
    'it': {
        'tables': ['employees', 'audit_log'],
        'operations': ['SELECT', 'INSERT', 'UPDATE'],
        'pages': ['dashboard', 'employees', 'audit']
    },
    'guest': {
        'tables': ['rooms', 'room_types', 'services', 'bookings'],
        'operations': ['SELECT', 'INSERT'],
        'pages': ['profile_bookings', 'rooms']
    }
}

class User:
    def __init__(self, id: int, login: str, role: str, name: str, email: str = '', phone: str = '', is_authenticated: bool = False):
        self.id = id
        self.login = login
        self.role = role
        self.name = name
        self.email = email
        self.phone = phone
        self.is_authenticated = is_authenticated  # NEW: Track authentication status


class Room:
    def __init__(self, id: int, room_number: str, type_id: int, price: float,
                 status: str, floor: int, description: str, max_capacity: int):
        self.id = id
        self.room_number = room_number
        self.type_id = type_id
        self.price = price
        self.status = status
        self.floor = floor
        self.description = description
        self.max_capacity = max_capacity


class Guest:
    def __init__(self, id: int, full_name: str, passport_data: str, birth_date: str,
                 citizenship: str, phone: str, email: str):
        self.id = id
        self.full_name = full_name
        self.passport_data = passport_data
        self.birth_date = birth_date
        self.citizenship = citizenship
        self.phone = phone
        self.email = email


class Booking:
    def __init__(self, id: int, guest_id: int, room_id: int, check_in_date: str,
                 check_out_date: str, status: str, guests_count: int, created_at: str):
        self.id = id
        self.guest_id = guest_id
        self.room_id = room_id
        self.check_in_date = check_in_date
        self.check_out_date = check_out_date
        self.status = status
        self.guests_count = guests_count
        self.created_at = created_at


class Service:
    def __init__(self, id: int, name: str, description: str, cost: float):
        self.id = id
        self.name = name
        self.description = description
        self.cost = cost


class Bill:
    def __init__(self, id: int, stay_id: int, total_amount: float, status: str,
                 created_at: str, paid_at: str, due_date: str):
        self.id = id
        self.stay_id = stay_id
        self.total_amount = total_amount
        self.status = status
        self.created_at = created_at
        self.paid_at = paid_at
        self.due_date = due_date


class GuestBooking:
    def __init__(self, id: int, room_id: int, room_number: str, check_in: str,
                 check_out: str, status: str, guests: int, amount: float, created_at: str):
        self.id = id
        self.room_id = room_id
        self.room_number = room_number
        self.check_in = check_in
        self.check_out = check_out
        self.status = status
        self.guests = guests
        self.amount = amount
        self.created_at = created_at

class DatabaseService:
    def __init__(self):
        self.conn = None
        self.current_user = None
        self.connect()

    def connect(self):
        try:
            if self.conn:
                try:
                    self.conn.commit()
                    self.conn.close()
                except:
                    pass
            self.conn = psycopg2.connect(**DB_CONFIG)
            self.conn.autocommit = False
        except OperationalError as e:
            QMessageBox.critical(None, "Database Error", f"Connection failed: {e}")
            sys.exit(1)

    def check_connection(self):
        try:
            if self.conn is None:
                self.connect()
                return True
            with self.conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
            return True
        except:
            self.connect()
            return True

    def execute_query(self, query, params=None, fetch=True):
        try:
            self.check_connection()
            with self.conn.cursor() as cur:
                cur.execute(query, params)
                if fetch:
                    return cur.fetchall()
                else:
                    self.conn.commit()
                    return None
        except Exception as e:
            try:
                self.conn.rollback()
            except:
                pass
            raise Exception(f"Database error: {str(e)}\nQuery: {query}")

    def set_current_user(self, user: User):
        self.current_user = user

    def check_access(self, table: str, operation: str, user_role: str) -> bool:
        if user_role not in ACCESS_MATRIX:
            return False
        allowed_tables = ACCESS_MATRIX[user_role]['tables']
        allowed_ops = ACCESS_MATRIX[user_role]['operations']
        return table in allowed_tables and operation in allowed_ops

    def authenticate_user(self, login: str, password: str) -> Optional[User]:
        try:
            query = """SELECT id, login, access_level, full_name, '', '' 
                       FROM employees WHERE login = %s AND password_hash = MD5(%s)"""
            result = self.execute_query(query, (login, password))
            if result:
                row = result[0]
                user = User(id=row[0], login=row[1], role=row[2], name=row[3], email=row[4], phone=row[5],
                            is_authenticated=True)
                self.set_current_user(user)
                return user

            query = """SELECT id, login, 'guest' as role, full_name, email, phone 
                       FROM guests WHERE login = %s AND password_hash = MD5(%s)"""
            result = self.execute_query(query, (login, password))
            if result:
                row = result[0]
                user = User(id=row[0], login=row[1], role=row[2], name=row[3], email=row[4], phone=row[5],
                            is_authenticated=True)
                self.set_current_user(user)
                return user

            return None
        except Exception as e:
            QMessageBox.critical(None, "Error", f"Authentication failed: {e}")
            return None

    def register_guest(self, full_name: str, passport_data: str, birth_date: str,
                       citizenship: str, phone: str, email: str, login: str, password: str) -> int:
        query = """INSERT INTO guests (full_name, passport_data, birth_date, 
                   citizenship, phone, email, login, password_hash) 
                   VALUES (%s, %s, %s, %s, %s, %s, %s, MD5(%s)) RETURNING id"""
        result = self.execute_query(query, (full_name, passport_data, birth_date,
                                            citizenship, phone, email, login, password))
        return result[0][0]

    def check_login_exists(self, login: str) -> bool:
        query = "SELECT COUNT(*) FROM guests WHERE login = %s"
        result = self.execute_query(query, (login,))
        return result[0][0] > 0 if result else False

    def check_email_exists(self, email: str) -> bool:
        query = "SELECT COUNT(*) FROM guests WHERE email = %s"
        result = self.execute_query(query, (email,))
        return result[0][0] > 0 if result else False

    def get_rooms(self, status_filter: str = None, price_min: float = None,
                  price_max: float = None) -> List[Room]:
        query = """SELECT id, room_number, type_id, price, status, floor, 
                   description, max_capacity FROM rooms WHERE 1=1"""
        params = []

        if status_filter and status_filter != 'all' and status_filter != '':
            query += " AND status = %s"
            params.append(status_filter)
            #print(f"DEBUG: Adding status filter: {status_filter}")

        if price_min is not None and price_min > 0:
            query += " AND price >= %s"
            params.append(price_min)

        if price_max is not None and price_max < 100000:
            query += " AND price <= %s"
            params.append(price_max)

        #print(f"DEBUG: Query = {query}")
        #print(f"DEBUG: Params = {params}")

        rows = self.execute_query(query, params if params else None)
        #print(f"DEBUG: Found {len(rows) if rows else 0} rooms")

        return [Room(id=r[0], room_number=r[1], type_id=r[2], price=float(r[3]),
                     status=r[4], floor=r[5], description=r[6] or '', max_capacity=r[7]) for r in rows]

    def get_room_by_id(self, room_id: int) -> Optional[Room]:
        query = """SELECT id, room_number, type_id, price, status, floor, 
                   description, max_capacity FROM rooms WHERE id = %s"""
        result = self.execute_query(query, (room_id,))
        if result:
            r = result[0]
            return Room(id=r[0], room_number=r[1], type_id=r[2], price=float(r[3]),
                        status=r[4], floor=r[5], description=r[6] or '', max_capacity=r[7])
        return None

    def add_room(self, room_number: str, type_id: int, price: float, status: str,
                 floor: int, description: str, max_capacity: int) -> int:
        query = """INSERT INTO rooms (room_number, type_id, price, status, floor, 
                   description, max_capacity) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id"""
        result = self.execute_query(query, (room_number, type_id, price, status,
                                            floor, description, max_capacity))
        return result[0][0]

    def update_room(self, room_id: int, room_number: str, type_id: int, price: float,
                    status: str, floor: int, description: str, max_capacity: int):
        query = """UPDATE rooms SET room_number=%s, type_id=%s, price=%s, 
                   status=%s, floor=%s, description=%s, max_capacity=%s WHERE id=%s"""
        self.execute_query(query, (room_number, type_id, price, status, floor,
                                   description, max_capacity, room_id), fetch=False)

    def delete_room(self, room_id: int):
        query = "DELETE FROM rooms WHERE id = %s"
        self.execute_query(query, (room_id,), fetch=False)

    def get_guests(self) -> List[Guest]:
        query = """SELECT id, full_name, passport_data, birth_date, citizenship, 
                   phone, email FROM guests"""
        rows = self.execute_query(query)
        return [Guest(id=r[0], full_name=r[1], passport_data=r[2],
                      birth_date=str(r[3]) if r[3] else '', citizenship=r[4],
                      phone=r[5], email=r[6]) for r in rows]

    def add_guest(self, full_name: str, passport_data: str, birth_date: str,
                  citizenship: str, phone: str, email: str) -> int:
        query = """INSERT INTO guests (full_name, passport_data, birth_date, 
                   citizenship, phone, email) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id"""
        result = self.execute_query(query, (full_name, passport_data, birth_date,
                                            citizenship, phone, email))
        return result[0][0]

    def update_guest(self, guest_id: int, full_name: str, passport_data: str,
                     birth_date: str, citizenship: str, phone: str, email: str):
        query = """UPDATE guests SET full_name=%s, passport_data=%s, birth_date=%s, 
                   citizenship=%s, phone=%s, email=%s WHERE id=%s"""
        self.execute_query(query, (full_name, passport_data, birth_date, citizenship,
                                   phone, email, guest_id), fetch=False)

    def delete_guest(self, guest_id: int):
        query = "DELETE FROM guests WHERE id = %s"
        self.execute_query(query, (guest_id,), fetch=False)

    def get_bookings(self) -> List[Booking]:
        query = """SELECT id, guest_id, room_id, check_in_date, check_out_date, 
                   status, guests_count, created_at FROM bookings ORDER BY created_at DESC"""
        rows = self.execute_query(query)
        return [Booking(id=r[0], guest_id=r[1], room_id=r[2], check_in_date=str(r[3]),
                        check_out_date=str(r[4]), status=r[5], guests_count=r[6],
                        created_at=str(r[7])) for r in rows]

    def get_guest_bookings(self, guest_id: int) -> List[GuestBooking]:
        query = """SELECT b.id, b.room_id, r.room_number, b.check_in_date, b.check_out_date, 
                   b.status, b.guests_count, b.created_at,
                   (b.check_out_date::date - b.check_in_date::date) * rm.price as amount
                   FROM bookings b
                   JOIN rooms r ON b.room_id = r.id
                   LEFT JOIN rooms rm ON b.room_id = rm.id
                   WHERE b.guest_id = %s
                   ORDER BY b.created_at DESC"""
        rows = self.execute_query(query, (guest_id,))
        return [GuestBooking(
            id=r[0], room_id=r[1], room_number=r[2], check_in=str(r[3]),
            check_out=str(r[4]), status=r[5], guests=r[6],
            created_at=str(r[7]), amount=float(r[8]) if r[8] else 0.0
        ) for r in rows]

    def add_booking(self, guest_id: int, room_id: int, check_in_date: str,
                    check_out_date: str, status: str, guests_count: int) -> int:
        query = """INSERT INTO bookings (guest_id, room_id, check_in_date, 
                   check_out_date, status, guests_count) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id"""
        result = self.execute_query(query, (guest_id, room_id, check_in_date,
                                            check_out_date, status, guests_count))
        return result[0][0]

    def update_booking(self, booking_id: int, guest_id: int, room_id: int,
                       check_in_date: str, check_out_date: str, status: str, guests_count: int):
        query = """UPDATE bookings SET guest_id=%s, room_id=%s, check_in_date=%s, 
                   check_out_date=%s, status=%s, guests_count=%s WHERE id=%s"""
        self.execute_query(query, (guest_id, room_id, check_in_date, check_out_date,
                                   status, guests_count, booking_id), fetch=False)

    def delete_booking(self, booking_id: int):
        query = "DELETE FROM bookings WHERE id = %s"
        self.execute_query(query, (booking_id,), fetch=False)

    def check_room_availability(self, room_id: int, start_date: str, end_date: str) -> bool:
        try:
            query = "SELECT fn_check_room_availability(%s, %s::date, %s::date)"
            result = self.execute_query(query, (room_id, start_date, end_date))
            return result[0][0] if result else True
        except:
            return True

    def get_services(self) -> List[Service]:
        query = """SELECT id, name, description, cost FROM services"""
        rows = self.execute_query(query)
        return [Service(id=r[0], name=r[1], description=r[2], cost=float(r[3])) for r in rows]

    def get_service_by_id(self, service_id: int) -> Optional[Service]:
        query = """SELECT id, name, description, cost FROM services WHERE id = %s"""
        result = self.execute_query(query, (service_id,))
        if result:
            r = result[0]
            return Service(id=r[0], name=r[1], description=r[2], cost=float(r[3]))
        return None

    def add_service(self, name: str, description: str, cost: float) -> int:
        query = """INSERT INTO services (name, description, cost) 
                   VALUES (%s, %s, %s) RETURNING id"""
        result = self.execute_query(query, (name, description, cost))
        return result[0][0]

    def get_bills(self) -> List[Bill]:
        query = """SELECT id, stay_id, total_amount, status, created_at, paid_at, 
                   due_date FROM bills ORDER BY created_at DESC"""
        rows = self.execute_query(query)
        return [Bill(id=r[0], stay_id=r[1], total_amount=float(r[2]) if r[2] else 0.0,
                     status=r[3], created_at=str(r[4]),
                     paid_at=str(r[5]) if r[5] else '',
                     due_date=str(r[6]) if r[6] else '') for r in rows]

    def update_bill_status(self, bill_id: int, status: str):
        query = """UPDATE bills SET status=%s WHERE id=%s"""
        self.execute_query(query, (status, bill_id), fetch=False)

    def get_employees(self) -> List:
        query = """SELECT id, full_name, position, login, access_level FROM employees"""
        return self.execute_query(query)

    def add_employee(self, full_name: str, position: str, login: str,
                     password: str, access_level: str) -> int:
        query = """INSERT INTO employees (full_name, position, login, 
                   password_hash, access_level) VALUES (%s, %s, %s, MD5(%s), %s) RETURNING id"""
        result = self.execute_query(query, (full_name, position, login, password, access_level))
        return result[0][0]

    def get_occupancy_stats(self) -> Dict:
        query = """SELECT 
                   COUNT(*) as total,
                   COUNT(CASE WHEN status = 'occupied' THEN 1 END) as occupied,
                   COUNT(CASE WHEN status = 'free' THEN 1 END) as free,
                   COUNT(CASE WHEN status = 'dirty' THEN 1 END) as dirty
                   FROM rooms"""
        result = self.execute_query(query)[0]
        return {'total': result[0] or 0, 'occupied': result[1] or 0,
                'free': result[2] or 0, 'dirty': result[3] or 0}

    def get_current_guests(self) -> List[Dict]:
        query = """SELECT g.full_name, r.room_number, s.planned_check_out
                   FROM stays s JOIN bookings b ON s.booking_id = b.id
                   JOIN guests g ON b.guest_id = g.id
                   JOIN rooms r ON s.room_id = r.id
                   WHERE s.status = 'active'"""
        rows = self.execute_query(query)
        return [{'name': r[0], 'room': r[1], 'check_out': str(r[2]) if r[2] else ''} for r in rows]

    def get_occupancy_report(self) -> List[Dict]:
        query = """SELECT month, rooms_booked, total_rooms, occupancy_rate, total_revenue 
                   FROM v_occupancy_report"""
        rows = self.execute_query(query)
        return [{'month': str(r[0]) if r[0] else '', 'rooms_booked': r[1],
                 'total_rooms': r[2], 'occupancy_rate': float(r[3]) if r[3] else 0.0,
                 'total_revenue': float(r[4]) if r[4] else 0.0} for r in rows]

    def get_audit_log(self, limit: int = 100) -> List[Dict]:
        query = """SELECT id, table_name, record_id, operation, changed_at, user_id 
                   FROM audit_log ORDER BY changed_at DESC LIMIT %s"""
        rows = self.execute_query(query, (limit,))
        return [{'id': r[0], 'table_name': r[1], 'record_id': r[2],
                 'operation': r[3], 'changed_at': str(r[4]) if r[4] else '', 'user_id': r[5]} for r in rows]

    def check_in_guest(self, booking_id: int):
        try:
            cursor = self.conn.cursor()
            cursor.execute("CALL sp_check_in_guest(%s)", (booking_id,))
            self.conn.commit()  # COMMIT here, not in procedure
            cursor.close()
        except Exception as e:
            try:
                self.conn.rollback()
            except:
                pass
            raise Exception(f"Check-in failed: {str(e)}")

    def check_out_guest(self, stay_id: int):
        try:
            cursor = self.conn.cursor()
            cursor.execute("CALL sp_check_out_guest(%s)", (stay_id,))
            self.conn.commit()
            cursor.close()
        except Exception as e:
            try:
                self.conn.rollback()
            except:
                pass
            raise Exception(f"Check-out failed: {str(e)}")

    def create_bill(self, stay_id: int):
        try:
            cursor = self.conn.cursor()
            cursor.execute("CALL sp_create_bill(%s)", (stay_id,))
            self.conn.commit()
            cursor.close()
        except Exception as e:
            try:
                self.conn.rollback()
            except:
                pass
            raise Exception(f"Bill creation failed: {str(e)}")

    def calc_bill_total(self, stay_id: int) -> float:
        query = "SELECT fn_calc_bill_total(%s)"
        result = self.execute_query(query, (stay_id,))
        return float(result[0][0]) if result and result[0][0] else 0.0

    def get_guests_with_active_bookings(self) -> List[Dict]:
        query = "SELECT * FROM fn_get_guests_with_active_bookings()"
        rows = self.execute_query(query)
        return [{'guest_id': r[0], 'full_name': r[1], 'email': r[2], 'active_bookings': r[3]} for r in rows]

    def get_rooms_more_expensive_than_all(self, category: str) -> List[Dict]:
        query = "SELECT * FROM fn_get_rooms_more_expensive_than_all(%s)"
        rows = self.execute_query(query, (category,))
        return [{'room_id': r[0], 'room_number': r[1], 'price': float(r[2]), 'type_name': r[3]} for r in rows]

    def get_booking_chain(self, guest_id: int) -> List[Dict]:
        query = "SELECT * FROM fn_get_booking_chain(%s)"
        rows = self.execute_query(query, (guest_id,))
        return [{'booking_id': r[0], 'room_number': r[1], 'check_in': str(r[2]),
                 'check_out': str(r[3]), 'status': r[4], 'total_amount': float(r[5]) if r[5] else 0.0} for r in rows]

    def get_all_users_summary(self) -> List[Dict]:
        query = "SELECT * FROM fn_get_all_users_summary()"
        rows = self.execute_query(query)
        return [{'user_type': r[0], 'login': r[1], 'role': r[2], 'total_count': r[3]} for r in rows]

    def get_high_revenue_months(self, min_revenue: float) -> List[Dict]:
        query = "SELECT * FROM fn_get_high_revenue_months(%s)"
        rows = self.execute_query(query, (min_revenue,))
        return [{'month': str(r[0]), 'total_bookings': r[1], 'total_revenue': float(r[2]),
                 'avg_bill': float(r[3])} for r in rows]

    def get_room_ranking_by_revenue(self) -> List[Dict]:
        query = "SELECT * FROM fn_get_room_ranking_by_revenue()"
        rows = self.execute_query(query)
        return [{'room_id': r[0], 'room_number': r[1], 'floor': r[2], 'total_revenue': float(r[3]) if r[3] else 0.0,
                 'revenue_rank': r[4], 'revenue_percentile': float(r[5]) if r[5] else 0.0} for r in rows]

    def get_service_hierarchy(self) -> List[Dict]:
        query = "SELECT * FROM fn_get_service_hierarchy()"
        rows = self.execute_query(query)
        return [{'category_id': r[0], 'category_name': r[1], 'parent_id': r[2],
                 'level': r[3], 'path': r[4]} for r in rows]

    def get_monthly_revenue_pivot(self) -> List[Dict]:
        query = "SELECT * FROM fn_get_monthly_revenue_pivot()"
        rows = self.execute_query(query)
        return [{'year': r[0], 'jan': float(r[1]), 'feb': float(r[2]), 'mar': float(r[3]),
                 'apr': float(r[4]), 'may': float(r[5]), 'jun': float(r[6]),
                 'jul': float(r[7]), 'aug': float(r[8]), 'sep': float(r[9]),
                 'oct': float(r[10]), 'nov': float(r[11]), 'dec': float(r[12]),
                 'total': float(r[13])} for r in rows]

    def get_guest_communication_list(self) -> List[Dict]:
        query = "SELECT * FROM fn_get_guest_communication_list()"
        rows = self.execute_query(query)
        return [{'guest_id': r[0], 'full_name': r[1], 'formatted_phone': r[2],
                 'email_domain': r[3], 'days_since_last_visit': int(r[4]) if r[4] else 0,
                 'greeting_message': r[5]} for r in rows]

    def process_scheduled_events(self) -> int:
        query = "SELECT fn_process_scheduled_events()"
        result = self.execute_query(query)
        return result[0][0] if result else 0

    def add_scheduled_event(self, event_name: str, event_type: str, scheduled_time: str):
        query = """INSERT INTO scheduled_events (event_name, event_type, scheduled_time) 
                   VALUES (%s, %s, %s)"""
        self.execute_query(query, (event_name, event_type, scheduled_time), fetch=False)

    def get_scheduled_events(self) -> List[Dict]:
        query = """SELECT id, event_name, event_type, scheduled_time, executed, 
                          executed_at, result FROM scheduled_events ORDER BY scheduled_time DESC"""
        rows = self.execute_query(query)
        return [{'id': r[0], 'event_name': r[1], 'event_type': r[2], 'scheduled_time': str(r[3]),
                 'executed': r[4], 'executed_at': str(r[5]) if r[5] else '', 'result': r[6]} for r in rows]

    def get_free_rooms_view(self) -> List[Room]:
        query = """SELECT id, room_number, type_id, type_name, category, price, 
                          floor, max_capacity, status, description FROM v_free_rooms"""
        rows = self.execute_query(query)
        return [Room(id=r[0], room_number=r[1], type_id=r[2], price=float(r[5]),
                     status=r[8], floor=r[6], description=r[9] or '', max_capacity=r[7]) for r in rows]

    def get_daily_occupancy(self) -> Dict:
        query = "SELECT * FROM v_daily_occupancy"
        result = self.execute_query(query)
        if result:
            r = result[0]
            return {'report_date': str(r[0]), 'total_rooms': r[1], 'occupied_rooms': r[2],
                    'free_rooms': r[3], 'dirty_rooms': r[4], 'occupancy_percent': float(r[5]) if r[5] else 0.0}
        return {}

    def get_monthly_revenue_view(self) -> List[Dict]:
        query = "SELECT * FROM v_monthly_revenue"
        rows = self.execute_query(query)
        return [{'month': str(r[0]), 'total_bookings': r[1], 'unique_guests': r[2],
                 'total_revenue': float(r[3]) if r[3] else 0.0, 'avg_bill_amount': float(r[4]) if r[4] else 0.0,
                 'paid_bills': r[5], 'unpaid_bills': r[6]} for r in rows]

    def get_guest_statistics(self) -> List[Dict]:
        query = "SELECT * FROM v_guest_statistics"
        rows = self.execute_query(query)
        return [{'id': r[0], 'full_name': r[1], 'email': r[2], 'phone': r[3],
                 'total_bookings': r[4], 'completed_stays': r[5], 'active_bookings': r[6],
                 'first_visit': str(r[7]) if r[7] else '', 'last_visit': str(r[8]) if r[8] else ''} for r in rows]

    def get_room_performance(self) -> List[Dict]:
        query = "SELECT * FROM v_room_performance"
        rows = self.execute_query(query)
        return [{'id': r[0], 'room_number': r[1], 'floor': r[2], 'price': float(r[3]),
                 'type_name': r[4], 'total_bookings': r[5], 'completed_stays': r[6],
                 'avg_revenue_per_stay': float(r[7]) if r[7] else 0.0, 'total_revenue': float(r[8]) if r[8] else 0.0}
                for r in rows]

    def add_booking_with_services(self, guest_id: int, room_id: int, check_in_date: str,
                                  check_out_date: str, status: str, guests_count: int,
                                  service_ids: list, total_amount: float) -> int:
        cursor = None
        try:
            cursor = self.conn.cursor()

            booking_query = """INSERT INTO bookings (guest_id, room_id, check_in_date, 
                               check_out_date, status, guests_count) 
                               VALUES (%s, %s, %s, %s, %s, %s) RETURNING id"""
            cursor.execute(booking_query, (guest_id, room_id, check_in_date,
                                           check_out_date, status, guests_count))
            booking_result = cursor.fetchone()
            if not booking_result:
                raise Exception("Failed to create booking")
            booking_id = booking_result[0]

            stay_query = """INSERT INTO stays (booking_id, room_id, actual_check_in, 
                              planned_check_out, status) 
                              VALUES (%s, %s, %s::timestamp, %s::timestamp, 'active') RETURNING id"""
            cursor.execute(stay_query, (booking_id, room_id, check_in_date, check_out_date))
            stay_result = cursor.fetchone()
            if not stay_result:
                raise Exception("Failed to create stay record")
            stay_id = stay_result[0]

            bill_query = """INSERT INTO bills (stay_id, total_amount, status, due_date) 
                            VALUES (%s, %s, 'unpaid', %s::date + INTERVAL '7 days') RETURNING id"""
            cursor.execute(bill_query, (stay_id, total_amount, check_in_date))
            bill_result = cursor.fetchone()
            bill_id = bill_result[0] if bill_result else None

            if service_ids and bill_id:
                for service_id in service_ids:
                    service_query = "SELECT cost FROM services WHERE id = %s"
                    cursor.execute(service_query, (service_id,))
                    service_result = cursor.fetchone()
                    service_cost = service_result[0] if service_result else 0

                    item_query = """INSERT INTO bill_items (bill_id, service_id, amount, cost) 
                                    VALUES (%s, %s, 1, %s)"""
                    cursor.execute(item_query, (bill_id, service_id, service_cost))

            room_update_query = """UPDATE rooms SET status = 'occupied' WHERE id = %s"""
            cursor.execute(room_update_query, (room_id,))


            self.conn.commit()
            cursor.close()

            return booking_id

        except Exception as e:
            if cursor:
                try:
                    cursor.close()
                except:
                    pass
            try:
                self.conn.rollback()
            except:
                pass
            raise Exception(f"Booking failed: {str(e)}")

    def get_booking_services(self, booking_id: int) -> List[Dict]:
        query = """SELECT bi.id, s.name, bi.cost, bi.amount
                   FROM bill_items bi
                   JOIN bills b ON bi.bill_id = b.id
                   JOIN services s ON bi.service_id = s.id
                   WHERE b.stay_id IN (
                       SELECT id FROM stays WHERE booking_id = %s
                   )"""
        rows = self.execute_query(query, (booking_id,))
        return [{'id': r[0], 'name': r[1], 'cost': float(r[2]), 'amount': r[3]} for r in rows]

    def get_guest_bookings_with_services(self, guest_id: int) -> List[Dict]:
        bookings = self.get_guest_bookings(guest_id)
        result = []
        for b in bookings:
            services = self.get_booking_services(b.id)
            result.append({
                'booking': b,
                'services': services
            })
        return result

    def get_room_booked_dates(self, from_date: str, to_date: str) -> Dict[int, str]:
        query = """SELECT r.id, r.room_number, 
                   STRING_AGG(b.check_in_date::text || ' to ' || b.check_out_date::text, ', ' ORDER BY b.check_in_date) as dates
                   FROM rooms r
                   LEFT JOIN bookings b ON r.id = b.room_id 
                   AND b.status IN ('confirmed', 'checked_in')
                   AND NOT (b.check_out_date <= %s::date OR b.check_in_date >= %s::date)
                   GROUP BY r.id, r.room_number"""
        rows = self.execute_query(query, (from_date, to_date))
        return {r[0]: r[2] if r[2] else "" for r in rows}

    def get_bill_services(self, bill_id: int) -> List[Dict]:
        query = """SELECT bi.id, s.name, bi.cost, bi.amount
                   FROM bill_items bi
                   JOIN services s ON bi.service_id = s.id
                   WHERE bi.bill_id = %s"""
        rows = self.execute_query(query, (bill_id,))
        return [{'id': r[0], 'name': r[1], 'cost': float(r[2]), 'amount': r[3]} for r in rows]

    def close(self):
        if self.conn:
            try:
                self.conn.commit()
                self.conn.close()
            except:
                pass
            self.conn = None

STYLESHEET = """
QLabel {
    background-color: transparent;
}
QMainWindow { background-color: #f0f2f5; }
QWidget { font-family: "Segoe UI", "Roboto", sans-serif; font-size: 14px; color: #333; }
QFrame#LoginFrame, QFrame#RegisterFrame { background-color: #ffffff; border-radius: 10px; }
QLineEdit { padding: 10px; border: 1px solid #ddd; border-radius: 5px; background-color: #fff; }
QLineEdit:focus { border: 1px solid #0078d4; }
QPushButton { background-color: #0078d4; color: black; border: none; padding: 10px 20px; border-radius: 5px; font-weight: bold; }
QPushButton:hover { background-color: #005a9e; }
QPushButton:disabled { background-color: #cccccc; }
QPushButton#DangerBtn { background-color: #dc3545; }
QPushButton#DangerBtn:hover { background-color: #c82333; }
QPushButton#SuccessBtn { background-color: #28a745; }
QPushButton#SuccessBtn:hover { background-color: #218838; }
QPushButton#WarningBtn { background-color: #ffc107; color: #333; }
QPushButton#WarningBtn:hover { background-color: #e0a800; }
QPushButton#SidebarBtn { background-color: transparent; color: #aaaaaa; text-align: left; padding: 15px; border-radius: 0; font-weight: normal; }
QPushButton#SidebarBtn:hover { background-color: #3e4146; color: white; }
QPushButton#SidebarBtn:checked { background-color: #0078d4; color: white; }
QFrame#Sidebar { background-color: #2b2d30; }
QTableWidget { background-color: white; border: 1px solid #ddd; border-radius: 5px; gridline-color: #f0f0f0; }
QTableWidget::item { padding: 8px; }
QTableWidget::item:selected { background-color: #e5f3ff; color: #333; }
QHeaderView::section { background-color: #f8f9fa; padding: 10px; border: none; border-bottom: 2px solid #ddd; font-weight: bold; color: #555; }
QLabel#HeaderLabel { font-size: 24px; font-weight: bold; color: #333; }
QLabel#StatCard { background-color: white; border-radius: 10px; padding: 20px; }
QGroupBox { border: 1px solid #ddd; border-radius: 5px; margin-top: 10px; font-weight: bold; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }
QScrollArea { border: none; background-color: #f0f2f5; }
QFrame#RoomCard { background-color: #a8a7a7; border-radius: 10px; border: 10px solid #545353; }
QFrame#RoomCard:hover { border: 10px solid #545353; }
QDialog { background-color: white; }
QListWidget { border: 1px solid #ddd; border-radius: 5px; background-color: white; }
QListWidget::item { padding: 10px; border-bottom: 1px solid #f0f0f0; }
QListWidget::item:selected { background-color: #e5f3ff; }
QCheckBox { spacing: 5px; }

QComboBox { 
    padding: 8px; 
    border: 1px solid #ddd; 
    border-radius: 5px; 
    background-color: white;
    min-width: 120px;
}
QComboBox:hover { 
    border: 1px solid #0078d4; 
}
QComboBox:focus { 
    border: 1px solid #0078d4; 
}
QTabWidget::pane { 
    border: 1px solid #ddd; 
    border-radius: 5px; 
    background-color: #ffffff;
    top: -1px;
}
QTabWidget::tab-bar { 
    alignment: left; 
    background-color: transparent;
}
QTabBar::tab { 
    background-color: #f8f9fa; 
    padding: 10px 20px; 
    border: 1px solid #ddd; 
    border-bottom: none; 
    border-radius: 5px 5px 0 0;
    color: #555;
    font-weight: 500;
}
QTabBar::tab:selected { 
    background-color: #ffffff; 
    border-bottom: 2px solid #0078d4;
    color: #0078d4;
}
QTabBar::tab:hover:!selected { 
    background-color: #e9ecef; 
}

QComboBox::drop-down { 
    border: none; 
    width: 30px;
}
QComboBox::down-arrow { 
    image: none; 
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 5px solid #666;
    margin-right: 10px;
}
QComboBox QAbstractItemView { 
    background-color: white; 
    border: 1px solid #ddd; 
    border-radius: 5px;
    selection-background-color: #e5f3ff;
    selection-color: #333;
    outline: none;
    padding: 5px;
}
QComboBox QAbstractItemView::item { 
    padding: 8px;
    border-radius: 3px;
}
QComboBox QAbstractItemView::item:hover { 
    background-color: #f0f2f5; 
}
QComboBox QAbstractItemView::item:selected { 
    background-color: #e5f3ff; 
    color: #333;
}

QDateEdit { 
    padding: 8px; 
    border: 1px solid #ddd; 
    border-radius: 5px; 
    background-color: white;
    min-width: 120px;
}
QDateEdit:hover { 
    border: 1px solid #0078d4; 
}
QDateEdit:focus { 
    border: 1px solid #0078d4; 
}
QDateEdit::drop-down { 
    border: none; 
    width: 30px;
}
QDateEdit::down-arrow { 
    image: none; 
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 5px solid #666;
    margin-right: 10px;
}
QDateEdit::up-button, QDateEdit::down-button { 
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 20px;
    border: 1px solid #ddd;
    background-color: #f8f9fa;
    border-radius: 3px;
}
QDateEdit::up-button:hover, QDateEdit::down-button:hover { 
    background-color: #e0e0e0; 
}
QDateEdit::up-arrow { 
    image: none; 
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-bottom: 4px solid #666;
    margin-bottom: 2px;
}
QDateEdit::down-arrow { 
    image: none; 
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 4px solid #666;
    margin-top: 2px;
}

QSpinBox, QDoubleSpinBox { 
    padding: 8px; 
    border: 1px solid #ddd; 
    border-radius: 5px; 
    background-color: white;
    min-width: 100px;
}
QSpinBox:hover, QDoubleSpinBox:hover { 
    border: 1px solid #0078d4; 
}
QSpinBox:focus, QDoubleSpinBox:focus { 
    border: 1px solid #0078d4; 
}
QSpinBox::up-button, QDoubleSpinBox::up-button { 
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 20px;
    border: 1px solid #ddd;
    border-left: none;
    background-color: #f8f9fa;
    border-top-right-radius: 3px;
}
QSpinBox::down-button, QDoubleSpinBox::down-button { 
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 20px;
    border: 1px solid #ddd;
    border-left: none;
    background-color: #f8f9fa;
    border-bottom-right-radius: 3px;
}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover { 
    background-color: #e0e0e0; 
}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { 
    image: none; 
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-bottom: 4px solid #666;
    margin-bottom: 2px;
}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { 
    image: none; 
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 4px solid #666;
    margin-top: 2px;
}

/* Calendar popup styling */
QCalendarWidget QToolButton { 
    background-color: white; 
    color: #333;
    border-radius: 5px;
    padding: 5px;
}
QCalendarWidget QToolButton:hover { 
    background-color: #e5f3ff; 
}
QCalendarWidget QMenu { 
    background-color: white; 
    border: 1px solid #ddd;
}
QCalendarWidget QWidget#qt_calendar_navigationbar { 
    background-color: #f8f9fa; 
    border: 1px solid #ddd;
}
"""
class DataTable(QTableWidget):
    def __init__(self, headers: List[str], parent=None):
        super().__init__(parent)
        self.setColumnCount(len(headers))
        self.setHorizontalHeaderLabels(headers)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.verticalHeader().setVisible(False)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)


class Sidebar(QFrame):
    navigate_signal = pyqtSignal(str)
    logout_signal = pyqtSignal()
    show_login_signal = pyqtSignal()
    show_register_signal = pyqtSignal()

    def __init__(self, user_role: str = 'browser', is_authenticated: bool = False, parent=None):
        super().__init__(parent)
        self.user_role = user_role
        self.is_authenticated = is_authenticated
        self.setObjectName("Sidebar")
        self.setFixedWidth(250)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 20, 0, 0)
        layout.setSpacing(5)

        self.buttons = {}
        menu_items = self._get_menu_items()
        for key, text in menu_items:
            btn = QPushButton(text)
            btn.setObjectName("SidebarBtn")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, k=key: self._on_click(k))
            layout.addWidget(btn)
            self.buttons[key] = btn

        layout.addStretch()

        if self.is_authenticated:
            self.logout_btn = QPushButton("Logout")
            self.logout_btn.clicked.connect(lambda: self.logout_signal.emit())
            layout.addWidget(self.logout_btn)
        else:
            self.login_btn = QPushButton("Login")
            self.login_btn.clicked.connect(lambda: self.show_login_signal.emit())
            layout.addWidget(self.login_btn)

            self.register_btn = QPushButton("Register")
            self.register_btn.setStyleSheet("background-color: #28a745;")
            self.register_btn.clicked.connect(lambda: self.show_register_signal.emit())
            layout.addWidget(self.register_btn)

    def _get_menu_items(self) -> List[tuple]:
        role_menus = {
            'admin': [
                ("dashboard", "Dashboard"),
                ("rooms", "Rooms"),
                ("guests", "Guests"),
                ("bookings", "Bookings"),
                ("billing", "Billing"),
                ("services", "Services"),
                ("employees", "Employees"),
                ("reports", "Reports"),
                ("events", "Events"),
                ("audit", "Audit Log"),
            ],
            'reception': [
                ("dashboard", "Dashboard"),
                ("rooms", "Rooms"),
                ("guests", "Guests"),
                ("bookings", "Bookings"),
                ("billing", "Billing"),
            ],
            'accounting': [
                ("dashboard", "Dashboard"),
                ("billing", "Billing"),
                ("reports", "Reports"),
            ],
            'service': [
                ("dashboard", "Dashboard"),
                ("rooms", "Rooms"),
                ("services", "Services"),
            ],
            'it': [
                ("dashboard", "Dashboard"),
                ("employees", "Employees"),
                ("audit", "Audit Log"),
            ],
            'guest': [
                ("profile_bookings", "Profile & Bookings"),
                ("rooms", "Browse Rooms"),
            ],
            'browser': [
                ("rooms", "Browse Rooms"),
                ("about", "About"),
            ]
        }
        return role_menus.get(self.user_role, role_menus['browser'])

    def _on_click(self, key):
        for k, btn in self.buttons.items():
            btn.setChecked(k == key)
        self.navigate_signal.emit(key)


class LoginWidget(QWidget):
    login_success = pyqtSignal(object)
    show_register_signal = pyqtSignal()
    back_to_browse_signal = pyqtSignal()

    def __init__(self, db: DatabaseService, parent=None):
        super().__init__(parent)
        self.db = db
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        frame = QFrame()
        frame.setObjectName("LoginFrame")
        frame.setFixedSize(400, 350)
        inner_layout = QVBoxLayout(frame)
        inner_layout.setSpacing(20)
        inner_layout.setContentsMargins(40, 40, 40, 40)

        title = QLabel("Login")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        inner_layout.addWidget(title)

        self.login_input = QLineEdit()
        self.login_input.setPlaceholderText("Username or Login")
        inner_layout.addWidget(self.login_input)

        self.pass_input = QLineEdit()
        self.pass_input.setPlaceholderText("Password")
        self.pass_input.setEchoMode(QLineEdit.EchoMode.Password)
        inner_layout.addWidget(self.pass_input)

        btn_login = QPushButton("Login")
        btn_login.clicked.connect(self.attempt_login)
        inner_layout.addWidget(btn_login)

        btn_back = QPushButton("Back to Browse")
        btn_back.setStyleSheet("background-color: transparent; color: #0078d4;")
        btn_back.clicked.connect(lambda: self.back_to_browse_signal.emit())
        inner_layout.addWidget(btn_back)

        layout.addWidget(frame)

    def attempt_login(self):
        try:
            login = self.login_input.text()
            password = self.pass_input.text()

            if not login or not password:
                QMessageBox.warning(self, "Error", "Please enter login and password")
                return

            user = self.db.authenticate_user(login, password)

            if user:
                self.login_success.emit(user)
            else:
                QMessageBox.critical(self, "Error", "Invalid credentials")
        except Exception as e:
            QMessageBox.critical(self, "Database Error", str(e))


class RegisterWidget(QWidget):
    register_success = pyqtSignal(object)
    back_to_login_signal = pyqtSignal()

    def __init__(self, db: DatabaseService, parent=None):
        super().__init__(parent)
        self.db = db
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMaximumHeight(550)

        frame = QFrame()
        frame.setObjectName("RegisterFrame")
        inner_layout = QFormLayout(frame)
        inner_layout.setSpacing(12)
        inner_layout.setContentsMargins(30, 30, 30, 30)

        title = QLabel("Guest Registration")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        inner_layout.addRow(title)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Full Name")
        inner_layout.addRow("Full Name:", self.name_input)

        self.passport_input = QLineEdit()
        self.passport_input.setPlaceholderText("Passport Number")
        inner_layout.addRow("Passport:", self.passport_input)

        self.birth_input = QDateEdit()
        self.birth_input.setDate(QDate.currentDate().addYears(-18))
        self.birth_input.setCalendarPopup(True)
        inner_layout.addRow("Birth Date:", self.birth_input)

        self.citizenship_input = QLineEdit()
        self.citizenship_input.setPlaceholderText("Country")
        inner_layout.addRow("Citizenship:", self.citizenship_input)

        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("+7XXX XXX-XX-XX")
        inner_layout.addRow("Phone:", self.phone_input)

        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("email@example.com")
        inner_layout.addRow("Email:", self.email_input)

        self.login_input = QLineEdit()
        self.login_input.setPlaceholderText("Choose a login")
        inner_layout.addRow("Login:", self.login_input)

        self.pass_input = QLineEdit()
        self.pass_input.setPlaceholderText("Password")
        self.pass_input.setEchoMode(QLineEdit.EchoMode.Password)
        inner_layout.addRow("Password:", self.pass_input)

        self.confirm_pass_input = QLineEdit()
        self.confirm_pass_input.setPlaceholderText("Confirm Password")
        self.confirm_pass_input.setEchoMode(QLineEdit.EchoMode.Password)
        inner_layout.addRow("Confirm:", self.confirm_pass_input)

        scroll.setWidget(frame)
        layout.addWidget(scroll)

        btn_register = QPushButton("Register")
        btn_register.clicked.connect(self.attempt_register)
        layout.addWidget(btn_register)

        btn_back = QPushButton("Back to Login")
        btn_back.setStyleSheet("background-color: transparent; color: #0078d4;")
        btn_back.clicked.connect(lambda: self.back_to_login_signal.emit())
        layout.addWidget(btn_back)

    def attempt_register(self):
        name = self.name_input.text().strip()
        passport = self.passport_input.text().strip()
        birth_date = self.birth_input.date().toString('yyyy-MM-dd')
        citizenship = self.citizenship_input.text().strip()
        phone = self.phone_input.text().strip()
        email = self.email_input.text().strip()
        login = self.login_input.text().strip()
        password = self.pass_input.text()
        confirm = self.confirm_pass_input.text()

        if not all([name, passport, citizenship, phone, email, login, password]):
            QMessageBox.warning(self, "Error", "All fields are required")
            return

        if password != confirm:
            QMessageBox.warning(self, "Error", "Passwords do not match")
            return

        if len(password) < 6:
            QMessageBox.warning(self, "Error", "Password must be at least 6 characters")
            return

        try:
            if self.db.check_login_exists(login):
                QMessageBox.warning(self, "Error", "Login already exists")
                return

            if self.db.check_email_exists(email):
                QMessageBox.warning(self, "Error", "Email already registered")
                return

            guest_id = self.db.register_guest(name, passport, birth_date, citizenship,
                                              phone, email, login, password)
            user = User(id=guest_id, login=login, role='guest', name=name, email=email, phone=phone,
                        is_authenticated=True)
            self.register_success.emit(user)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))


class BookingDialog(QDialog):
    def __init__(self, db: DatabaseService, room: Room, guest_id: int, parent=None):
        super().__init__(parent)
        self.db = db
        self.room = room
        self.guest_id = guest_id
        self.setWindowTitle(f"Book Room {room.room_number}")
        self.setFixedSize(550, 650)

        layout = QVBoxLayout(self)

        info_group = QGroupBox("Room Information")
        info_layout = QFormLayout(info_group)
        info_layout.addRow("Room:", QLabel(f"{room.room_number}"))
        info_layout.addRow("Price:", QLabel(f"{room.price} RUB/night"))
        info_layout.addRow("Capacity:", QLabel(f"{room.max_capacity} guests"))
        if room.description:
            info_layout.addRow("Description:", QLabel(room.description))
        layout.addWidget(info_group)

        dates_group = QGroupBox("Stay Details")
        dates_layout = QFormLayout(dates_group)

        self.check_in_input = QDateEdit()
        self.check_in_input.setDate(QDate.currentDate())
        self.check_in_input.setCalendarPopup(True)
        self.check_in_input.setMinimumDate(QDate.currentDate())
        self.check_in_input.dateChanged.connect(self.calculate_total)

        self.check_out_input = QDateEdit()
        self.check_out_input.setDate(QDate.currentDate().addDays(1))
        self.check_out_input.setCalendarPopup(True)
        self.check_out_input.setMinimumDate(QDate.currentDate().addDays(1))
        self.check_out_input.dateChanged.connect(self.calculate_total)

        self.guests_input = QSpinBox()
        self.guests_input.setMinimum(1)
        self.guests_input.setMaximum(room.max_capacity)
        self.guests_input.setValue(1)

        dates_layout.addRow("Check-In:", self.check_in_input)
        dates_layout.addRow("Check-Out:", self.check_out_input)
        dates_layout.addRow("Guests:", self.guests_input)
        layout.addWidget(dates_group)

        services_group = QGroupBox("Additional Services")
        services_layout = QVBoxLayout(services_group)

        self.services_list = QListWidget()
        self.services_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.services_list.itemChanged.connect(self.calculate_total)

        try:
            services = db.get_services()
            self.service_items = {}
            for service in services:
                item = QListWidgetItem(f"{service.name} - {service.cost} RUB")
                item.setData(Qt.ItemDataRole.UserRole, service.id)
                item.setData(Qt.ItemDataRole.UserRole + 1, service.cost)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
                self.services_list.addItem(item)
                self.service_items[service.id] = {'name': service.name, 'cost': service.cost}
        except Exception as e:
            self.service_items = {}
            services_layout.addWidget(QLabel("No services available"))

        services_layout.addWidget(self.services_list)
        layout.addWidget(services_group)

        breakdown_group = QGroupBox("Price Breakdown")
        breakdown_layout = QFormLayout(breakdown_group)
        self.room_total_label = QLabel("0 RUB")
        self.services_total_label = QLabel("0 RUB")
        self.total_label = QLabel("0 RUB")
        self.total_label.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        self.total_label.setStyleSheet("color: #0078d4;")
        breakdown_layout.addRow("Room Total:", self.room_total_label)
        breakdown_layout.addRow("Services Total:", self.services_total_label)
        breakdown_layout.addRow("Grand Total:", self.total_label)
        layout.addWidget(breakdown_group)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.total = 0
        self.room_total = 0
        self.services_total = 0
        self.days = 1
        self.selected_services = []
        self.calculate_total()

    def calculate_total(self):
        try:
            check_in = self.check_in_input.date()
            check_out = self.check_out_input.date()
            self.days = max(1, check_in.daysTo(check_out))

            self.room_total = self.room.price * self.days
            self.room_total_label.setText(f"{self.room_total} RUB ({self.days} nights × {self.room.price} RUB)")

            self.services_total = 0
            self.selected_services = []
            for i in range(self.services_list.count()):
                item = self.services_list.item(i)
                if item.checkState() == Qt.CheckState.Checked:
                    service_id = item.data(Qt.ItemDataRole.UserRole)
                    service_cost = item.data(Qt.ItemDataRole.UserRole + 1)
                    self.services_total += service_cost
                    self.selected_services.append(service_id)

            self.services_total_label.setText(f"{self.services_total} RUB ({len(self.selected_services)} services)")
            self.total = self.room_total + self.services_total
            self.total_label.setText(f"{self.total} RUB")

        except Exception as e:
            self.total_label.setText(f"Error: {str(e)}")

    def accept(self):
        try:
            check_in = self.check_in_input.date().toString('yyyy-MM-dd')
            check_out = self.check_out_input.date().toString('yyyy-MM-dd')
            guests = self.guests_input.value()

            if not self.db.check_room_availability(self.room.id, check_in, check_out):
                QMessageBox.critical(self, "Error", "Room not available for selected dates")
                return

            booking_id = self.db.add_booking_with_services(
                self.guest_id, self.room.id, check_in, check_out, 'confirmed',
                guests, self.selected_services, self.total
            )

            QMessageBox.information(self, "Success",
                                    f"Booking confirmed!\nBooking ID: {booking_id}\n"
                                    f"Period: {check_in} to {check_out} ({self.days} nights)\n"
                                    f"Total: {self.total} RUB")
            super().accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
class RoomDialog(QDialog):
    def __init__(self, db: DatabaseService, room_id: int = None, parent=None):
        super().__init__(parent)
        self.db = db
        self.room_id = room_id
        self.setWindowTitle("Add Room" if not room_id else "Edit Room")
        self.setFixedSize(400, 450)

        layout = QFormLayout(self)

        self.number_input = QLineEdit()
        self.type_input = QSpinBox()
        self.type_input.setMinimum(1)
        self.price_input = QDoubleSpinBox()
        self.price_input.setMaximum(100000)
        self.status_input = QComboBox()
        self.status_input.addItems(['free', 'occupied', 'dirty'])
        self.floor_input = QSpinBox()
        self.floor_input.setMinimum(1)
        self.desc_input = QTextEdit()
        self.desc_input.setMaximumHeight(60)
        self.capacity_input = QSpinBox()
        self.capacity_input.setMinimum(1)
        self.capacity_input.setMaximum(10)

        if room_id:
            room = db.get_room_by_id(room_id)
            if room:
                self.number_input.setText(room.room_number)
                self.type_input.setValue(room.type_id)
                self.price_input.setValue(room.price)
                self.status_input.setCurrentText(room.status)
                self.floor_input.setValue(room.floor)
                self.desc_input.setText(room.description or '')
                self.capacity_input.setValue(room.max_capacity)

        layout.addRow("Room Number:", self.number_input)
        layout.addRow("Type ID:", self.type_input)
        layout.addRow("Price:", self.price_input)
        layout.addRow("Status:", self.status_input)
        layout.addRow("Floor:", self.floor_input)
        layout.addRow("Description:", self.desc_input)
        layout.addRow("Capacity:", self.capacity_input)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def accept(self):
        try:
            if self.room_id:
                self.db.update_room(self.room_id, self.number_input.text(), self.type_input.value(),
                                    self.price_input.value(), self.status_input.currentText(), self.floor_input.value(),
                                    self.desc_input.toPlainText(), self.capacity_input.value())
            else:
                self.db.add_room(self.number_input.text(), self.type_input.value(),
                                 self.price_input.value(), self.status_input.currentText(), self.floor_input.value(),
                                 self.desc_input.toPlainText(), self.capacity_input.value())
            super().accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))


class GuestDialog(QDialog):
    def __init__(self, db: DatabaseService, guest_id: int = None, parent=None):
        super().__init__(parent)
        self.db = db
        self.guest_id = guest_id
        self.setWindowTitle("Add Guest" if not guest_id else "Edit Guest")
        self.setFixedSize(450, 550)  # Increased height for new fields

        layout = QFormLayout(self)

        self.name_input = QLineEdit()
        self.passport_input = QLineEdit()
        self.birth_input = QDateEdit()
        self.birth_input.setCalendarPopup(True)
        self.citizenship_input = QLineEdit()
        self.phone_input = QLineEdit()
        self.email_input = QLineEdit()

        self.login_input = QLineEdit()
        self.login_input.setPlaceholderText("Choose a login")

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Password (required for new guests)")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)

        if guest_id:
            guests = db.get_guests()
            for g in guests:
                if g.id == guest_id:
                    self.name_input.setText(g.full_name)
                    self.passport_input.setText(g.passport_data)
                    if g.birth_date:
                        self.birth_input.setDate(QDate.fromString(g.birth_date, 'yyyy-MM-dd'))
                    self.citizenship_input.setText(g.citizenship)
                    self.phone_input.setText(g.phone)
                    self.email_input.setText(g.email)
                    self.login_input.setEnabled(False)
                    self.password_input.setEnabled(False)
                    break

        layout.addRow("Full Name:", self.name_input)
        layout.addRow("Passport:", self.passport_input)
        layout.addRow("Birth Date:", self.birth_input)
        layout.addRow("Citizenship:", self.citizenship_input)
        layout.addRow("Phone:", self.phone_input)
        layout.addRow("Email:", self.email_input)
        layout.addRow("Login:", self.login_input)
        layout.addRow("Password:", self.password_input)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def accept(self):
        try:
            if not all([self.name_input.text(), self.passport_input.text(),
                        self.email_input.text()]):
                QMessageBox.warning(self, "Error", "Name, Passport, and Email are required")
                return

            if self.guest_id:
                self.db.update_guest(
                    self.guest_id,
                    self.name_input.text(),
                    self.passport_input.text(),
                    self.birth_input.date().toString('yyyy-MM-dd'),
                    self.citizenship_input.text(),
                    self.phone_input.text(),
                    self.email_input.text()
                )
            else:
                if not all([self.login_input.text(), self.password_input.text()]):
                    QMessageBox.warning(self, "Error", "Login and Password are required for new guests")
                    return

                if len(self.password_input.text()) < 6:
                    QMessageBox.warning(self, "Error", "Password must be at least 6 characters")
                    return

                if self.db.check_login_exists(self.login_input.text()):
                    QMessageBox.warning(self, "Error", "Login already exists")
                    return

                if self.db.check_email_exists(self.email_input.text()):
                    QMessageBox.warning(self, "Error", "Email already registered")
                    return

                query = """INSERT INTO guests (full_name, passport_data, birth_date, 
                           citizenship, phone, email, login, password_hash) 
                           VALUES (%s, %s, %s, %s, %s, %s, %s, MD5(%s)) RETURNING id"""
                result = self.db.execute_query(query, (
                    self.name_input.text(),
                    self.passport_input.text(),
                    self.birth_input.date().toString('yyyy-MM-dd'),
                    self.citizenship_input.text(),
                    self.phone_input.text(),
                    self.email_input.text(),
                    self.login_input.text(),
                    self.password_input.text()
                ))

            super().accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))


class ServiceDialog(QDialog):
    def __init__(self, db: DatabaseService, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Add Service")
        self.setFixedSize(400, 350)

        layout = QFormLayout(self)

        self.name_input = QLineEdit()
        self.desc_input = QTextEdit()
        self.desc_input.setMaximumHeight(60)
        self.cost_input = QDoubleSpinBox()
        self.cost_input.setMaximum(100000)

        layout.addRow("Name:", self.name_input)
        layout.addRow("Description:", self.desc_input)
        layout.addRow("Cost:", self.cost_input)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def accept(self):
        try:
            self.db.add_service(self.name_input.text(), self.desc_input.toPlainText(), self.cost_input.value())
            super().accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))


class EmployeeDialog(QDialog):
    def __init__(self, db: DatabaseService, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Add Employee")
        self.setFixedSize(400, 400)

        layout = QFormLayout(self)

        self.name_input = QLineEdit()
        self.position_input = QLineEdit()
        self.login_input = QLineEdit()
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.access_input = QComboBox()
        self.access_input.addItems(['admin', 'reception', 'accounting', 'service', 'it'])

        layout.addRow("Full Name:", self.name_input)
        layout.addRow("Position:", self.position_input)
        layout.addRow("Login:", self.login_input)
        layout.addRow("Password:", self.password_input)
        layout.addRow("Access Level:", self.access_input)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def accept(self):
        try:
            self.db.add_employee(self.name_input.text(), self.position_input.text(),
                                 self.login_input.text(), self.password_input.text(), self.access_input.currentText())
            super().accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))


class ContentPage(QWidget):
    def __init__(self, title: str, db: DatabaseService, user: User):
        super().__init__()
        self.db = db
        self.user = user
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)

        header = QLabel(title)
        header.setObjectName("HeaderLabel")
        layout.addWidget(header)

        self.content_layout = QVBoxLayout()
        layout.addLayout(self.content_layout)
        self.load_data()

    def load_data(self):
        pass


class ReportsPage(ContentPage):
    def __init__(self, title: str, db: DatabaseService, user: User):
        super().__init__(title, db, user)
        self.tabs = None

    def load_data(self):
        self.tabs = QTabWidget()

        pivot_widget = QWidget()
        pivot_layout = QVBoxLayout(pivot_widget)
        pivot_layout.addWidget(QLabel("<b>Monthly Revenue Pivot (Сводная таблица)</b>"))
        pivot_table = DataTable(["Year", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
                                 "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Total"])
        try:
            data = self.db.get_monthly_revenue_pivot()
            pivot_table.setRowCount(len(data))
            for i, row in enumerate(data):
                pivot_table.setItem(i, 0, QTableWidgetItem(str(row['year'])))
                pivot_table.setItem(i, 1, QTableWidgetItem(f"{row['jan']:.0f}"))
                pivot_table.setItem(i, 2, QTableWidgetItem(f"{row['feb']:.0f}"))
                pivot_table.setItem(i, 3, QTableWidgetItem(f"{row['mar']:.0f}"))
                pivot_table.setItem(i, 4, QTableWidgetItem(f"{row['apr']:.0f}"))
                pivot_table.setItem(i, 5, QTableWidgetItem(f"{row['may']:.0f}"))
                pivot_table.setItem(i, 6, QTableWidgetItem(f"{row['jun']:.0f}"))
                pivot_table.setItem(i, 7, QTableWidgetItem(f"{row['jul']:.0f}"))
                pivot_table.setItem(i, 8, QTableWidgetItem(f"{row['aug']:.0f}"))
                pivot_table.setItem(i, 9, QTableWidgetItem(f"{row['sep']:.0f}"))
                pivot_table.setItem(i, 10, QTableWidgetItem(f"{row['oct']:.0f}"))
                pivot_table.setItem(i, 11, QTableWidgetItem(f"{row['nov']:.0f}"))
                pivot_table.setItem(i, 12, QTableWidgetItem(f"{row['dec']:.0f}"))
                pivot_table.setItem(i, 13, QTableWidgetItem(f"{row['total']:.0f}"))
        except Exception as e:
            pivot_layout.addWidget(QLabel(f"Error: {e}"))
        pivot_layout.addWidget(pivot_table)
        self.tabs.addTab(pivot_widget, "Revenue Pivot")


        ranking_widget = QWidget()
        ranking_layout = QVBoxLayout(ranking_widget)
        ranking_layout.addWidget(QLabel("<b>Room Ranking by Revenue (Оконные функции)</b>"))
        ranking_table = DataTable(["Room", "Floor", "Total Revenue", "Rank", "Percentile"])
        try:
            data = self.db.get_room_ranking_by_revenue()
            ranking_table.setRowCount(len(data))
            for i, row in enumerate(data):
                ranking_table.setItem(i, 0, QTableWidgetItem(row['room_number']))
                ranking_table.setItem(i, 1, QTableWidgetItem(str(row['floor'])))
                ranking_table.setItem(i, 2, QTableWidgetItem(f"{row['total_revenue']:.0f} RUB"))
                ranking_table.setItem(i, 3, QTableWidgetItem(str(row['revenue_rank'])))
                ranking_table.setItem(i, 4, QTableWidgetItem(f"{row['revenue_percentile']:.1f}%"))
        except Exception as e:
            ranking_layout.addWidget(QLabel(f"Error: {e}"))
        ranking_layout.addWidget(ranking_table)
        self.tabs.addTab(ranking_widget, "Room Ranking")


        hierarchy_widget = QWidget()
        hierarchy_layout = QVBoxLayout(hierarchy_widget)
        hierarchy_layout.addWidget(QLabel("<b>Service Categories Hierarchy (Рекурсивный запрос)</b>"))
        hierarchy_table = DataTable(["Level", "Category", "Path"])
        try:
            data = self.db.get_service_hierarchy()
            hierarchy_table.setRowCount(len(data))
            for i, row in enumerate(data):
                hierarchy_table.setItem(i, 0, QTableWidgetItem(str(row['level'])))
                hierarchy_table.setItem(i, 1, QTableWidgetItem(row['category_name']))
                hierarchy_table.setItem(i, 2, QTableWidgetItem(row['path']))
        except Exception as e:
            hierarchy_layout.addWidget(QLabel(f"Error: {e}"))
        hierarchy_layout.addWidget(hierarchy_table)
        self.tabs.addTab(hierarchy_widget, "Service Hierarchy")

        comm_widget = QWidget()
        comm_layout = QVBoxLayout(comm_widget)
        comm_layout.addWidget(QLabel("<b>Guest Communication List (Функции со строками/датами)</b>"))
        comm_table = DataTable(["Guest", "Phone", "Email Domain", "Days Since Visit", "Greeting"])
        try:
            data = self.db.get_guest_communication_list()
            comm_table.setRowCount(len(data))
            for i, row in enumerate(data):
                comm_table.setItem(i, 0, QTableWidgetItem(row['full_name']))
                comm_table.setItem(i, 1, QTableWidgetItem(row['formatted_phone']))
                comm_table.setItem(i, 2, QTableWidgetItem(row['email_domain']))
                comm_table.setItem(i, 3, QTableWidgetItem(str(row['days_since_last_visit'])))
                comm_table.setItem(i, 4, QTableWidgetItem(row['greeting_message']))
        except Exception as e:
            comm_layout.addWidget(QLabel(f"Error: {e}"))
        comm_layout.addWidget(comm_table)
        self.tabs.addTab(comm_widget, "Guest Communication")

        revenue_widget = QWidget()
        revenue_layout = QVBoxLayout(revenue_widget)
        revenue_layout.addWidget(QLabel("<b>High Revenue Months (GROUP BY + HAVING)</b>"))
        revenue_table = DataTable(["Month", "Bookings", "Revenue", "Avg Bill"])
        try:
            data = self.db.get_high_revenue_months(10000)
            revenue_table.setRowCount(len(data))
            for i, row in enumerate(data):
                revenue_table.setItem(i, 0, QTableWidgetItem(row['month'][:7] if row['month'] else ''))
                revenue_table.setItem(i, 1, QTableWidgetItem(str(row['total_bookings'])))
                revenue_table.setItem(i, 2, QTableWidgetItem(f"{row['total_revenue']:.0f} RUB"))
                revenue_table.setItem(i, 3, QTableWidgetItem(f"{row['avg_bill']:.0f} RUB"))
        except Exception as e:
            revenue_layout.addWidget(QLabel(f"Error: {e}"))
        revenue_layout.addWidget(revenue_table)
        self.tabs.addTab(revenue_widget, "High Revenue")

        self.content_layout.addWidget(self.tabs)

class DashboardPage(ContentPage):
    def load_data(self):
        info = QLabel(f"Welcome, {self.user.name} ({self.user.role})")
        info.setFont(QFont("Segoe UI", 16))
        self.content_layout.addWidget(info)

        try:
            stats = self.db.get_occupancy_stats()
            stats_layout = QGridLayout()
            cards = [
                ("Total Rooms", str(stats['total']), "#0078d4"),
                ("Occupied", str(stats['occupied']), "#dc3545"),
                ("Available", str(stats['free']), "#28a745"),
                ("Dirty", str(stats['dirty']), "#ffc107"),
            ]

            for i, (label, value, color) in enumerate(cards):
                card = QFrame()
                card.setObjectName("StatCard")
                card_layout = QVBoxLayout(card)
                card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
                lbl_value = QLabel(value)
                lbl_value.setFont(QFont("Segoe UI", 24, QFont.Weight.Bold))
                lbl_value.setStyleSheet(f"color: {color};")
                card_layout.addWidget(lbl_value)
                lbl_label = QLabel(label)
                lbl_label.setStyleSheet("color: #666;")
                card_layout.addWidget(lbl_label)
                stats_layout.addWidget(card, i // 2, i % 2)

            self.content_layout.addLayout(stats_layout)

            guests = self.db.get_current_guests()
            if guests:
                self.content_layout.addWidget(QLabel("<b>Current Guests:</b>"))
                for g in guests[:5]:
                    guest_info = QLabel(f"  {g['name']} - Room {g['room']} (Checkout: {g['check_out']})")
                    guest_info.setStyleSheet("padding: 10px; background-color: #f8f9fa; border-radius: 5px;")
                    self.content_layout.addWidget(guest_info)
        except Exception as e:
            self.content_layout.addWidget(QLabel(f"Error: {e}"))


class RoomsPage(ContentPage):
    def __init__(self, title: str, db: DatabaseService, user: User):
        self.table = None
        super().__init__(title, db, user)

    def load_data(self):
        filter_frame = QFrame()
        filter_layout = QHBoxLayout(filter_frame)
        filter_layout.addWidget(QLabel("Status:"))
        self.status_filter = QComboBox()
        self.status_filter.addItems(['all', 'free', 'occupied', 'dirty'])
        self.status_filter.currentTextChanged.connect(self.apply_filters)
        filter_layout.addWidget(self.status_filter)
        filter_layout.addWidget(QLabel("Max Price:"))
        self.price_max = QDoubleSpinBox()
        self.price_max.setMaximum(100000)
        self.price_max.setValue(10000)
        self.price_max.valueChanged.connect(self.apply_filters)
        filter_layout.addWidget(self.price_max)
        filter_layout.addStretch()
        self.content_layout.addWidget(filter_frame)

        headers = ["ID", "Room", "Type", "Price", "Status", "Floor", "Capacity"]
        self.table = DataTable(headers)
        self.content_layout.addWidget(self.table)

        if self.db.check_access('rooms', 'INSERT', self.user.role):
            btn_layout = QHBoxLayout()
            btn_add = QPushButton("Add Room")
            btn_add.clicked.connect(self.add_room_dialog)
            btn_layout.addWidget(btn_add)
            btn_edit = QPushButton("Edit")
            btn_edit.clicked.connect(self.edit_room_dialog)
            btn_layout.addWidget(btn_edit)
            btn_delete = QPushButton("Delete")
            btn_delete.setObjectName("DangerBtn")
            btn_delete.clicked.connect(self.delete_room)
            btn_layout.addWidget(btn_delete)
            btn_layout.addStretch()
            self.content_layout.addLayout(btn_layout)

        self.apply_filters()

    def apply_filters(self):
        try:
            status = self.status_filter.currentText()
            price_max = self.price_max.value() if self.price_max.value() < 100000 else None
            rooms = self.db.get_rooms(status_filter=status if status != 'all' else None, price_max=price_max)
            self.table.setRowCount(len(rooms))
            for i, room in enumerate(rooms):
                self.table.setItem(i, 0, QTableWidgetItem(str(room.id)))
                self.table.setItem(i, 1, QTableWidgetItem(room.room_number))
                self.table.setItem(i, 2, QTableWidgetItem(str(room.type_id)))
                self.table.setItem(i, 3, QTableWidgetItem(f"{room.price} RUB"))
                self.table.setItem(i, 4, QTableWidgetItem(room.status))
                self.table.setItem(i, 5, QTableWidgetItem(str(room.floor)))
                self.table.setItem(i, 6, QTableWidgetItem(str(room.max_capacity)))
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def add_room_dialog(self):
        dialog = RoomDialog(self.db, parent=self)
        if dialog.exec():
            self.apply_filters()

    def edit_room_dialog(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Warning", "Select a room to edit")
            return
        room_id = int(self.table.item(row, 0).text())
        dialog = RoomDialog(self.db, room_id=room_id, parent=self)
        if dialog.exec():
            self.apply_filters()

    def delete_room(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Warning", "Select a room to delete")
            return
        room_id = int(self.table.item(row, 0).text())
        reply = QMessageBox.question(self, "Confirm", f"Delete room {room_id}?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.db.delete_room(room_id)
                self.apply_filters()
                QMessageBox.information(self, "Success", "Room deleted")
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))


class GuestsPage(ContentPage):
    def __init__(self, title: str, db: DatabaseService, user: User):
        self.table = None
        super().__init__(title, db, user)

    def load_data(self):
        headers = ["ID", "Full Name", "Passport", "Birth Date", "Citizenship", "Phone", "Email"]
        self.table = DataTable(headers)
        self.content_layout.addWidget(self.table)

        if self.db.check_access('guests', 'INSERT', self.user.role):
            btn_layout = QHBoxLayout()
            btn_add = QPushButton("Add Guest")
            btn_add.clicked.connect(self.add_guest_dialog)
            btn_layout.addWidget(btn_add)
            btn_edit = QPushButton("Edit")
            btn_edit.clicked.connect(self.edit_guest_dialog)
            btn_layout.addWidget(btn_edit)
            btn_delete = QPushButton("Delete")
            btn_delete.setObjectName("DangerBtn")
            btn_delete.clicked.connect(self.delete_guest)
            btn_layout.addWidget(btn_delete)
            btn_layout.addStretch()
            self.content_layout.addLayout(btn_layout)

        self.refresh_data()

    def refresh_data(self):
        try:
            guests = self.db.get_guests()
            self.table.setRowCount(len(guests))
            for i, g in enumerate(guests):
                self.table.setItem(i, 0, QTableWidgetItem(str(g.id)))
                self.table.setItem(i, 1, QTableWidgetItem(g.full_name))
                self.table.setItem(i, 2, QTableWidgetItem(g.passport_data))
                self.table.setItem(i, 3, QTableWidgetItem(g.birth_date))
                self.table.setItem(i, 4, QTableWidgetItem(g.citizenship))
                self.table.setItem(i, 5, QTableWidgetItem(g.phone))
                self.table.setItem(i, 6, QTableWidgetItem(g.email))
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def add_guest_dialog(self):
        dialog = GuestDialog(self.db, parent=self)
        if dialog.exec():
            self.refresh_data()

    def edit_guest_dialog(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Warning", "Select a guest to edit")
            return
        guest_id = int(self.table.item(row, 0).text())
        dialog = GuestDialog(self.db, guest_id=guest_id, parent=self)
        if dialog.exec():
            self.refresh_data()

    def delete_guest(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Warning", "Select a guest to delete")
            return
        guest_id = int(self.table.item(row, 0).text())
        reply = QMessageBox.question(self, "Confirm", f"Delete guest {guest_id}?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.db.delete_guest(guest_id)
                self.refresh_data()
                QMessageBox.information(self, "Success", "Guest deleted")
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))


class BookingsPage(ContentPage):
    def __init__(self, title: str, db: DatabaseService, user: User):
        self.table = None
        super().__init__(title, db, user)

    def load_data(self):
        self.tabs = QTabWidget()

        bookings_widget = QWidget()
        bookings_layout = QVBoxLayout(bookings_widget)

        headers = ["ID", "Guest ID", "Room ID", "Check-In", "Check-Out", "Status", "Guests"]
        self.bookings_table = DataTable(headers)
        bookings_layout.addWidget(self.bookings_table)

        if self.db.check_access('bookings', 'UPDATE', self.user.role):
            btn_layout = QHBoxLayout()

            btn_checkin = QPushButton("Check-In")
            btn_checkin.setObjectName("SuccessBtn")
            btn_checkin.clicked.connect(self.check_in_guest)
            btn_layout.addWidget(btn_checkin)

            btn_layout.addStretch()
            bookings_layout.addLayout(btn_layout)

        self.tabs.addTab(bookings_widget, "Bookings")

        stays_widget = QWidget()
        stays_layout = QVBoxLayout(stays_widget)

        headers = ["Stay ID", "Booking ID", "Room", "Check-In", "Planned Out", "Actual Out", "Status"]
        self.stays_table = DataTable(headers)
        stays_layout.addWidget(self.stays_table)

        if self.db.check_access('bookings', 'UPDATE', self.user.role):
            btn_layout = QHBoxLayout()

            btn_checkout = QPushButton("Check-Out")
            btn_checkout.setObjectName("WarningBtn")
            btn_checkout.clicked.connect(self.check_out_guest)
            btn_layout.addWidget(btn_checkout)

            btn_layout.addStretch()
            stays_layout.addLayout(btn_layout)

        self.tabs.addTab(stays_widget, "Stays")

        self.content_layout.addWidget(self.tabs)

        refresh_btn = QPushButton("Refresh All")
        refresh_btn.clicked.connect(self.refresh_all)
        self.content_layout.addWidget(refresh_btn)

        self.refresh_all()

    def refresh_all(self):
        self.refresh_bookings()
        self.refresh_stays()

    def refresh_bookings(self):
        try:
            bookings = self.db.get_bookings()
            self.bookings_table.setRowCount(len(bookings))
            for i, b in enumerate(bookings):
                self.bookings_table.setItem(i, 0, QTableWidgetItem(str(b.id)))
                self.bookings_table.setItem(i, 1, QTableWidgetItem(str(b.guest_id)))
                self.bookings_table.setItem(i, 2, QTableWidgetItem(str(b.room_id)))
                self.bookings_table.setItem(i, 3, QTableWidgetItem(b.check_in_date))
                self.bookings_table.setItem(i, 4, QTableWidgetItem(b.check_out_date))
                self.bookings_table.setItem(i, 5, QTableWidgetItem(b.status))
                self.bookings_table.setItem(i, 6, QTableWidgetItem(str(b.guests_count)))
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def refresh_stays(self):
        try:
            query = """SELECT s.id, s.booking_id, r.room_number, s.actual_check_in, 
                              s.planned_check_out, s.actual_check_out, s.status
                       FROM stays s
                       JOIN rooms r ON s.room_id = r.id
                       ORDER BY s.id DESC"""
            stays = self.db.execute_query(query)
            self.stays_table.setRowCount(len(stays) if stays else 0)
            for i, s in enumerate(stays or []):
                self.stays_table.setItem(i, 0, QTableWidgetItem(str(s[0])))
                self.stays_table.setItem(i, 1, QTableWidgetItem(str(s[1])))
                self.stays_table.setItem(i, 2, QTableWidgetItem(s[2]))
                self.stays_table.setItem(i, 3, QTableWidgetItem(str(s[3])[:19] if s[3] else ''))
                self.stays_table.setItem(i, 4, QTableWidgetItem(str(s[4])[:19] if s[4] else ''))
                self.stays_table.setItem(i, 5, QTableWidgetItem(str(s[5])[:19] if s[5] else ''))
                self.stays_table.setItem(i, 6, QTableWidgetItem(s[6]))
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def check_in_guest(self):
        row = self.bookings_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Warning", "Select a booking")
            return
        booking_id = int(self.bookings_table.item(row, 0).text())
        reply = QMessageBox.question(self, "Confirm",
                                     f"Check-in for booking {booking_id}?\n(Uses sp_check_in_guest procedure)",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.db.check_in_guest(booking_id)
                self.refresh_all()
                QMessageBox.information(self, "Success", "Guest checked in successfully")
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def check_out_guest(self):
        row = self.stays_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Warning", "Select a stay")
            return
        stay_id = int(self.stays_table.item(row, 0).text())
        reply = QMessageBox.question(self, "Confirm",
                                     f"Check-out for stay {stay_id}?\n(Uses sp_check_out_guest procedure)",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.db.check_out_guest(stay_id)
                self.refresh_all()
                QMessageBox.information(self, "Success", "Guest checked out successfully")
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))


class EventsPage(ContentPage):
    def __init__(self, title: str, db: DatabaseService, user: User):
        super().__init__(title, db, user)

    def load_data(self):
        form_group = QGroupBox("Schedule New Event")
        form_layout = QFormLayout(form_group)

        self.event_name_input = QLineEdit()
        self.event_name_input.setPlaceholderText("e.g., Daily Room Status Update")
        form_layout.addRow("Event Name:", self.event_name_input)

        self.event_type_input = QComboBox()
        self.event_type_input.addItems(['ROOM_STATUS_UPDATE', 'BILL_OVERDUE_CHECK'])
        form_layout.addRow("Event Type:", self.event_type_input)

        self.scheduled_time_input = QDateEdit()
        self.scheduled_time_input.setDateTime(datetime.now())
        self.scheduled_time_input.setCalendarPopup(True)
        form_layout.addRow("Scheduled Time:", self.scheduled_time_input)

        btn_add = QPushButton("Schedule Event")
        btn_add.clicked.connect(self.add_event)
        form_layout.addRow(btn_add)
        self.content_layout.addWidget(form_group)

        btn_process = QPushButton("⚙ Process Pending Events (fn_process_scheduled_events)")
        btn_process.clicked.connect(self.process_events)
        self.content_layout.addWidget(btn_process)

        headers = ["ID", "Name", "Type", "Scheduled", "Executed", "Executed At", "Result"]
        self.table = DataTable(headers)
        self.content_layout.addWidget(self.table)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.clicked.connect(self.refresh_data)
        self.content_layout.addWidget(btn_refresh)

        self.refresh_data()

    def add_event(self):
        try:
            self.db.add_scheduled_event(
                self.event_name_input.text(),
                self.event_type_input.currentText(),
                self.scheduled_time_input.dateTime().toString('yyyy-MM-dd HH:mm:ss')
            )
            QMessageBox.information(self, "Success", "Event scheduled")
            self.refresh_data()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def process_events(self):
        try:
            count = self.db.process_scheduled_events()
            QMessageBox.information(self, "Success", f"Processed {count} events")
            self.refresh_data()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def refresh_data(self):
        try:
            events = self.db.get_scheduled_events()
            self.table.setRowCount(len(events))
            for i, e in enumerate(events):
                self.table.setItem(i, 0, QTableWidgetItem(str(e['id'])))
                self.table.setItem(i, 1, QTableWidgetItem(e['event_name']))
                self.table.setItem(i, 2, QTableWidgetItem(e['event_type']))
                self.table.setItem(i, 3, QTableWidgetItem(e['scheduled_time'][:19] if e['scheduled_time'] else ''))
                self.table.setItem(i, 4, QTableWidgetItem("✓" if e['executed'] else "○"))
                self.table.setItem(i, 5, QTableWidgetItem(e['executed_at'][:19] if e['executed_at'] else ''))
                self.table.setItem(i, 6, QTableWidgetItem(e['result'] or '-'))
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))


class BillingPage(ContentPage):
    def load_data(self):
        filter_layout = QHBoxLayout()
        self.show_unpaid_only = QCheckBox("Unpaid Only")
        self.show_unpaid_only.stateChanged.connect(self.refresh_data)
        filter_layout.addWidget(self.show_unpaid_only)
        filter_layout.addStretch()
        self.content_layout.addLayout(filter_layout)

        headers = ["ID", "Stay ID", "Amount", "Services", "Status", "Created", "Due Date"]
        self.table = DataTable(headers)
        self.content_layout.addWidget(self.table)

        if self.db.check_access('bills', 'UPDATE', self.user.role):
            btn_layout = QHBoxLayout()
            btn_pay = QPushButton("Mark Paid")
            btn_pay.setObjectName("SuccessBtn")
            btn_pay.clicked.connect(self.pay_bill)
            btn_layout.addWidget(btn_pay)
            btn_layout.addStretch()
            self.content_layout.addLayout(btn_layout)

        self.refresh_data()

    def refresh_data(self):
        bills = self.db.get_bills()
        self.table.setRowCount(len(bills))
        for i, b in enumerate(bills):
            # Get services for this bill
            services = self.db.get_bill_services(b.id)
            services_str = ", ".join([s['name'] for s in services]) if services else "-"

            self.table.setItem(i, 0, QTableWidgetItem(str(b.id)))
            self.table.setItem(i, 1, QTableWidgetItem(str(b.stay_id)))
            self.table.setItem(i, 2, QTableWidgetItem(f"{b.total_amount} RUB"))
            self.table.setItem(i, 3, QTableWidgetItem(services_str))
            self.table.setItem(i, 4, QTableWidgetItem(b.status))
            self.table.setItem(i, 5, QTableWidgetItem(b.created_at[:10] if b.created_at else ''))
            self.table.setItem(i, 6, QTableWidgetItem(b.due_date if b.due_date else ''))

    def pay_bill(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Warning", "Select a bill")
            return
        bill_id = int(self.table.item(row, 0).text())
        try:
            self.db.update_bill_status(bill_id, 'paid')
            self.refresh_data()
            QMessageBox.information(self, "Success", "Bill marked as paid")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))


class ServicesPage(ContentPage):
    def __init__(self, title: str, db: DatabaseService, user: User):
        self.table = None
        super().__init__(title, db, user)

    def load_data(self):
        headers = ["ID", "Name", "Description", "Cost"]
        self.table = DataTable(headers)
        self.content_layout.addWidget(self.table)

        if self.db.check_access('services', 'INSERT', self.user.role):
            btn_layout = QHBoxLayout()
            btn_add = QPushButton("Add Service")
            btn_add.clicked.connect(self.add_service_dialog)
            btn_layout.addWidget(btn_add)
            btn_layout.addStretch()
            self.content_layout.addLayout(btn_layout)

        self.refresh_data()

    def refresh_data(self):
        try:
            services = self.db.get_services()
            self.table.setRowCount(len(services))
            for i, s in enumerate(services):
                self.table.setItem(i, 0, QTableWidgetItem(str(s.id)))
                self.table.setItem(i, 1, QTableWidgetItem(s.name))
                self.table.setItem(i, 2, QTableWidgetItem(s.description))
                self.table.setItem(i, 3, QTableWidgetItem(f"{s.cost} RUB"))
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def add_service_dialog(self):
        dialog = ServiceDialog(self.db, parent=self)
        if dialog.exec():
            self.refresh_data()


class EmployeesPage(ContentPage):
    def __init__(self, title: str, db: DatabaseService, user: User):
        self.table = None
        super().__init__(title, db, user)

    def load_data(self):
        headers = ["ID", "Name", "Position", "Login", "Access Level"]
        self.table = DataTable(headers)
        self.content_layout.addWidget(self.table)

        if self.db.check_access('employees', 'INSERT', self.user.role):
            btn_layout = QHBoxLayout()
            btn_add = QPushButton("Add Employee")
            btn_add.clicked.connect(self.add_employee_dialog)
            btn_layout.addWidget(btn_add)
            btn_layout.addStretch()
            self.content_layout.addLayout(btn_layout)

        self.refresh_data()

    def refresh_data(self):
        try:
            employees = self.db.get_employees()
            self.table.setRowCount(len(employees))
            for i, e in enumerate(employees):
                self.table.setItem(i, 0, QTableWidgetItem(str(e[0])))
                self.table.setItem(i, 1, QTableWidgetItem(e[1]))
                self.table.setItem(i, 2, QTableWidgetItem(e[2]))
                self.table.setItem(i, 3, QTableWidgetItem(e[3]))
                self.table.setItem(i, 4, QTableWidgetItem(e[4]))
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def add_employee_dialog(self):
        dialog = EmployeeDialog(self.db, parent=self)
        if dialog.exec():
            self.refresh_data()


class AuditPage(ContentPage):
    def load_data(self):
        headers = ["ID", "Table", "Record ID", "Operation", "Changed At", "User ID"]
        table = DataTable(headers)

        try:
            logs = self.db.get_audit_log(50)
            table.setRowCount(len(logs))
            for i, log in enumerate(logs):
                table.setItem(i, 0, QTableWidgetItem(str(log['id'])))
                table.setItem(i, 1, QTableWidgetItem(log['table_name']))
                table.setItem(i, 2, QTableWidgetItem(str(log['record_id'])))
                table.setItem(i, 3, QTableWidgetItem(log['operation']))
                table.setItem(i, 4, QTableWidgetItem(log['changed_at'][:19] if log['changed_at'] else ''))
                table.setItem(i, 5, QTableWidgetItem(str(log['user_id']) if log['user_id'] else '-'))
        except Exception as e:
            self.content_layout.addWidget(QLabel(f"Error: {e}"))
            return

        self.content_layout.addWidget(table)


class ReportsPage(ContentPage):
    def load_data(self):
        try:
            report = self.db.get_occupancy_report()
            table = DataTable(["Month", "Rooms Booked", "Total Rooms", "Occupancy Rate", "Revenue"])
            table.setRowCount(len(report))
            for i, r in enumerate(report):
                table.setItem(i, 0, QTableWidgetItem(r['month'][:7] if r['month'] else ''))
                table.setItem(i, 1, QTableWidgetItem(str(r['rooms_booked'])))
                table.setItem(i, 2, QTableWidgetItem(str(r['total_rooms'])))
                table.setItem(i, 3, QTableWidgetItem(f"{r['occupancy_rate']}%"))
                table.setItem(i, 4, QTableWidgetItem(f"{r['total_revenue']} RUB"))
            self.content_layout.addWidget(table)
        except Exception as e:
            self.content_layout.addWidget(QLabel(f"Error: {e}"))


class GuestProfileBookingsPage(ContentPage):

    def __init__(self, title: str, db: DatabaseService, user: User):
        super().__init__(title, db, user)
        self.bookings_container = None

    def load_data(self):
        profile = QFrame()
        profile.setObjectName("ProfileCard")
        profile.setStyleSheet("""
            QFrame#ProfileCard {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 10px;
                padding: 20px;
            }
            QFrame#ProfileCard QLabel {
                background-color: transparent;
                color: #333;
            }
        """)
        profile_layout = QFormLayout(profile)
        profile_layout.addRow("Name:", QLabel(self.user.name))
        profile_layout.addRow("Login:", QLabel(self.user.login))
        profile_layout.addRow("Email:", QLabel(self.user.email))
        profile_layout.addRow("Phone:", QLabel(self.user.phone))
        profile_layout.addRow("Role:", QLabel("Guest"))
        self.content_layout.addWidget(profile)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #005a9e;
            }
        """)
        refresh_btn.clicked.connect(self.refresh_data)
        self.content_layout.addWidget(refresh_btn)

        header_label = QLabel("<b>My Bookings:</b>")
        header_label.setStyleSheet("background-color: transparent; color: #333; font-size: 16px;")
        self.content_layout.addWidget(header_label)
        self.bookings_container = QWidget()
        self.bookings_container.setStyleSheet("""
            QWidget {
                background-color: #f0f2f5;
            }
            QWidget QLabel {
                background-color: transparent;
            }
        """)
        self.bookings_layout = QVBoxLayout(self.bookings_container)
        self.bookings_layout.setSpacing(15)
        self.content_layout.addWidget(self.bookings_container)

        self.refresh_data()

    def refresh_data(self):
        while self.bookings_layout.count():
            item = self.bookings_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        try:
            bookings_data = self.db.get_guest_bookings_with_services(self.user.id)
            if not bookings_data:
                no_bookings_label = QLabel("No bookings found")
                no_bookings_label.setStyleSheet("""
                    QLabel {
                        background-color: transparent;
                        color: #666;
                        font-style: italic;
                        padding: 20px;
                    }
                """)
                self.bookings_layout.addWidget(no_bookings_label)
                return

            for data in bookings_data:
                b = data['booking']
                services = data['services']
                card = QFrame()
                card.setObjectName("BookingCard")
                card.setStyleSheet("""
                    QFrame#BookingCard {
                        background-color: #ffffff;
                        border: 1px solid #e0e0e0;
                        border-radius: 10px;
                        padding: 15px;
                    }
                    QFrame#BookingCard:hover {
                        border: 2px solid #0078d4;
                        background-color: #f8f9fa;
                    }
                    QFrame#BookingCard QLabel {
                        background-color: transparent;
                        color: #333;
                    }
                """)

                layout = QVBoxLayout(card)
                layout.setSpacing(8)

                header = QLabel(f"<b>Booking #{b.id}</b> - Room {b.room_number}")
                header.setStyleSheet("background-color: transparent; color: #333; font-size: 15px; font-weight: bold;")
                layout.addWidget(header)

                check_in_label = QLabel(f"Check-In: {b.check_in}")
                check_in_label.setStyleSheet("background-color: transparent; color: #666;")
                layout.addWidget(check_in_label)

                check_out_label = QLabel(f"Check-Out: {b.check_out}")
                check_out_label.setStyleSheet("background-color: transparent; color: #666;")
                layout.addWidget(check_out_label)

                guests_label = QLabel(f"Guests: {b.guests}")
                guests_label.setStyleSheet("background-color: transparent; color: #666;")
                layout.addWidget(guests_label)

                status_label = QLabel(f"Status: {b.status}")
                status_label.setStyleSheet("background-color: transparent; color: #666;")
                layout.addWidget(status_label)

                if services:
                    services_header = QLabel("<b>Additional Services:</b>")
                    services_header.setStyleSheet("background-color: transparent; color: #0078d4; font-weight: bold;")
                    layout.addWidget(services_header)

                    for svc in services:
                        svc_item = QLabel(f"{svc['name']} - {svc['cost']} RUB")
                        svc_item.setStyleSheet("background-color: transparent; color: #888; margin-left: 10px;")
                        layout.addWidget(svc_item)

                total_label = QLabel(f"<b>Total: {b.amount} RUB</b>")
                total_label.setStyleSheet(
                    "background-color: transparent; color: #28a745; font-size: 15px; font-weight: bold;")
                layout.addWidget(total_label)

                self.bookings_layout.addWidget(card)

        except Exception as e:
            error_label = QLabel(f"Error: {e}")
            error_label.setStyleSheet("background-color: transparent; color: #dc3545;")
            self.bookings_layout.addWidget(error_label)


class RoomCard(QFrame):
    def __init__(self, room: Room, booked_dates: str = "", on_book=None, parent=None):
        super().__init__(parent)
        self.room = room
        self.setObjectName("RoomCard")
        self.setFixedSize(300, 260)
        self.setMinimumSize(300, 260)
        self.setStyleSheet("""
            QFrame#RoomCard {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 10px;
            }
            QFrame#RoomCard:hover {
                border: 2px solid #0078d4;
                background-color: #f8f9fa;
            }
            QFrame#RoomCard QLabel {
                background-color: transparent;
            }
            QFrame#RoomCard QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 5px;
                font-weight: bold;
            }
            QFrame#RoomCard QPushButton:hover {
                background-color: #005a9e;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)


        header = QHBoxLayout()
        room_num = QLabel(f"No. {room.room_number}")
        room_num.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        room_num.setStyleSheet("background-color: transparent; color: #333;")
        header.addWidget(room_num)

        status_badge = QLabel(room.status.upper())
        status_color = '#28a745' if room.status == 'free' else '#dc3545'
        status_badge.setStyleSheet(f"""
            background-color: {status_color};
            color: white; padding: 5px 10px; border-radius: 15px; font-size: 12px;
            font-weight: bold;
        """)
        header.addWidget(status_badge)
        header.addStretch()
        layout.addLayout(header)


        info = QLabel(f"Floor: {room.floor} | Capacity: {room.max_capacity} guests")
        info.setStyleSheet("background-color: transparent; color: #666; font-size: 12px;")
        layout.addWidget(info)


        if room.description:
            desc = QLabel(room.description[:60] + "..." if len(room.description) > 60 else room.description)
            desc.setStyleSheet("background-color: transparent; color: #888; font-size: 11px;")
            desc.setWordWrap(True)
            layout.addWidget(desc)


        if booked_dates:
            dates_label = QLabel(f"Booked: {booked_dates}")
            dates_label.setStyleSheet(
                "background-color: transparent; color: #dc3545; font-size: 11px; font-weight: bold;")
            dates_label.setWordWrap(True)
            layout.addWidget(dates_label)


        price = QLabel(f"{room.price} RUB/night")
        price.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        price.setStyleSheet("background-color: transparent; color: #0078d4;")
        layout.addWidget(price)

        layout.addStretch()

        if on_book and room.status == 'free':
            btn_book = QPushButton("Book Now")
            btn_book.clicked.connect(lambda: on_book(room))
            layout.addWidget(btn_book)
        elif room.status != 'free':
            unavailable = QLabel("Unavailable")
            unavailable.setStyleSheet(
                "background-color: transparent; color: #dc3545; font-weight: bold; font-size: 14px;")
            unavailable.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(unavailable)


class GuestRoomsPage(ContentPage):
    def __init__(self, title: str, db: DatabaseService, user: User):
        super().__init__(title, db, user)
        self.status_filter = None
        self.current_status = 'all'

    def load_data(self):
        filter_frame = QFrame()
        filter_frame.setStyleSheet("background-color: #ffffff; border-radius: 5px; padding: 10px;")
        filter_layout = QHBoxLayout(filter_frame)
        filter_layout.setSpacing(15)

        filter_layout.addWidget(QLabel("Check-In:"))
        self.check_in = QDateEdit()
        self.check_in.setDate(QDate.currentDate())
        self.check_in.setCalendarPopup(True)
        self.check_in.dateChanged.connect(self.apply_filters)
        filter_layout.addWidget(self.check_in)

        filter_layout.addWidget(QLabel("Check-Out:"))
        self.check_out = QDateEdit()
        self.check_out.setDate(QDate.currentDate().addDays(3))
        self.check_out.setCalendarPopup(True)
        self.check_out.dateChanged.connect(self.apply_filters)
        filter_layout.addWidget(self.check_out)

        filter_layout.addWidget(QLabel("Status:"))
        self.status_filter = QComboBox()
        self.status_filter.addItems(['all', 'free', 'occupied', 'dirty'])
        self.status_filter.setCurrentIndex(0)
        self.status_filter.currentTextChanged.connect(self.apply_filters)
        filter_layout.addWidget(self.status_filter)

        filter_layout.addWidget(QLabel("Max Price:"))
        self.max_price = QDoubleSpinBox()
        self.max_price.setMaximum(100000)
        self.max_price.setValue(10000)
        self.max_price.setPrefix("₽ ")
        self.max_price.valueChanged.connect(self.apply_filters)
        filter_layout.addWidget(self.max_price)

        btn_filter = QPushButton("Refresh")
        btn_filter.clicked.connect(self.apply_filters)
        filter_layout.addWidget(btn_filter)

        filter_layout.addStretch()
        self.content_layout.addWidget(filter_frame)

        self.info_label = QLabel("Showing all rooms")
        self.info_label.setStyleSheet("color: #666; font-style: italic; padding: 5px;")
        self.content_layout.addWidget(self.info_label)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("background-color: #f0f2f5; border: none;")
        self.content_layout.addWidget(self.scroll)

        self.cards_widget = QWidget()
        self.cards_widget.setStyleSheet("background-color: #f0f2f5;")
        self.cards_layout = QGridLayout(self.cards_widget)
        self.cards_layout.setSpacing(20)
        self.cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.cards_widget)

        self.apply_filters()

    def apply_filters(self):
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        try:
            status = self.status_filter.currentText() if self.status_filter else 'all'
            self.current_status = status

            price_max = self.max_price.value() if self.max_price.value() < 100000 else None
            check_in = self.check_in.date().toString('yyyy-MM-dd')
            check_out = self.check_out.date().toString('yyyy-MM-dd')
            status_filter = None if status == 'all' else status

            #print(f"DEBUG: Status = '{status}', Passing status_filter = {status_filter}")

            rooms = self.db.get_rooms(status_filter=status_filter, price_max=price_max)
            booked_info = self.db.get_room_booked_dates(check_in, check_out)

            row, col = 0, 0
            for room in rooms:
                booked_dates = booked_info.get(room.id, "")
                card = RoomCard(room, booked_dates, on_book=self.book_room)
                self.cards_layout.addWidget(card, row, col)
                col += 1
                if col >= 3:
                    col = 0
                    row += 1

            #self.info_label.setText(f"Showing {len(rooms)} rooms | Status: {status} | {check_in} to {check_out}")
            #print(f"DEBUG: Found {len(rooms)} rooms")

        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            self.info_label.setText(f"Error: {e}")
            #print(f"DEBUG: Error = {e}")

    def book_room(self, room: Room):
        if not self.user or not self.user.is_authenticated:
            QMessageBox.information(self, "Login Required",
                                    "Please login or register to book a room")
            return

        if self.user.role not in ['guest']:
            QMessageBox.information(self, "Info",
                                    "Staff members should use the Bookings page for reservations")
            return

        try:
            dialog = BookingDialog(self.db, room, self.user.id, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.apply_filters()
                self.refresh_parent_profile()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def refresh_parent_profile(self):
        parent = self.parent()
        while parent:
            if hasattr(parent, 'pages') and 'profile_bookings' in parent.pages:
                try:
                    parent.pages['profile_bookings'].refresh_data()
                except:
                    pass
                break
            parent = parent.parent()


class AboutPage(ContentPage):
    def load_data(self):
        about_text = """
        <h2>Hotel</h2>
        <p><b>Version:</b> 3.14</p>
        """
        label = QLabel(about_text)
        label.setWordWrap(True)
        label.setStyleSheet("padding: 20px; background-color: white; border-radius: 10px;")
        self.content_layout.addWidget(label)

class MainWorkspace(QWidget):
    def __init__(self, db: DatabaseService, user: User, parent=None):
        super().__init__(parent)
        self.db = db
        self.user = user
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = Sidebar(user.role, user.is_authenticated, self)
        layout.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        self.stack.setObjectName("ContentArea")
        layout.addWidget(self.stack)

        self.pages = self._create_pages()
        for page in self.pages.values():
            self.stack.addWidget(page)

        self.sidebar.navigate_signal.connect(self.navigate_to)
        self.sidebar.logout_signal.connect(lambda: parent.logout())
        self.navigate_to(list(self.pages.keys())[0])

    def _create_pages(self) -> Dict[str, QWidget]:
        role_pages = {
            'admin': {
                "dashboard": DashboardPage("Dashboard", self.db, self.user),
                "rooms": RoomsPage("Rooms", self.db, self.user),
                "guests": GuestsPage("Guests", self.db, self.user),
                "bookings": BookingsPage("Bookings", self.db, self.user),
                "billing": BillingPage("Billing", self.db, self.user),
                "services": ServicesPage("Services", self.db, self.user),
                "employees": EmployeesPage("Employees", self.db, self.user),
                "reports": ReportsPage("Reports", self.db, self.user),
                "events": EventsPage("Events", self.db, self.user),
                "audit": AuditPage("Audit Log", self.db, self.user),
            },
            'reception': {
                "dashboard": DashboardPage("Dashboard", self.db, self.user),
                "rooms": RoomsPage("Rooms", self.db, self.user),
                "guests": GuestsPage("Guests", self.db, self.user),
                "bookings": BookingsPage("Bookings", self.db, self.user),
                "billing": BillingPage("Billing", self.db, self.user),
            },
            'accounting': {
                "dashboard": DashboardPage("Financial Dashboard", self.db, self.user),
                "billing": BillingPage("Bills", self.db, self.user),
                "reports": ReportsPage("Reports", self.db, self.user),
            },
            'service': {
                "dashboard": DashboardPage("Dashboard", self.db, self.user),
                "rooms": RoomsPage("Rooms", self.db, self.user),
                "services": ServicesPage("Services", self.db, self.user),
            },
            'it': {
                "dashboard": DashboardPage("Dashboard", self.db, self.user),
                "employees": EmployeesPage("Employees", self.db, self.user),
                "audit": AuditPage("Audit Log", self.db, self.user),
            },
            'guest': {  # Authenticated guest
                "profile_bookings": GuestProfileBookingsPage("Profile & Bookings", self.db, self.user),
                "rooms": GuestRoomsPage("Browse Rooms", self.db, self.user),
            },
            'browser': {  # Anonymous browser
                "rooms": GuestRoomsPage("Browse Rooms", self.db, self.user),
                "about": AboutPage("About", self.db, self.user),
            }
        }
        return role_pages.get(self.user.role, role_pages['admin'])

    def navigate_to(self, key: str):
        if key in self.pages:
            self.stack.setCurrentWidget(self.pages[key])


class MainWindow(QMainWindow):
    def __init__(self, db: DatabaseService):
        super().__init__()
        self.db = db
        self.setWindowTitle("Отель?")
        self.setGeometry(100, 100, 1400, 900)

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        self.browser_workspace = MainWorkspace(db, User(0, '', 'browser', 'Browser', is_authenticated=False), self)
        self.browser_workspace.sidebar.show_login_signal.connect(self.show_login)
        self.browser_workspace.sidebar.show_register_signal.connect(self.show_register)
        self.stack.addWidget(self.browser_workspace)


        self.login_widget = LoginWidget(db)
        self.login_widget.login_success.connect(self.on_login_success)
        self.login_widget.back_to_browse_signal.connect(self.back_to_browse)
        self.stack.addWidget(self.login_widget)


        self.register_widget = RegisterWidget(db)
        self.register_widget.register_success.connect(self.on_login_success)
        self.register_widget.back_to_login_signal.connect(self.show_login)
        self.stack.addWidget(self.register_widget)

        self.stack.setCurrentWidget(self.browser_workspace)
        self.show()

    def show_login(self):
        self.stack.setCurrentWidget(self.login_widget)

    def show_register(self):
        self.stack.setCurrentWidget(self.register_widget)

    def on_login_success(self, user: User):
        user.is_authenticated = True
        workspace = MainWorkspace(self.db, user, self)
        self.stack.addWidget(workspace)
        self.stack.setCurrentWidget(workspace)

    def back_to_browse(self):
        self.stack.setCurrentWidget(self.browser_workspace)

    def logout(self):
        self.stack.setCurrentWidget(self.browser_workspace)

    def closeEvent(self, event):
        self.db.close()
        event.accept()


def run_app():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    db = DatabaseService()
    window = MainWindow(db)
    sys.exit(app.exec())


if __name__ == "__main__":
    run_app()