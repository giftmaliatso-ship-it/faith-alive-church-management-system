from datetime import datetime
from .extensions import db
from werkzeug.security import generate_password_hash, check_password_hash


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    password = db.Column(
        db.String(255),
        nullable=False
    )

    role = db.Column(
        db.String(50),
        default="admin"
    )

    # Admin profile photo
    photo = db.Column(
        db.String(255),
        nullable=True
    )

    def set_password(self, password):
        self.password = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(
            self.password,
            password
        )

class Member(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    gender = db.Column(db.String(20))
    department = db.Column(db.String(100))
    date_joined = db.Column(db.Date)

    photo = db.Column(db.String(255), nullable=True)

class Attendance(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    member_id = db.Column(
        db.Integer,
        db.ForeignKey("member.id")
    )

    date = db.Column(
        db.Date
    )

    # Service or occasion attended
    occasion = db.Column(
        db.String(100),
        nullable=False,
        default="Sunday Service"
    )

    status = db.Column(
        db.String(20)
    )

    member = db.relationship(
        "Member",
        backref="attendance"
    )

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    event_date = db.Column(db.Date)


class Finance(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    member_id = db.Column(
        db.Integer,
        db.ForeignKey("member.id"),
        nullable=True
    )

    category = db.Column(db.String(100))
    amount = db.Column(db.Float)
    description = db.Column(db.Text)
    date = db.Column(db.Date)

    member = db.relationship(
        "Member",
        backref="finance_records"
    )
    from datetime import datetime

class Visitor(db.Model):
    __tablename__ = "visitors"

    id = db.Column(db.Integer, primary_key=True)

    full_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(30))
    email = db.Column(db.String(120))
    address = db.Column(db.String(200))

    date_of_visit = db.Column(
        db.Date,
        nullable=False,
        default=datetime.utcnow
    )

    invited_by = db.Column(db.String(150))

    follow_up_status = db.Column(
        db.String(50),
        default="Pending"
    )

    notes = db.Column(db.Text)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def __repr__(self):
        return f"<Visitor {self.full_name}>"