VALID_ENVIRONMENT = {
    'JWT_SIGNING_KEY': 'test-signing-key-with-at-least-32-characters',
    'JWT_ACCESS_TOKEN_TTL_SECONDS': '120',
    'POSTGRES_HOST': 'postgres',
    'POSTGRES_DB': 'bemfarma_settings_test',
    'POSTGRES_USER': 'bemfarma',
    'POSTGRES_PASSWORD': 'not-a-real-password',
    'REDIS_URL': 'redis://redis:6379/0',
    'REDIS_CACHE_URL': 'redis://redis:6379/1',
    'KAFKA_BOOTSTRAP_SERVERS': 'kafka:9092',
    'LOG_LEVEL': 'info',
    'TRANSITIONS_BACKEND': 'python',
}
