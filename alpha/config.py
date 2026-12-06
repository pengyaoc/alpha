import os
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent

DATABASE_PATH = Path(os.environ.get('ALPHA_DB') or BASE_DIR / 'data' / 'alpha.db')

# Loopback by default for local dev.
HOST = os.environ.get('ALPHA_HOST', '127.0.0.1')
PORT = int(os.environ.get('PORT', '5004'))


def media_dir_for(db_path):
    """Keep a custom DB's media beside that DB unless explicitly overridden."""
    path = Path(db_path)
    return Path(os.environ.get('ALPHA_MEDIA_DIR') or path.with_name(path.stem + '-media'))
