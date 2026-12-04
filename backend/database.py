from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_days: int = 7
    jwt_refresh_token_expire_days: int = 30

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    frontend_url: str = "http://localhost:5173"

    cpf_hash_secret: str
    # Chave Fernet para guardar o CPF criptografado (reverificação periódica do vínculo).
    cpf_encryption_key: str
    portal_transparencia_token: str | None = None

    # Cookies de sessão (HttpOnly). Secure é aceito em http://localhost pelos navegadores.
    cookie_secure: bool = True

    # Documentação automática (/docs, /redoc, /openapi.json) — desligada em produção.
    enable_docs: bool = False

    # "producao" ou "homolog". Em homologação, o script de dados fictícios só roda com "homolog".
    ambiente: str = "producao"
    # Lista de e-mails separados por vírgula. Se preenchida, só esses endereços recebem e-mail
    # (os outros envios só vão para o log). Usada na homologação para não escrever a pessoas reais.
    email_permitidos: str | None = None

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
