#!/usr/bin/env python3
"""
Quick test to show log file creation location
"""

import os
from datetime import datetime
import uuid

def show_log_location():
    session_id = str(uuid.uuid4())[:8]
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    log_file = f"urisk_session_{session_id}_{timestamp}.log"
    log_path = os.path.join(os.getcwd(), log_file)
    
    print("📁 uRISK ChatBot Log File Location:")
    print("=" * 50)
    print(f"Current Directory: {os.getcwd()}")
    print(f"Log File Name: {log_file}")
    print(f"Full Log Path: {log_path}")
    print()
    print("💡 When you run the ChatBot, the log file will be created here!")
    print(f"   You can monitor it in real-time with: tail -f {log_file}")

if __name__ == "__main__":
    show_log_location()
