"""
Database management for PC Backend AI System.

This module provides:
- SQLite database initialization and management
- Database schema creation and migrations
- Connection pooling and transaction management
- Database utilities and helpers
"""

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple
from datetime import datetime
import json
import logging

from app.config import get_settings

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages SQLite database connections and schema."""
    
    def __init__(self, db_path: Optional[str] = None):
        """Initialize database manager."""
        self.settings = get_settings()
        self.db_path = db_path or self._get_default_db_path()
        self._local = threading.local()
        self._lock = threading.Lock()
        self._initialized = False
        
        # Ensure database directory exists
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize database
        self.initialize_database()
    
    def _get_default_db_path(self) -> str:
        """Get default database path."""
        # Use persistent data directory instead of temp directory
        data_dir = Path(self.settings.data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        db_path = str(data_dir / "pc_backend.db")
        
        # Log the database path for debugging
        logger.info(f"Database path: {db_path}")
        return db_path
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get thread-local database connection."""
        if not hasattr(self._local, 'connection'):
            self._local.connection = sqlite3.connect(
                self.db_path,
                check_same_thread=False,
                timeout=30.0
            )
            # Enable foreign keys and WAL mode (temporarily disabled for debugging)
            # self._local.connection.execute("PRAGMA foreign_keys = ON")
            self._local.connection.execute("PRAGMA foreign_keys = OFF")  # Temporarily disable
            self._local.connection.execute("PRAGMA journal_mode = WAL")
            self._local.connection.execute("PRAGMA synchronous = NORMAL")
            self._local.connection.row_factory = sqlite3.Row
        
        return self._local.connection
    
    @contextmanager
    def get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Get database connection context manager."""
        conn = self._get_connection()
        try:
            yield conn
        except Exception:
            conn.rollback()
            raise
        finally:
            # Don't close connection, keep it for thread reuse
            pass
    
    @contextmanager
    def transaction(self) -> Generator[sqlite3.Connection, None, None]:
        """Get database transaction context manager."""
        conn = self._get_connection()
        try:
            conn.execute("BEGIN")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    
    def initialize_database(self) -> None:
        """Initialize database schema."""
        with self._lock:
            if self._initialized:
                return
            
            logger.info(f"Initializing database at {self.db_path}")
            
            with self.transaction() as conn:
                # Create tables
                self._create_jobs_table(conn)
                self._create_job_events_table(conn)
                self._create_comic_folders_table(conn)
                self._create_image_files_table(conn)
                self._create_uploads_table(conn)
                self._create_paired_devices_table(conn)
                self._create_system_metrics_table(conn)
                self._create_conversations_table(conn)
                self._create_messages_table(conn)
                
                # Create indices
                self._create_indices(conn)
                
                # Run migrations
                self._run_migrations(conn)
                
                # Insert schema version
                self._set_schema_version(conn, "1.1")
            
            self._initialized = True
            logger.info("Database initialization complete")
    
    def _create_jobs_table(self, conn: sqlite3.Connection) -> None:
        """Create jobs table with idempotency support."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                priority INTEGER NOT NULL DEFAULT 0,
                
                -- Idempotency and deduplication
                idempotency_key TEXT,
                folder_hashes TEXT,  -- JSON array
                batch_hash TEXT,
                duplicate_of TEXT,
                
                -- Timestamps
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                started_at TIMESTAMP,
                completed_at TIMESTAMP,
                claimed_at TIMESTAMP,
                claimed_by TEXT,  -- Worker identifier
                
                -- Job data
                comic_folders TEXT,  -- JSON
                processing_options TEXT,  -- JSON
                results TEXT,  -- JSON
                
                -- Progress and status
                progress REAL DEFAULT 0.0,
                current_task TEXT,
                estimated_completion TIMESTAMP,
                
                -- Error handling
                error_message TEXT,
                error_category TEXT,
                retry_count INTEGER DEFAULT 0,
                
                -- Cancellation
                cancel_requested BOOLEAN DEFAULT FALSE,
                cancel_reason TEXT,
                
                -- Extensible metadata
                custom_metadata TEXT,  -- JSON
                tags TEXT,  -- JSON array
                
                -- Schema version
                schema_version TEXT DEFAULT '1.1',
                
                FOREIGN KEY (device_id) REFERENCES paired_devices(device_id),
                UNIQUE(idempotency_key, device_id)
            )
        """)
    
    def _create_job_events_table(self, conn: sqlite3.Connection) -> None:
        """Create job events table for WebSocket replay and audit trail."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS job_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                device_id TEXT,
                event_type TEXT NOT NULL,
                event_data TEXT,  -- JSON
                sequence_number INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                
                FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE
            )
        """)
    
    def _create_comic_folders_table(self, conn: sqlite3.Connection) -> None:
        """Create comic folders table."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS comic_folders (
                id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                name TEXT NOT NULL,
                path TEXT,
                folder_hash TEXT,
                image_count INTEGER DEFAULT 0,
                total_size_bytes INTEGER DEFAULT 0,
                metadata TEXT,  -- JSON
                analysis_result TEXT,  -- JSON
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                
                FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE
            )
        """)
    
    def _create_image_files_table(self, conn: sqlite3.Connection) -> None:
        """Create image files table."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS image_files (
                id TEXT PRIMARY KEY,
                folder_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                content_type TEXT,
                size_bytes INTEGER,
                checksum TEXT,
                upload_path TEXT,
                analysis TEXT,  -- JSON
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                
                FOREIGN KEY (folder_id) REFERENCES comic_folders(id) ON DELETE CASCADE
            )
        """)
    
    def _create_uploads_table(self, conn: sqlite3.Connection) -> None:
        """Create uploads table for file tracking."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS uploads (
                id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                content_type TEXT,
                size_bytes INTEGER,
                checksum TEXT,
                upload_path TEXT,
                upload_status TEXT DEFAULT 'pending',  -- pending, uploading, completed, failed
                upload_progress REAL DEFAULT 0.0,
                chunk_count INTEGER DEFAULT 0,
                chunks_completed INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                
                FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE
            )
        """)
    
    def _create_paired_devices_table(self, conn: sqlite3.Connection) -> None:
        """Create paired devices table."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS paired_devices (
                device_id TEXT PRIMARY KEY,
                device_name TEXT,
                auth_token TEXT,
                pairing_code TEXT,
                pairing_expires_at TIMESTAMP,
                last_seen TIMESTAMP,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    
    def _create_system_metrics_table(self, conn: sqlite3.Connection) -> None:
        """Create system metrics table."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS system_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metric_name TEXT NOT NULL,
                metric_value REAL,
                metadata TEXT  -- JSON
            )
        """)
    
    def _create_conversations_table(self, conn: sqlite3.Connection) -> None:
        """Create conversations table for chat system."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                conversation_id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                device_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                
                FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
                FOREIGN KEY (device_id) REFERENCES paired_devices(device_id)
            )
        """)
    
    def _create_messages_table(self, conn: sqlite3.Connection) -> None:
        """Create messages table for chat system."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                message_id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                generation_id TEXT,  -- For tracking streaming generations
                metadata TEXT,  -- JSON for additional data
                
                FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
            )
        """)
    
    def _create_indices(self, conn: sqlite3.Connection) -> None:
        """Create database indices for performance."""
        indices = [
            # Jobs table indices
            "CREATE INDEX IF NOT EXISTS idx_jobs_device_id ON jobs(device_id)",
            "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)",
            "CREATE INDEX IF NOT EXISTS idx_jobs_priority ON jobs(priority DESC)",
            "CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at)",
            "CREATE INDEX IF NOT EXISTS idx_jobs_batch_hash ON jobs(batch_hash)",
            "CREATE INDEX IF NOT EXISTS idx_jobs_claimed ON jobs(claimed_at, claimed_by)",
            
            # Job events indices
            "CREATE INDEX IF NOT EXISTS idx_job_events_job_id ON job_events(job_id)",
            "CREATE INDEX IF NOT EXISTS idx_job_events_sequence ON job_events(sequence_number)",
            "CREATE INDEX IF NOT EXISTS idx_job_events_device_id ON job_events(device_id)",
            "CREATE INDEX IF NOT EXISTS idx_job_events_created_at ON job_events(created_at)",
            
            # Comic folders indices
            "CREATE INDEX IF NOT EXISTS idx_comic_folders_job_id ON comic_folders(job_id)",
            "CREATE INDEX IF NOT EXISTS idx_comic_folders_hash ON comic_folders(folder_hash)",
            
            # Image files indices
            "CREATE INDEX IF NOT EXISTS idx_image_files_folder_id ON image_files(folder_id)",
            "CREATE INDEX IF NOT EXISTS idx_image_files_checksum ON image_files(checksum)",
            
            # Uploads indices
            "CREATE INDEX IF NOT EXISTS idx_uploads_job_id ON uploads(job_id)",
            "CREATE INDEX IF NOT EXISTS idx_uploads_status ON uploads(upload_status)",
            
            # System metrics indices
            "CREATE INDEX IF NOT EXISTS idx_system_metrics_name ON system_metrics(metric_name)",
            "CREATE INDEX IF NOT EXISTS idx_system_metrics_timestamp ON system_metrics(timestamp)",
            
            # Chat system indices
            "CREATE INDEX IF NOT EXISTS idx_conversations_job_id ON conversations(job_id)",
            "CREATE INDEX IF NOT EXISTS idx_conversations_device_id ON conversations(device_id)",
            "CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON messages(conversation_id)",
            "CREATE INDEX IF NOT EXISTS idx_messages_created_at ON messages(created_at)",
            "CREATE INDEX IF NOT EXISTS idx_messages_generation_id ON messages(generation_id)"
        ]
        
        for index_sql in indices:
            conn.execute(index_sql)
    
    def _set_schema_version(self, conn: sqlite3.Connection, version: str) -> None:
        """Set database schema version."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_info (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        conn.execute("""
            INSERT OR REPLACE INTO schema_info (key, value, updated_at)
            VALUES ('version', ?, CURRENT_TIMESTAMP)
        """, (version,))
    
    def _run_migrations(self, conn: sqlite3.Connection) -> None:
        """Run database migrations."""
        current_version = self.get_schema_version()
        
        # Migration 1.0 -> 1.1: Add progress_message column to jobs table
        if current_version is None or current_version < "1.1":
            logger.info("Running migration: Adding progress_message column to jobs table")
            try:
                # Check if column already exists
                cursor = conn.execute("PRAGMA table_info(jobs)")
                columns = [row[1] for row in cursor.fetchall()]
                
                if 'progress_message' not in columns:
                    conn.execute("ALTER TABLE jobs ADD COLUMN progress_message TEXT")
                    logger.info("Added progress_message column to jobs table")
                else:
                    logger.info("progress_message column already exists")
                    
            except Exception as e:
                logger.warning(f"Migration failed (non-critical): {e}")
    
    def get_schema_version(self) -> Optional[str]:
        """Get current database schema version."""
        try:
            with self.get_connection() as conn:
                cursor = conn.execute("""
                    SELECT value FROM schema_info WHERE key = 'version'
                """)
                row = cursor.fetchone()
                return row['value'] if row else None
        except sqlite3.OperationalError:
            # schema_info table doesn't exist yet
            return None
    
    def close_all_connections(self) -> None:
        """Close all database connections."""
        if hasattr(self._local, 'connection'):
            self._local.connection.close()
            delattr(self._local, 'connection')


# Global database manager instance
_db_manager: Optional[DatabaseManager] = None


def get_database_manager() -> DatabaseManager:
    """Get global database manager instance."""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
    return _db_manager


def init_database(db_path: Optional[str] = None) -> DatabaseManager:
    """Initialize database with optional custom path."""
    global _db_manager
    _db_manager = DatabaseManager(db_path)
    return _db_manager