from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://trti:trti@localhost:5433/trti"

    ipfs_api_url: str = "http://localhost:5001"
    ipfs_gateway_url: str = "http://localhost:8080"

    # Teammate A — Hyperledger
    chain_api_base: str = "http://localhost:9001"
    chain_api_token: str = "dev-token"

    # Teammate B — OCR / document verification
    verification_api_base: str = "http://localhost:9002"
    verification_api_token: str = "dev-token"

    upload_dir: Path = Path("../data/uploads")
    frontend_origin: str = "http://localhost:5173"

    # --- Officer sign-in -----------------------------------------------------
    # Demo account. One officer, no roles. Real deployments replace this with
    # the department's directory / e-auth — see README.
    officer_email: str = "officer@officer.com"
    officer_password: str = "Virtual%09"
    officer_name: str = "R. S. Deshmukh"
    officer_designation: str = "Research Officer, Scrutiny Committee"
    officer_id: str = "officer:SCC-PUNE-014"

    session_secret: str = "change-me-in-any-real-deployment"
    session_ttl_hours: int = 12

    @property
    def resolved_upload_dir(self) -> Path:
        d = self.upload_dir if self.upload_dir.is_absolute() else Path.cwd() / self.upload_dir
        d.mkdir(parents=True, exist_ok=True)
        return d.resolve()


settings = Settings()
