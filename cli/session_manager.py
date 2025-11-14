"""
Session Manager for uRISK CLI
Manages user sessions, context, and state across interactive sessions
Uses checkpoint system to maintain conversation continuity inspired by LangGraph
"""

import json
import os
import time
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict
from pathlib import Path
import uuid

@dataclass
class SessionContext:
    """Session context tracking user preferences and history"""
    session_id: str
    user_preferences: Dict[str, Any]
    query_history: List[Dict[str, Any]]
    active_symbols: List[str]
    active_mode: Optional[str]
    start_time: datetime
    last_activity: datetime
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'session_id': self.session_id,
            'user_preferences': self.user_preferences,
            'query_history': self.query_history,
            'active_symbols': self.active_symbols,
            'active_mode': self.active_mode,
            'start_time': self.start_time.isoformat(),
            'last_activity': self.last_activity.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SessionContext':
        return cls(
            session_id=data['session_id'],
            user_preferences=data['user_preferences'],
            query_history=data['query_history'],
            active_symbols=data['active_symbols'],
            active_mode=data['active_mode'],
            start_time=datetime.fromisoformat(data['start_time']),
            last_activity=datetime.fromisoformat(data['last_activity'])
        )

@dataclass
class ConversationCheckpoint:
    """Checkpoint for conversation state - inspired by LangGraph checkpoints"""
    checkpoint_id: str
    thread_id: str
    step: int
    timestamp: datetime
    state: Dict[str, Any]
    metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'checkpoint_id': self.checkpoint_id,
            'thread_id': self.thread_id,
            'step': self.step,
            'timestamp': self.timestamp.isoformat(),
            'state': self.state,
            'metadata': self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConversationCheckpoint':
        return cls(
            checkpoint_id=data['checkpoint_id'],
            thread_id=data['thread_id'],
            step=data['step'],
            timestamp=datetime.fromisoformat(data['timestamp']),
            state=data['state'],
            metadata=data['metadata']
        )

class SessionManager:
    """Manages CLI sessions with persistence and context tracking"""
    
    def __init__(self, session_dir: Optional[str] = None):
        """Initialize session manager
        
        Args:
            session_dir: Directory to store session files
        """
        self.session_dir = Path(session_dir or os.path.expanduser("~/.urisk/sessions"))
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.current_session: Optional[SessionContext] = None
        self.session_file: Optional[Path] = None
        
    def create_new_session(self, user_preferences: Optional[Dict[str, Any]] = None) -> SessionContext:
        """Create a new session with unique ID
        
        Args:
            user_preferences: Initial user preferences
            
        Returns:
            New session context
        """
        session_id = str(uuid.uuid4())[:8]
        now = datetime.now()
        
        self.current_session = SessionContext(
            session_id=session_id,
            user_preferences=user_preferences or self._get_default_preferences(),
            query_history=[],
            active_symbols=[],
            active_mode=None,
            start_time=now,
            last_activity=now
        )
        
        self.session_file = self.session_dir / f"session_{session_id}.json"
        self._save_session()
        
        return self.current_session
    
    def load_session(self, session_id: str) -> Optional[SessionContext]:
        """Load existing session by ID
        
        Args:
            session_id: Session ID to load
            
        Returns:
            Loaded session context or None if not found
        """
        session_file = self.session_dir / f"session_{session_id}.json"
        
        if not session_file.exists():
            return None
            
        try:
            with open(session_file, 'r') as f:
                data = json.load(f)
            
            self.current_session = SessionContext.from_dict(data)
            self.session_file = session_file
            self._update_last_activity()
            
            return self.current_session
            
        except (json.JSONDecodeError, KeyError) as e:
            print(f"Error loading session {session_id}: {e}")
            return None
    
    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all available sessions with metadata
        
        Returns:
            List of session metadata
        """
        sessions = []
        
        for session_file in self.session_dir.glob("session_*.json"):
            try:
                with open(session_file, 'r') as f:
                    data = json.load(f)
                
                sessions.append({
                    'session_id': data['session_id'],
                    'start_time': data['start_time'],
                    'last_activity': data['last_activity'],
                    'query_count': len(data['query_history']),
                    'active_symbols': data['active_symbols'],
                    'mode': data['active_mode']
                })
                
            except (json.JSONDecodeError, KeyError):
                continue
        
        # Sort by last activity, newest first
        sessions.sort(key=lambda x: x['last_activity'], reverse=True)
        return sessions
    
    def add_query_to_history(self, query: str, result: Dict[str, Any], mode: Optional[str] = None):
        """Add query and result to session history
        
        Args:
            query: User query
            result: Agent response
            mode: Analysis mode used
        """
        if not self.current_session:
            return
        
        self.current_session.query_history.append({
            'timestamp': datetime.now().isoformat(),
            'query': query,
            'mode': mode,
            'result_summary': self._summarize_result(result),
            'symbols_mentioned': self._extract_symbols(query)
        })
        
        # Update active mode if provided
        if mode:
            self.current_session.active_mode = mode
        
        # Update active symbols
        new_symbols = self._extract_symbols(query)
        for symbol in new_symbols:
            if symbol not in self.current_session.active_symbols:
                self.current_session.active_symbols.append(symbol)
        
        self._update_last_activity()
        self._save_session()
    
    def update_preferences(self, preferences: Dict[str, Any]):
        """Update user preferences for current session
        
        Args:
            preferences: New preferences to merge
        """
        if not self.current_session:
            return
        
        self.current_session.user_preferences.update(preferences)
        self._update_last_activity()
        self._save_session()
    
    def get_context_for_query(self, query: str) -> Dict[str, Any]:
        """Get relevant context for new query based on session history
        
        Args:
            query: New query to analyze
            
        Returns:
            Relevant context from session
        """
        if not self.current_session:
            return {}
        
        context = {
            'session_id': self.current_session.session_id,
            'user_preferences': self.current_session.user_preferences,
            'active_symbols': self.current_session.active_symbols,
            'active_mode': self.current_session.active_mode,
            'recent_queries': self.current_session.query_history[-5:],  # Last 5 queries
            'mentioned_symbols': self._extract_symbols(query)
        }
        
        return context
    
    def cleanup_old_sessions(self, days_old: int = 30):
        """Clean up old session files
        
        Args:
            days_old: Delete sessions older than this many days
        """
        cutoff_time = datetime.now() - timedelta(days=days_old)
        
        for session_file in self.session_dir.glob("session_*.json"):
            try:
                with open(session_file, 'r') as f:
                    data = json.load(f)
                
                last_activity = datetime.fromisoformat(data['last_activity'])
                if last_activity < cutoff_time:
                    session_file.unlink()
                    
            except (json.JSONDecodeError, KeyError, OSError):
                continue
    
    def _get_default_preferences(self) -> Dict[str, Any]:
        """Get default user preferences"""
        return {
            'output_format': 'rich',  # 'rich', 'json', 'plain'
            'auto_refresh': False,
            'streaming_mode': False,
            'default_symbols': ['SPY', 'QQQ'],
            'risk_tolerance': 'moderate',
            'preferred_timeframes': ['1d', '5d', '1mo'],
            'show_technical_details': False,
            'max_results': 10
        }
    
    def _summarize_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Create summary of agent result for history
        
        Args:
            result: Full agent result
            
        Returns:
            Summarized result
        """
        summary = {
            'agent_type': result.get('agent_type', 'unknown'),
            'confidence': result.get('confidence', 0.0),
            'key_finding': result.get('summary', '')[:100] + '...' if result.get('summary') else '',
            'symbols_analyzed': result.get('symbols', []),
            'timestamp': result.get('timestamp')
        }
        
        return summary
    
    def _extract_symbols(self, text: str) -> List[str]:
        """Extract stock symbols from text
        
        Args:
            text: Text to analyze
            
        Returns:
            List of symbols found
        """
        import re
        
        # Simple regex for stock symbols (3-5 uppercase letters)
        symbols = re.findall(r'\b[A-Z]{3,5}\b', text.upper())
        
        # Filter common false positives
        common_words = {'THE', 'AND', 'FOR', 'ARE', 'BUT', 'NOT', 'YOU', 'ALL', 'CAN', 'HAD', 'HER', 'WAS', 'ONE', 'OUR', 'OUT', 'DAY', 'HAD', 'HAS', 'HIS', 'HOW', 'MAN', 'NEW', 'NOW', 'OLD', 'SEE', 'TWO', 'WHO', 'BOY', 'DID', 'ITS', 'LET', 'PUT', 'SAY', 'SHE', 'TOO', 'USE', 'USD', 'EUR', 'GBP', 'JPY', 'CAD', 'AUD', 'CHF'}
        
        return [s for s in symbols if s not in common_words and len(s) <= 5]
    
    def _update_last_activity(self):
        """Update last activity timestamp"""
        if self.current_session:
            self.current_session.last_activity = datetime.now()
    
    def _save_session(self):
        """Save current session to file"""
        if self.current_session and self.session_file:
            try:
                with open(self.session_file, 'w') as f:
                    json.dump(self.current_session.to_dict(), f, indent=2)
            except OSError as e:
                print(f"Error saving session: {e}")

class ConversationCheckpointSaver:
    """Checkpoint saver for conversation state management"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize SQLite database for checkpoints"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS conversation_checkpoints (
                    checkpoint_id TEXT PRIMARY KEY,
                    thread_id TEXT NOT NULL,
                    step INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    state TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_thread_id_step 
                ON conversation_checkpoints(thread_id, step)
            """)
    
    def save_checkpoint(self, checkpoint: ConversationCheckpoint):
        """Save a checkpoint to database"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO conversation_checkpoints 
                (checkpoint_id, thread_id, step, timestamp, state, metadata)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                checkpoint.checkpoint_id,
                checkpoint.thread_id,
                checkpoint.step,
                checkpoint.timestamp.isoformat(),
                json.dumps(checkpoint.state),
                json.dumps(checkpoint.metadata)
            ))
    
    def get_checkpoint(self, thread_id: str, step: Optional[int] = None) -> Optional[ConversationCheckpoint]:
        """Get latest checkpoint or specific step for a thread"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            
            if step is not None:
                cursor = conn.execute("""
                    SELECT * FROM conversation_checkpoints 
                    WHERE thread_id = ? AND step = ?
                    ORDER BY timestamp DESC LIMIT 1
                """, (thread_id, step))
            else:
                cursor = conn.execute("""
                    SELECT * FROM conversation_checkpoints 
                    WHERE thread_id = ? 
                    ORDER BY step DESC LIMIT 1
                """, (thread_id,))
            
            row = cursor.fetchone()
            if not row:
                return None
            
            return ConversationCheckpoint(
                checkpoint_id=row['checkpoint_id'],
                thread_id=row['thread_id'],
                step=row['step'],
                timestamp=datetime.fromisoformat(row['timestamp']),
                state=json.loads(row['state']),
                metadata=json.loads(row['metadata'])
            )
    
    def list_checkpoints(self, thread_id: str, limit: int = 10) -> List[ConversationCheckpoint]:
        """List recent checkpoints for a thread"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            
            cursor = conn.execute("""
                SELECT * FROM conversation_checkpoints 
                WHERE thread_id = ? 
                ORDER BY step DESC LIMIT ?
            """, (thread_id, limit))
            
            checkpoints = []
            for row in cursor.fetchall():
                checkpoints.append(ConversationCheckpoint(
                    checkpoint_id=row['checkpoint_id'],
                    thread_id=row['thread_id'],
                    step=row['step'],
                    timestamp=datetime.fromisoformat(row['timestamp']),
                    state=json.loads(row['state']),
                    metadata=json.loads(row['metadata'])
                ))
            
            return checkpoints
