"""
Shared state that persists across Streamlit reruns
"""
from collections import deque

# This queue persists because the module is only imported once
tick_queue = deque(maxlen=10000)