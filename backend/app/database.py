import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# En Docker la URL llega desde docker-compose.yml. Fuera de Docker (pruebas), se arma con la
# contraseña de MYSQL_PASSWORD del .env apuntando al MySQL publicado en el puerto 3307.
DATABASE_URL = os.getenv("DATABASE_URL") or (
    f"mysql+pymysql://agente:{os.getenv('MYSQL_PASSWORD', '')}@localhost:3307/agente_ventas?charset=utf8mb4"
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=3600)
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
