"""Stable backend instance ID management."""

import os
import uuid
import threading
from pathlib import Path
from typing import Optional

# Thread-safe lock for instance ID operations
_instance_id_lock = threading.Lock()
_cached_instance_id: Optional[str] = None

# Default instance ID file location
DEFAULT_INSTANCE_ID_FILE = Path("temp") / "backend_instance_id.txt"


def get_or_create_instance_id(instance_file: Optional[Path] = None) -> str:
    """
    Get or create a stable backend instance ID.
    
    The instance ID is a UUID that persists across backend restarts.
    It's used to identify this specific backend instance for provenance tracking.
    
    Args:
        instance_file: Optional custom path for instance ID file
        
    Returns:
        str: Stable UUID string for this backend instance
        
    Thread-safe: Yes, uses threading.Lock for concurrent access protection
    """
    global _cached_instance_id
    
    if instance_file is None:
        instance_file = DEFAULT_INSTANCE_ID_FILE
    
    with _instance_id_lock:
        # Return cached value if available
        if _cached_instance_id is not None:
            return _cached_instance_id
        
        # Ensure directory exists
        instance_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Try to read existing instance ID
        if instance_file.exists():
            try:
                with open(instance_file, 'r', encoding='utf-8') as f:
                    instance_id = f.read().strip()
                    
                # Validate UUID format
                uuid.UUID(instance_id)  # Raises ValueError if invalid
                _cached_instance_id = instance_id
                return instance_id
                
            except (IOError, ValueError, OSError) as e:
                # File corrupted or invalid UUID, will create new one
                print(f"Warning: Could not read instance ID from {instance_file}: {e}")
        
        # Generate new instance ID
        new_instance_id = str(uuid.uuid4())
        
        try:
            # Write to file atomically
            temp_file = instance_file.with_suffix('.tmp')
            with open(temp_file, 'w', encoding='utf-8') as f:
                f.write(new_instance_id)
                f.flush()
                # Skip fsync on Windows as it can hang
                if os.name != 'nt':
                    os.fsync(f.fileno())  # Force write to disk
            
            # Atomic rename
            temp_file.replace(instance_file)
            
            _cached_instance_id = new_instance_id
            return new_instance_id
            
        except (IOError, OSError) as e:
            # Fallback: return generated UUID even if we can't persist it
            print(f"Warning: Could not persist instance ID to {instance_file}: {e}")
            _cached_instance_id = new_instance_id
            return new_instance_id


def reset_instance_id(instance_file: Optional[Path] = None) -> str:
    """
    Reset the instance ID by generating a new one.
    
    This is primarily for testing purposes.
    
    Args:
        instance_file: Optional custom path for instance ID file
        
    Returns:
        str: New UUID string for this backend instance
    """
    global _cached_instance_id
    
    if instance_file is None:
        instance_file = DEFAULT_INSTANCE_ID_FILE
    
    # Clear cached value
    _cached_instance_id = None
    
    # Remove existing file if it exists
    if instance_file.exists():
        try:
            instance_file.unlink()
        except OSError:
            pass  # Ignore errors when removing file
    
    # Generate new instance ID directly without calling get_or_create_instance_id
    # to avoid potential lock issues
    new_instance_id = str(uuid.uuid4())
    
    # Ensure directory exists
    instance_file.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        # Simple write without atomic operations for testing
        with open(instance_file, 'w', encoding='utf-8') as f:
            f.write(new_instance_id)
            f.flush()
        
        _cached_instance_id = new_instance_id
        return new_instance_id
        
    except (IOError, OSError) as e:
        # Fallback: return generated UUID even if we can't persist it
        print(f"Warning: Could not persist instance ID to {instance_file}: {e}")
        _cached_instance_id = new_instance_id
        return new_instance_id