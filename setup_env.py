"""Create private, per-installation settings without changing an existing .env."""
from pathlib import Path
import secrets
import tempfile

ROOT = Path(__file__).resolve().parent


def configure(root: Path = ROOT) -> bool:
    target = root / ".env"
    if target.exists() or target.is_symlink():
        return False
    lines = [
        "POSTGRES_USER=husky",
        f"POSTGRES_PASSWORD={secrets.token_urlsafe(32)}",
        "POSTGRES_DB=huskydb",
        "POSTGRES_PORT=5432",
        "ADMINER_PORT=8080",
        f"HUSKY_APP_TOKEN={secrets.token_urlsafe(32)}",
        "HUSKY_ADMIN_EMPLOYEE_ID=0000ABCD",
        f"HUSKY_ADMIN_PASSWORD=Aa1-{secrets.token_urlsafe(24)}",
        "HUSKY_ADMIN_NAME=Administrador",

    ]
    # A private temporary file and an atomic link prevent overwrites, even
    # if two instances run configure at the same time.
    with tempfile.NamedTemporaryFile(mode="w", dir=root, delete=False) as tmp:
        staged = Path(tmp.name)
        try:
            tmp.write("\n".join(lines) + "\n")
            tmp.close()
            target.hardlink_to(staged)
        except FileExistsError:
            return False
        finally:
            staged.unlink()
    return True


if __name__ == "__main__":
    if configure():
        print("Configuración local creada en .env; no la subas a Git ni la compartas en público.")
    else:
        print("Ya existe .env. Se conservó sin cambios.")
