"""
Chat repository for PC Backend AI System.

This module provides:
- Conversation management with device ownership
- Message storage and retrieval
- Context isolation and security
- Streaming message support
"""

import json
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import logging
import sqlite3

from app.database import get_database_manager
from app.schemas import ChatMessage, MessageRole

logger = logging.getLogger(__name__)


class ChatRepository:
    """Repository for chat system with database persistence."""
    
    def __init__(self):
        self.db = get_database_manager()
    
    def create_conversation(
        self,
        job_id: str,
        device_id: str,
        conversation_id: Optional[str] = None
    ) -> str:
        """
        Create a new conversation tied to a job and device.
        
        Returns:
            conversation_id: The created conversation ID
        """
        if not conversation_id:
            conversation_id = str(uuid.uuid4())
        
        with self.db.transaction() as conn:
            # Verify job exists and belongs to device
            cursor = conn.execute("""
                SELECT id FROM jobs WHERE id = ? AND device_id = ?
            """, (job_id, device_id))
            
            if not cursor.fetchone():
                raise ValueError(f"Job {job_id} not found or not owned by device {device_id}")
            
            # Create conversation
            conn.execute("""
                INSERT INTO conversations (conversation_id, job_id, device_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
            """, (conversation_id, job_id, device_id, datetime.utcnow(), datetime.utcnow()))
            
            logger.info(f"Created conversation {conversation_id} for job {job_id}, device {device_id}")
            return conversation_id
    
    def get_conversation(
        self,
        conversation_id: str,
        device_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get conversation by ID with device ownership check.
        
        Returns:
            Conversation data or None if not found/not owned
        """
        with self.db.get_connection() as conn:
            cursor = conn.execute("""
                SELECT * FROM conversations 
                WHERE conversation_id = ? AND device_id = ?
            """, (conversation_id, device_id))
            
            row = cursor.fetchone()
            if not row:
                return None
            
            return {
                "conversation_id": row["conversation_id"],
                "job_id": row["job_id"],
                "device_id": row["device_id"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"]
            }
    
    def get_or_create_conversation(
        self,
        job_id: str,
        device_id: str
    ) -> str:
        """
        Get existing conversation for job or create new one.
        
        Returns:
            conversation_id: The conversation ID
        """
        with self.db.get_connection() as conn:
            # Look for existing conversation
            cursor = conn.execute("""
                SELECT conversation_id FROM conversations 
                WHERE job_id = ? AND device_id = ?
                ORDER BY created_at DESC
                LIMIT 1
            """, (job_id, device_id))
            
            row = cursor.fetchone()
            if row:
                return row["conversation_id"]
            
            # Create new conversation
            return self.create_conversation(job_id, device_id)
    
    def add_message(
        self,
        conversation_id: str,
        role: MessageRole,
        content: str,
        device_id: str,
        generation_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Add message to conversation with device ownership check.
        
        Returns:
            message_id: The created message ID
        """
        message_id = str(uuid.uuid4())
        
        with self.db.transaction() as conn:
            # Verify conversation exists and belongs to device
            cursor = conn.execute("""
                SELECT conversation_id FROM conversations 
                WHERE conversation_id = ? AND device_id = ?
            """, (conversation_id, device_id))
            
            if not cursor.fetchone():
                raise ValueError(f"Conversation {conversation_id} not found or not owned by device {device_id}")
            
            # Insert message
            conn.execute("""
                INSERT INTO messages (
                    message_id, conversation_id, role, content, created_at, 
                    generation_id, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                message_id,
                conversation_id,
                role.value,
                content,
                datetime.utcnow(),
                generation_id,
                json.dumps(metadata) if metadata else None
            ))
            
            # Update conversation timestamp
            conn.execute("""
                UPDATE conversations 
                SET updated_at = ? 
                WHERE conversation_id = ?
            """, (datetime.utcnow(), conversation_id))
            
            logger.debug(f"Added {role.value} message {message_id} to conversation {conversation_id}")
            return message_id
    
    def get_conversation_messages(
        self,
        conversation_id: str,
        device_id: str,
        limit: Optional[int] = None,
        offset: int = 0
    ) -> List[ChatMessage]:
        """
        Get messages from conversation with device ownership check.
        
        Returns:
            List of ChatMessage objects
        """
        with self.db.get_connection() as conn:
            # Verify conversation ownership
            cursor = conn.execute("""
                SELECT conversation_id FROM conversations 
                WHERE conversation_id = ? AND device_id = ?
            """, (conversation_id, device_id))
            
            if not cursor.fetchone():
                raise ValueError(f"Conversation {conversation_id} not found or not owned by device {device_id}")
            
            # Get messages
            query = """
                SELECT * FROM messages 
                WHERE conversation_id = ?
                ORDER BY created_at ASC
            """
            params = [conversation_id]
            
            if limit:
                query += " LIMIT ? OFFSET ?"
                params.extend([limit, offset])
            
            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            
            messages = []
            for row in rows:
                message = ChatMessage(
                    id=row["message_id"],
                    role=MessageRole(row["role"]),
                    content=row["content"],
                    timestamp=datetime.fromisoformat(row["created_at"]),
                    context_comic=None,  # TODO: Add comic context support
                    attachments=[],  # TODO: Add attachment support
                    metadata=json.loads(row["metadata"]) if row["metadata"] else {}
                )
                messages.append(message)
            
            return messages
    
    def get_conversation_history(
        self,
        job_id: str,
        device_id: str,
        limit: Optional[int] = None
    ) -> List[ChatMessage]:
        """
        Get conversation history for a job with device ownership check.
        
        Returns:
            List of ChatMessage objects
        """
        with self.db.get_connection() as conn:
            # First verify job exists and belongs to device
            cursor = conn.execute("""
                SELECT id FROM jobs WHERE id = ? AND device_id = ?
            """, (job_id, device_id))
            
            if not cursor.fetchone():
                raise ValueError(f"Job {job_id} not found or not owned by device {device_id}")
            
            # Get conversation for job
            cursor = conn.execute("""
                SELECT conversation_id FROM conversations 
                WHERE job_id = ? AND device_id = ?
                ORDER BY created_at DESC
                LIMIT 1
            """, (job_id, device_id))
            
            row = cursor.fetchone()
            if not row:
                return []
            
            conversation_id = row["conversation_id"]
            return self.get_conversation_messages(conversation_id, device_id, limit)
    
    def start_generation(
        self,
        conversation_id: str,
        device_id: str,
        generation_id: Optional[str] = None
    ) -> str:
        """
        Start a new message generation (for streaming).
        
        Returns:
            generation_id: The generation ID for tracking
        """
        if not generation_id:
            generation_id = str(uuid.uuid4())
        
        # Verify conversation ownership
        conversation = self.get_conversation(conversation_id, device_id)
        if not conversation:
            raise ValueError(f"Conversation {conversation_id} not found or not owned by device {device_id}")
        
        logger.debug(f"Started generation {generation_id} for conversation {conversation_id}")
        return generation_id
    
    def append_generation_delta(
        self,
        conversation_id: str,
        generation_id: str,
        delta: str,
        device_id: str
    ) -> None:
        """
        Append delta to ongoing generation (for streaming).
        
        This updates the assistant message content incrementally.
        """
        with self.db.transaction() as conn:
            # Verify conversation ownership
            cursor = conn.execute("""
                SELECT conversation_id FROM conversations 
                WHERE conversation_id = ? AND device_id = ?
            """, (conversation_id, device_id))
            
            if not cursor.fetchone():
                raise ValueError(f"Conversation {conversation_id} not found or not owned by device {device_id}")
            
            # Find existing assistant message for this generation
            cursor = conn.execute("""
                SELECT message_id, content FROM messages 
                WHERE conversation_id = ? AND generation_id = ? AND role = 'assistant'
                ORDER BY created_at DESC
                LIMIT 1
            """, (conversation_id, generation_id))
            
            row = cursor.fetchone()
            if row:
                # Update existing message
                new_content = row["content"] + delta
                conn.execute("""
                    UPDATE messages 
                    SET content = ? 
                    WHERE message_id = ?
                """, (new_content, row["message_id"]))
            else:
                # Create new assistant message
                message_id = str(uuid.uuid4())
                conn.execute("""
                    INSERT INTO messages (
                        message_id, conversation_id, role, content, created_at, generation_id
                    ) VALUES (?, ?, 'assistant', ?, ?, ?)
                """, (message_id, conversation_id, delta, datetime.utcnow(), generation_id))
            
            logger.debug(f"Appended delta to generation {generation_id}: {len(delta)} chars")
    
    def complete_generation(
        self,
        conversation_id: str,
        generation_id: str,
        device_id: str,
        final_content: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Complete message generation and finalize content.
        
        Returns:
            message_id: The final message ID
        """
        with self.db.transaction() as conn:
            # Verify conversation ownership
            cursor = conn.execute("""
                SELECT conversation_id FROM conversations 
                WHERE conversation_id = ? AND device_id = ?
            """, (conversation_id, device_id))
            
            if not cursor.fetchone():
                raise ValueError(f"Conversation {conversation_id} not found or not owned by device {device_id}")
            
            # Find assistant message for this generation
            cursor = conn.execute("""
                SELECT message_id, content FROM messages 
                WHERE conversation_id = ? AND generation_id = ? AND role = 'assistant'
                ORDER BY created_at DESC
                LIMIT 1
            """, (conversation_id, generation_id))
            
            row = cursor.fetchone()
            if row:
                message_id = row["message_id"]
                
                # Update with final content if provided
                if final_content is not None:
                    conn.execute("""
                        UPDATE messages 
                        SET content = ?, metadata = ? 
                        WHERE message_id = ?
                    """, (final_content, json.dumps(metadata) if metadata else None, message_id))
                elif metadata:
                    # Just update metadata
                    conn.execute("""
                        UPDATE messages 
                        SET metadata = ? 
                        WHERE message_id = ?
                    """, (json.dumps(metadata), message_id))
                
                # Update conversation timestamp
                conn.execute("""
                    UPDATE conversations 
                    SET updated_at = ? 
                    WHERE conversation_id = ?
                """, (datetime.utcnow(), conversation_id))
                
                logger.info(f"Completed generation {generation_id}, message {message_id}")
                return message_id
            else:
                # No existing message, create final one
                if final_content:
                    return self.add_message(
                        conversation_id=conversation_id,
                        role=MessageRole.ASSISTANT,
                        content=final_content,
                        device_id=device_id,
                        generation_id=generation_id,
                        metadata=metadata
                    )
                else:
                    raise ValueError(f"No message found for generation {generation_id}")
    
    def delete_conversation(
        self,
        conversation_id: str,
        device_id: str
    ) -> bool:
        """
        Delete conversation and all its messages with device ownership check.
        
        Returns:
            True if deleted, False if not found/not owned
        """
        with self.db.transaction() as conn:
            # Verify conversation ownership
            cursor = conn.execute("""
                SELECT conversation_id FROM conversations 
                WHERE conversation_id = ? AND device_id = ?
            """, (conversation_id, device_id))
            
            if not cursor.fetchone():
                return False
            
            # Delete conversation (messages will be deleted by CASCADE)
            conn.execute("""
                DELETE FROM conversations 
                WHERE conversation_id = ?
            """, (conversation_id,))
            
            logger.info(f"Deleted conversation {conversation_id}")
            return True
    
    def get_job_context(
        self,
        job_id: str,
        device_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get job context for chat (analysis results, comic data, etc.).
        
        This ensures context isolation - only data from the specific job.
        """
        with self.db.get_connection() as conn:
            # Verify job ownership
            cursor = conn.execute("""
                SELECT * FROM jobs 
                WHERE id = ? AND device_id = ?
            """, (job_id, device_id))
            
            job_row = cursor.fetchone()
            if not job_row:
                return None
            
            # Get job data
            job_context = {
                "job_id": job_row["id"],
                "status": job_row["status"],
                "progress": job_row["progress"],
                "comic_folders": json.loads(job_row["comic_folders"]) if job_row["comic_folders"] else [],
                "processing_options": json.loads(job_row["processing_options"]) if job_row["processing_options"] else {},
                "results": json.loads(job_row["results"]) if job_row["results"] else None
            }
            
            # Get comic folders data
            cursor = conn.execute("""
                SELECT * FROM comic_folders 
                WHERE job_id = ?
            """, (job_id,))
            
            folders = []
            for folder_row in cursor.fetchall():
                folder_data = {
                    "id": folder_row["id"],
                    "name": folder_row["name"],
                    "path": folder_row["path"],
                    "image_count": folder_row["image_count"],
                    "total_size_bytes": folder_row["total_size_bytes"],
                    "metadata": json.loads(folder_row["metadata"]) if folder_row["metadata"] else {},
                    "analysis_result": json.loads(folder_row["analysis_result"]) if folder_row["analysis_result"] else None
                }
                folders.append(folder_data)
            
            job_context["folders"] = folders
            
            return job_context
    
    def cleanup_old_conversations(self, days_old: int = 30) -> int:
        """Clean up old conversations and messages."""
        with self.db.transaction() as conn:
            cutoff_date = datetime.utcnow() - timedelta(days=days_old)
            
            # Get conversation IDs to delete
            cursor = conn.execute("""
                SELECT conversation_id FROM conversations 
                WHERE updated_at < ?
            """, (cutoff_date,))
            
            conversation_ids = [row['conversation_id'] for row in cursor.fetchall()]
            
            if not conversation_ids:
                return 0
            
            # Delete conversations (cascading deletes will handle messages)
            placeholders = ','.join('?' * len(conversation_ids))
            conn.execute(f"DELETE FROM conversations WHERE conversation_id IN ({placeholders})", conversation_ids)
            
            deleted_count = conn.total_changes
            logger.info(f"Cleaned up {deleted_count} old conversations")
            return deleted_count


# Global repository instance
_chat_repository: Optional[ChatRepository] = None


def get_chat_repository() -> ChatRepository:
    """Get global chat repository instance."""
    global _chat_repository
    if _chat_repository is None:
        _chat_repository = ChatRepository()
    return _chat_repository