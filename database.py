"""
Private ERP — Database models (SQLAlchemy + SQLite)
Faris & Onyx workspace
"""

import os
from datetime import datetime, date
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Date, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "private_erp.db")
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True)
    code = Column(String(20), unique=True, nullable=False)
    name = Column(String(200), nullable=False)
    description = Column(Text, default="")
    tag = Column(String(50), default="")       # e.g. "WebGIS", "AI", "Hành chính"
    status = Column(String(20), default="Open")  # Open / Working / Completed / Cancelled
    priority = Column(String(10), default="Medium")  # High / Medium / Low
    percent = Column(Float, default=0.0)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tasks = relationship("Task", back_populates="project", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="project", cascade="all, delete-orphan")


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True)
    subject = Column(String(300), nullable=False)
    description = Column(Text, default="")
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=True)
    status = Column(String(20), default="Open")   # Open / Working / Pending Review / Completed
    priority = Column(String(10), default="Medium") # High / Medium / Low
    assignee = Column(String(50), default="Onyx")    # "Faris" or "Onyx"
    progress = Column(Float, default=0.0)
    parent_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)  # sub-task parent
    file_refs = Column(Text, default="")  # file paths + report IDs (JSON string)
    exp_start_date = Column(Date, nullable=True)
    exp_end_date = Column(Date, nullable=True)
    completed_on = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project = relationship("Project", back_populates="tasks")
    parent = relationship("Task", remote_side="Task.id", back_populates="children")
    children = relationship("Task", back_populates="parent", cascade="all, delete-orphan")
    comments = relationship("Comment", back_populates="task", cascade="all, delete-orphan", order_by="Comment.created_at")


class Comment(Base):
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    author = Column(String(50), default="Faris")  # Faris or Onyx
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    task = relationship("Task", back_populates="comments")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True)
    title = Column(String(300), nullable=False)
    content = Column(Text, default="")
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=True)
    report_type = Column(String(50), default="daily")  # daily / weekly / technical / note
    author = Column(String(50), default="Onyx")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project = relationship("Project", back_populates="reports")


def init_db():
    Base.metadata.create_all(engine)
    db = SessionLocal()
    db.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
