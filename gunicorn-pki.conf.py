# Private single-worker staging. Never bind publicly without a TLS access gateway.
bind = "127.0.0.1:8765"
workers = 1
worker_class = "sync"
threads = 1
timeout = 120
graceful_timeout = 30
limit_request_line = 4094
limit_request_fields = 50
limit_request_field_size = 8190
accesslog = None
