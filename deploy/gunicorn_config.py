# Gunicorn configuration for production (memory-optimized)
import os

bind = os.getenv('GUNICORN_BIND', '127.0.0.1:5004')
backlog = 128

# 1 worker with gthread threads fits small single-core VMs cleanly.
workers = int(os.getenv('GUNICORN_WORKERS', '1'))
worker_class = 'gthread'
threads = int(os.getenv('GUNICORN_THREADS', '4'))
max_requests = 1000
max_requests_jitter = 50
timeout = 120

preload_app = True

accesslog = '-'
errorlog = '-'
loglevel = 'info'
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

proc_name = os.getenv('GUNICORN_PROC_NAME', 'alpha')

daemon = False
pidfile = os.getenv('GUNICORN_PIDFILE', '/tmp/alpha-gunicorn.pid')
umask = 0
user = None
group = None
tmp_upload_dir = None
