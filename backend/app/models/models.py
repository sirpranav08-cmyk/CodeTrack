from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utc_now():
    return datetime.now(timezone.utc)




class AppUser(Base):
    __tablename__ = "app_users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, index=True)  # admin | teacher | user
    teacher_id = Column(Integer, ForeignKey("app_users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    teacher = relationship("AppUser", remote_side=[id], backref="mapped_users")


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False, index=True)
    atcoder_username = Column(String(80), nullable=True, unique=True, index=True)
    codeforces_username = Column(String(80), nullable=True, unique=True, index=True)
    codechef_username = Column(String(80), nullable=True, unique=True, index=True)
    leetcode_username = Column(String(80), nullable=True, unique=True, index=True)
    email = Column(String(255), nullable=True)
    teacher_id = Column(Integer, ForeignKey("app_users.id", ondelete="SET NULL"), nullable=True, index=True)
    owner_user_id = Column(Integer, ForeignKey("app_users.id", ondelete="SET NULL"), nullable=True, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    atcoder_stats = relationship(
        "AtCoderStatistic",
        back_populates="student",
        uselist=False,
        cascade="all, delete-orphan",
    )
    codeforces_stats = relationship(
        "CodeforcesStatistic",
        back_populates="student",
        uselist=False,
        cascade="all, delete-orphan",
    )
    codechef_stats = relationship(
        "CodeChefStatistic",
        back_populates="student",
        uselist=False,
        cascade="all, delete-orphan",
    )
    leetcode_stats = relationship(
        "LeetCodeStatistic",
        back_populates="student",
        uselist=False,
        cascade="all, delete-orphan",
    )
    contest_history = relationship(
        "ContestHistory",
        back_populates="student",
        cascade="all, delete-orphan",
    )
    targets = relationship(
        "Target",
        back_populates="student",
        cascade="all, delete-orphan",
    )


class AtCoderStatistic(Base):
    __tablename__ = "atcoder_statistics"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), unique=True, nullable=False)
    current_rating = Column(Integer, nullable=True)
    highest_rating = Column(Integer, nullable=True)
    total_solved = Column(Integer, default=0, nullable=False)
    contest_count = Column(Integer, default=0, nullable=False)
    difficulty_statistics = Column(JSON, default=dict, nullable=False)
    recent_submissions = Column(JSON, default=list, nullable=False)
    last_error = Column(String(500), nullable=True)
    last_updated = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    student = relationship("Student", back_populates="atcoder_stats")


class CodeforcesStatistic(Base):
    __tablename__ = "codeforces_statistics"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), unique=True, nullable=False)
    current_rating = Column(Integer, nullable=True)
    maximum_rating = Column(Integer, nullable=True)
    current_rank = Column(String(60), nullable=True)
    maximum_rank = Column(String(60), nullable=True)
    total_solved = Column(Integer, default=0, nullable=False)
    contest_count = Column(Integer, default=0, nullable=False)
    difficulty_statistics = Column(JSON, default=dict, nullable=False)
    recent_submissions = Column(JSON, default=list, nullable=False)
    last_error = Column(String(500), nullable=True)
    last_updated = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    student = relationship("Student", back_populates="codeforces_stats")


class CodeChefStatistic(Base):
    __tablename__ = "codechef_statistics"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), unique=True, nullable=False)
    current_rating = Column(Integer, nullable=True)
    highest_rating = Column(Integer, nullable=True)
    stars = Column(String(20), nullable=True)
    global_rank = Column(Integer, nullable=True)
    country_rank = Column(Integer, nullable=True)
    total_solved = Column(Integer, default=0, nullable=False)
    contest_count = Column(Integer, default=0, nullable=False)
    last_error = Column(String(500), nullable=True)
    last_updated = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    student = relationship("Student", back_populates="codechef_stats")


class LeetCodeStatistic(Base):
    __tablename__ = "leetcode_statistics"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), unique=True, nullable=False)
    current_rating = Column(Integer, nullable=True)
    global_ranking = Column(Integer, nullable=True)
    attended_contests = Column(Integer, default=0, nullable=False)
    total_solved = Column(Integer, default=0, nullable=False)
    easy_solved = Column(Integer, default=0, nullable=False)
    medium_solved = Column(Integer, default=0, nullable=False)
    hard_solved = Column(Integer, default=0, nullable=False)
    last_error = Column(String(500), nullable=True)
    last_updated = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    student = relationship("Student", back_populates="leetcode_stats")


class ContestHistory(Base):
    __tablename__ = "contest_history"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    platform = Column(String(20), nullable=False, index=True)
    contest_name = Column(String(255), nullable=False)
    old_rating = Column(Integer, nullable=False)
    new_rating = Column(Integer, nullable=False)
    rating_change = Column(Integer, nullable=False)
    contest_date = Column(DateTime(timezone=True), nullable=False, index=True)

    student = relationship("Student", back_populates="contest_history")

    __table_args__ = (
        Index("ix_contest_history_student_platform_date", "student_id", "platform", "contest_date"),
    )


class Target(Base):
    __tablename__ = "targets"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    platform = Column(String(20), nullable=False)
    difficulty = Column(String(20), nullable=False)
    target_count = Column(Integer, nullable=False, default=0)

    student = relationship("Student", back_populates="targets")

    __table_args__ = (
        UniqueConstraint("student_id", "platform", "difficulty", name="uq_student_platform_difficulty"),
    )


class TeacherStudentAssignment(Base):
    __tablename__ = "teacher_student_assignments"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    teacher_id = Column(Integer, ForeignKey("app_users.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_by_user_id = Column(Integer, ForeignKey("app_users.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(20), default="active", nullable=False, index=True)  # pending | active | removed
    assigned_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_tsa_student_status", "student_id", "status"),
    )
