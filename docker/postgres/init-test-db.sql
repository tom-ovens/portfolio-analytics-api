SELECT 'CREATE DATABASE portfolio_test_db'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'portfolio_test_db')\gexec
