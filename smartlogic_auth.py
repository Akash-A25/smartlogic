"""Authentication and PostgreSQL operations for the SmartLogix Streamlit app."""

import os
import re
import uuid
from dataclasses import dataclass
from functools import lru_cache

import bcrypt
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


load_dotenv()

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass(frozen=True)
class AuthenticatedUser:
    email: str
    name: str
    role: str
    customer_id: str | None = None
    admin_id: str | None = None


def validate_email(email: str) -> str:
    normalized = email.strip().lower()
    if not EMAIL_PATTERN.fullmatch(normalized):
        raise ValueError("Enter a valid email address.")
    return normalized


def validate_password(password: str) -> None:
    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")


def hash_password(password: str) -> str:
    validate_password(password)
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except (ValueError, TypeError, UnicodeEncodeError):
        return False


@lru_cache(maxsize=1)
def get_engine():
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return create_engine(database_url, pool_pre_ping=True)

    host = os.getenv("RDS_HOST")
    port = os.getenv("RDS_PORT")
    database = os.getenv("RDS_DATABASE")
    username = os.getenv("RDS_USERNAME")
    password = os.getenv("RDS_PASSWORD")
    if all((host, port, database, username, password)):
        host = host.split("=", 1)[-1].strip()
        return create_engine(
            URL.create(
                "postgresql+psycopg2",
                username=username,
                password=password,
                host=host,
                port=int(port),
                database=database,
            ),
            pool_pre_ping=True,
        )

    raise RuntimeError("Configure DATABASE_URL or all five RDS_* PostgreSQL settings in .env.")


def authenticate(email: str, password: str, engine=None) -> AuthenticatedUser | None:
    normalized = validate_email(email)
    db = engine or get_engine()
    with db.connect() as connection:
        row = connection.execute(
            text(
                """
                SELECT u.email, u.password_hash, u.role, u.customer_id, u.admin_id,
                       COALESCE(c.customer_name, a.admin_name, u.email) AS display_name
                FROM user_auth AS u
                LEFT JOIN customers_table AS c ON c.customer_id = u.customer_id
                LEFT JOIN admin_table AS a ON a.admin_id = u.admin_id
                WHERE lower(u.email) = :email
                """
            ),
            {"email": normalized},
        ).mappings().first()

    if not row or not verify_password(password, row["password_hash"]):
        return None

    return AuthenticatedUser(
        email=row["email"],
        name=row["display_name"],
        role=row["role"],
        customer_id=row["customer_id"],
        admin_id=row["admin_id"],
    )


def register_customer(
    name: str,
    email: str,
    password: str,
    *,
    phone: str = "",
    city: str = "",
    state: str = "",
    pincode: str = "",
    engine=None,
) -> None:
    normalized_name = name.strip()
    if not normalized_name:
        raise ValueError("Enter your full name.")
    normalized_email = validate_email(email)
    password_hash = hash_password(password)
    customer_id = str(uuid.uuid4())

    phone_value = None
    if phone.strip():
        phone_value = re.sub(r"\D", "", phone)
        if not phone_value:
            raise ValueError("Enter a valid phone number.")
    pincode_value = None
    if pincode.strip():
        if not pincode.strip().isdigit():
            raise ValueError("Pincode must contain digits only.")
        pincode_value = int(pincode.strip())

    db = engine or get_engine()
    with db.begin() as connection:
        connection.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:email)::bigint)"),
            {"email": normalized_email},
        )
        existing_email = connection.execute(
            text(
                """
                SELECT 1 FROM user_auth WHERE lower(email) = :email
                UNION ALL
                SELECT 1 FROM customers_table WHERE lower(email) = :email
                UNION ALL
                SELECT 1 FROM admin_table WHERE lower(email) = :email
                LIMIT 1
                """
            ),
            {"email": normalized_email},
        ).first()
        if existing_email:
            raise ValueError("That email address is already registered.")
        connection.execute(
            text(
                """
                INSERT INTO customers_table
                    (customer_id, customer_name, email, phone, city, state, pincode,
                     signup_date, is_prime_member, lifetime_orders, avg_rating_given)
                VALUES
                    (:customer_id, :name, :email, :phone, :city, :state, :pincode,
                     CURRENT_DATE, 0, 0, 0)
                """
            ),
            {
                "customer_id": customer_id,
                "name": normalized_name,
                "email": normalized_email,
                "phone": phone_value,
                "city": city.strip() or None,
                "state": state.strip() or None,
                "pincode": pincode_value,
            },
        )
        connection.execute(
            text(
                """
                INSERT INTO user_auth (email, password_hash, role, customer_id)
                VALUES (:email, :password_hash, 'customer', :customer_id)
                """
            ),
            {
                "email": normalized_email,
                "password_hash": password_hash,
                "customer_id": customer_id,
            },
        )


def create_admin_account(
    name: str,
    email: str,
    password: str,
    company_id: int,
    *,
    actor_email: str,
    engine=None,
) -> None:
    normalized_name = name.strip()
    if not normalized_name:
        raise ValueError("Enter the admin's full name.")
    normalized_email = validate_email(email)
    password_hash = hash_password(password)
    admin_id = str(uuid.uuid4())

    db = engine or get_engine()
    with db.begin() as connection:
        actor_role = connection.execute(
            text("SELECT role FROM user_auth WHERE lower(email) = :email"),
            {"email": validate_email(actor_email)},
        ).scalar_one_or_none()
        if actor_role != "admin":
            raise PermissionError("Only an authenticated admin can create another admin account.")
        connection.execute(
            text(
                """
                INSERT INTO admin_table (admin_id, admin_name, company_id, email)
                VALUES (:admin_id, :name, :company_id, :email)
                """
            ),
            {
                "admin_id": admin_id,
                "name": normalized_name,
                "company_id": company_id,
                "email": normalized_email,
            },
        )
        connection.execute(
            text(
                """
                INSERT INTO user_auth (email, password_hash, role, admin_id)
                VALUES (:email, :password_hash, 'admin', :admin_id)
                """
            ),
            {
                "email": normalized_email,
                "password_hash": password_hash,
                "admin_id": admin_id,
            },
        )


def bootstrap_first_admin(
    name: str,
    email: str,
    password: str,
    company_id: int,
    *,
    engine=None,
) -> None:
    normalized_name = name.strip()
    if not normalized_name:
        raise ValueError("Enter the admin's full name.")
    normalized_email = validate_email(email)
    password_hash = hash_password(password)
    admin_id = str(uuid.uuid4())

    db = engine or get_engine()
    with db.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(729321)"))
        existing_admin = connection.execute(
            text("SELECT 1 FROM user_auth WHERE role = 'admin' LIMIT 1")
        ).first()
        if existing_admin:
            raise PermissionError("An admin account already exists; use the admin dashboard to add another.")
        existing_profile = connection.execute(
            text(
                """
                SELECT admin_id FROM admin_table
                WHERE lower(email) = :email
                """
            ),
            {"email": normalized_email},
        ).first()
        if existing_profile:
            admin_id = existing_profile[0]
        else:
            connection.execute(
                text(
                    """
                    INSERT INTO admin_table (admin_id, admin_name, company_id, email)
                    VALUES (:admin_id, :name, :company_id, :email)
                    """
                ),
                {
                    "admin_id": admin_id,
                    "name": normalized_name,
                    "company_id": company_id,
                    "email": normalized_email,
                },
            )
        connection.execute(
            text(
                """
                INSERT INTO user_auth (email, password_hash, role, admin_id)
                VALUES (:email, :password_hash, 'admin', :admin_id)
                """
            ),
            {
                "email": normalized_email,
                "password_hash": password_hash,
                "admin_id": admin_id,
            },
        )


def get_customers(engine=None):
    db = engine or get_engine()
    with db.connect() as connection:
        return connection.execute(
            text(
                """
                SELECT customer_id, customer_name, email, phone, city, state, pincode,
                       signup_date, customer_segment, is_prime_member,
                       lifetime_orders, avg_rating_given
                FROM customers_table
                ORDER BY signup_date DESC NULLS LAST, customer_name
                """
            )
        ).mappings().all()


def get_customer_count(engine=None) -> int:
    db = engine or get_engine()
    with db.connect() as connection:
        return int(connection.execute(text("SELECT COUNT(*) FROM customers_table")).scalar_one())
