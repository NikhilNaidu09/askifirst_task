import os
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, ForeignKey, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

# Database configuration
# The database file chats.db will be created in the project directory
DATABASE_URL = "sqlite:///./chats.db"

# Create SQLAlchemy engine with sqlite-specific argument to allow cross-thread access
engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False}
)

# SQLite does not enforce foreign keys by default.
# The event listener below enables PRAGMA foreign_keys=ON on connection.
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

# Session creator
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Declarative base model
Base = declarative_base()

class Thread(Base):
    __tablename__ = "threads"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # One Thread -> Many Messages
    # cascade="all, delete-orphan" handles cascading deletion of related messages when a thread is deleted
    messages = relationship(
        "Message", 
        back_populates="thread", 
        cascade="all, delete-orphan",
        passive_deletes=True
    )

class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    thread_id = Column(
        Integer, 
        ForeignKey("threads.id", ondelete="CASCADE"), 
        nullable=False
    )
    role = Column(String, nullable=False)  # 'user' or 'assistant'
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Many Messages -> One Thread
    thread = relationship("Thread", back_populates="messages")

class GlobalMemory(Base):
    __tablename__ = "global_memories"

    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)

def create_tables():
    """Initializes the SQLite database tables if they do not exist."""
    Base.metadata.create_all(bind=engine)
