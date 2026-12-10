# Portfolio Analytics API

API FastAPI pour créer des portefeuilles de positions Polymarket et les backtester
(rendement total, rendement annualisé, volatilité, ratio de Sharpe, drawdown maximal).

## Stack

- FastAPI
- PostgreSQL 16
- SQLAlchemy et Alembic
- Docker Compose
- pytest et httpx

## Démarrage

```powershell
docker compose up -d
```

- Swagger : http://localhost:8000/docs
- Front : http://localhost:8501
- Logs de l'API : `docker compose logs api --tail=200`
- Redémarrer l'API : `docker compose restart api`
- Reconstruire après un changement de dépendances : `docker compose up -d --build`

Le backtest appelle Polymarket. Si tu obtiens un `502 Bad Gateway`, vérifie ta connexion
réseau (VPN si nécessaire).



## Migrations

```powershell
alembic upgrade head
```

## Tests

Les tests utilisent une base dédiée, `portfolio_test_db`, configurée dans `.env.test`
(non versionné). Les tables sont vidées avant chaque test.

```powershell
pytest -v
```

Le test de backtest appelle le vrai Polymarket : le VPN doit être actif.

### Configuration de la base de test

1. Créer la base :
   `docker compose exec db sh -c 'createdb -U "$POSTGRES_USER" portfolio_test_db'`
2. Créer `.env.test` avec une `DATABASE_URL` pointant vers `portfolio_test_db`.
3. Appliquer les migrations