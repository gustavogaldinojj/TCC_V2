from unittest.mock import MagicMock

import pytest

from app.api.v1 import auth
from app.schemas.schemas import UsuarioRegistrarIn


@pytest.fixture
def db():
    db = MagicMock()
    db.query.return_value.filter_by.return_value.first.return_value = None  # e-mail ainda livre
    return db


def _registrar(db, email):
    auth.registrar(UsuarioRegistrarIn(nome="Teste", email=email, senha="senha123"), db=db)
    return db.add.call_args.args[0]


def test_cadastro_com_admin_email_inicial_ja_nasce_admin(db, monkeypatch):
    monkeypatch.setattr(auth.settings, "ADMIN_EMAIL_INICIAL", "Admin@Exemplo.com")
    assert _registrar(db, "admin@exemplo.com").is_admin is True


def test_cadastro_comum_nao_vira_admin(db, monkeypatch):
    monkeypatch.setattr(auth.settings, "ADMIN_EMAIL_INICIAL", "admin@exemplo.com")
    assert _registrar(db, "outra@exemplo.com").is_admin is False


def test_sem_admin_email_inicial_ninguem_vira_admin(db, monkeypatch):
    monkeypatch.setattr(auth.settings, "ADMIN_EMAIL_INICIAL", None)
    assert _registrar(db, "admin@exemplo.com").is_admin is False
