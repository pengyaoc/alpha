import os
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent

DATABASE_PATH = Path(os.environ.get('ALPHA_DB') or BASE_DIR / 'data' / 'alpha.db')

# Loopback by default for local dev.
HOST = os.environ.get('ALPHA_HOST', '127.0.0.1')
PORT = int(os.environ.get('PORT', '5004'))


def default_media_dir(db_path) -> Path:
    """Media lives beside its database: data/alpha.db -> data/alpha-media/."""
    path = Path(db_path)
    return path.with_name(path.stem + '-media')


def media_dir_for(db_path) -> Path:
    """Media directory for a database, unless ALPHA_MEDIA_DIR overrides it."""
    return Path(os.environ.get('ALPHA_MEDIA_DIR') or default_media_dir(db_path))
