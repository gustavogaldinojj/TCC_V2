"""
Configuração central da aplicação.

Todas as variáveis sensíveis vêm de variáveis de ambiente (.env).
Nunca coloque credenciais reais neste arquivo.
"""
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str

    NASA_FIRMS_MAP_KEY: str | None = None
    OPEN_METEO_FLOOD_API_KEY: str | None = None
    GFW_API_KEY: str | None = None
    GFW_ORIGIN_HEADER: str = "http://localhost"

    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-3.8-flash"

    CORS_ORIGINS: str = "http://localhost:5173"
    FRONTEND_URL: str = "http://localhost:5173"

    COLETA_INTERVALO_QUEIMADAS_MIN: int = 60
    COLETA_INTERVALO_HIDROLOGIA_MIN: int = 180
    COLETA_INTERVALO_DESMATAMENTO_MIN: int = 360

    # Sem valor padrão de propósito: um token previsível protegendo
    # endpoints administrativos é pior do que a aplicação falhar ao subir
    # sem configurá-lo.
    API_ADMIN_TOKEN: str

    # ---------- Contas de usuário (alertas por responsabilidade) ----------
    # Sem valor padrão, mesmo princípio do API_ADMIN_TOKEN acima — uma
    # chave JWT previsível é pior do que a aplicação falhar ao subir.
    JWT_SECRET_KEY: str
    JWT_EXPIRA_MINUTOS: int = 1440
    # E-mail promovido a admin automaticamente no startup, assim que essa
    # conta existir — único jeito de nascer o primeiro admin, já que o
    # cadastro é aberto e não há fluxo de "promover a si mesmo".
    ADMIN_EMAIL_INICIAL: str | None = None

    # ---------- E-mail de alertas (API HTTP, não SMTP) ----------
    RESEND_API_KEY: str | None = None
    EMAIL_REMETENTE: str = "alertas@ecosmart.local"
    COLETA_INTERVALO_ALERTAS_MIN: int = 60

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    def integration_status(self, key: str | None) -> str:
        """Retorna o status legível de uma integração conforme a chave configurada."""
        return "configurada" if key else "nao_configurada"


settings = Settings()
