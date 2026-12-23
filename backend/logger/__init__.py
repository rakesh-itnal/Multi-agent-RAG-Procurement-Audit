# logger/__init__.py
from .custom_logger import CustomLogger

# Create a single shared logger instance
_LOGGER_INSTANCE = CustomLogger()
GLOBAL_LOGGER = _LOGGER_INSTANCE.get_logger("MARPA_AI_Backend")