"""Pruebas unitarias de mensajes seguros para errores de autenticación."""

from ui.auth import _mensaje_error_auth


def test_invalid_credentials_use_specific_message():
    assert _mensaje_error_auth(Exception("Invalid login credentials")) == (
        "Correo o contraseña incorrectos."
    )


def test_unconfirmed_email_uses_specific_message():
    assert _mensaje_error_auth(Exception("Email not confirmed")) == (
        "Tu correo aún no ha sido confirmado. Revisa tu bandeja de entrada."
    )


def test_unexpected_provider_error_is_not_exposed():
    secret_detail = "postgres.internal.example:5432 password=do-not-leak"
    message = _mensaje_error_auth(Exception(secret_detail))

    assert secret_detail not in message
    assert "No se pudo completar la operación" in message


def test_password_validation_uses_specific_message():
    assert _mensaje_error_auth(Exception("Password is too short")) == (
        "La contraseña debe tener al menos 6 caracteres."
    )
