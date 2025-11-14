"""
Centralized API Logger for capturing all API interactions across providers
Allows the chatbot to receive detailed logs of every API call made during analysis
"""

import logging
import json
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime, timezone
import threading

class APICallLog:
    """Single API call log entry"""
    
    def __init__(self, provider: str, endpoint: str, method: str = "GET",
                 params: Optional[Dict] = None, headers: Optional[Dict] = None,
                 response_status: Optional[int] = None, response_data: Optional[Any] = None,
                 error: Optional[str] = None, duration_ms: Optional[float] = None):
        self.timestamp = datetime.now(timezone.utc).isoformat()
        self.provider = provider
        self.endpoint = endpoint
        self.method = method
        self.params = params or {}
        self.headers = self._mask_sensitive_headers(headers or {})
        self.response_status = response_status
        self.response_data = response_data
        self.error = error
        self.duration_ms = duration_ms

    def _mask_sensitive_headers(self, headers: Dict) -> Dict:
        """Mask sensitive information in headers"""
        masked = headers.copy()
        for key in ['Authorization', 'X-API-Key', 'api-key']:
            if key in masked:
                value = masked[key]
                if isinstance(value, str) and len(value) > 8:
                    masked[key] = f"{value[:8]}...{value[-4:]}"
        return masked

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging"""
        return {
            'timestamp': self.timestamp,
            'provider': self.provider,
            'endpoint': self.endpoint,
            'method': self.method,
            'params': self.params,
            'headers': self.headers,
            'response_status': self.response_status,
            'response_size': len(str(self.response_data)) if self.response_data else 0,
            'response_preview': str(self.response_data)[:200] + "..." if self.response_data and len(str(self.response_data)) > 200 else str(self.response_data),
            'error': self.error,
            'duration_ms': self.duration_ms
        }

class GlobalAPILogger:
    """
    Thread-safe global API logger that can be used by all providers
    Supports callback registration for real-time log forwarding
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
            
        self.api_calls: List[APICallLog] = []
        self.callbacks: List[Callable[[APICallLog], None]] = []
        self.logger = logging.getLogger('urisk.api_logger')
        self._initialized = True
    
    def log_api_call(self, provider: str, endpoint: str, method: str = "GET",
                    params: Optional[Dict] = None, headers: Optional[Dict] = None,
                    response_status: Optional[int] = None, response_data: Optional[Any] = None,
                    error: Optional[str] = None, duration_ms: Optional[float] = None):
        """Log an API call with all details"""
        
        api_call = APICallLog(
            provider=provider,
            endpoint=endpoint,
            method=method,
            params=params,
            headers=headers,
            response_status=response_status,
            response_data=response_data,
            error=error,
            duration_ms=duration_ms
        )
        
        # Store in memory
        with self._lock:
            self.api_calls.append(api_call)
            
            # Limit memory usage - keep only last 100 calls
            if len(self.api_calls) > 100:
                self.api_calls = self.api_calls[-100:]
        
        # Log to standard logger
        log_data = api_call.to_dict()
        if error:
            self.logger.error(f"API Call Failed: {provider} {method} {endpoint} - {error}")
        else:
            self.logger.info(f"API Call: {provider} {method} {endpoint} - Status {response_status}")
        
        # Notify callbacks (for real-time forwarding to chatbot)
        for callback in self.callbacks:
            try:
                callback(api_call)
            except Exception as e:
                self.logger.warning(f"Callback failed: {e}")
    
    def register_callback(self, callback: Callable[[APICallLog], None]):
        """Register a callback to receive real-time API logs"""
        self.callbacks.append(callback)
    
    def unregister_callback(self, callback: Callable[[APICallLog], None]):
        """Unregister a callback"""
        if callback in self.callbacks:
            self.callbacks.remove(callback)
    
    def get_recent_calls(self, limit: int = 50) -> List[APICallLog]:
        """Get recent API calls"""
        with self._lock:
            return self.api_calls[-limit:] if self.api_calls else []
    
    def clear_logs(self):
        """Clear all stored API logs"""
        with self._lock:
            self.api_calls.clear()
    
    def get_session_stats(self) -> Dict[str, Any]:
        """Get statistics for current session"""
        with self._lock:
            if not self.api_calls:
                return {"total_calls": 0}
            
            providers = {}
            total_duration = 0
            successful_calls = 0
            failed_calls = 0
            
            for call in self.api_calls:
                # Provider stats
                if call.provider not in providers:
                    providers[call.provider] = {"calls": 0, "errors": 0}
                providers[call.provider]["calls"] += 1
                
                if call.error:
                    providers[call.provider]["errors"] += 1
                    failed_calls += 1
                else:
                    successful_calls += 1
                
                if call.duration_ms:
                    total_duration += call.duration_ms
            
            return {
                "total_calls": len(self.api_calls),
                "successful_calls": successful_calls,
                "failed_calls": failed_calls,
                "average_duration_ms": total_duration / len(self.api_calls) if self.api_calls else 0,
                "providers": providers
            }

# Global singleton instance
api_logger = GlobalAPILogger()
