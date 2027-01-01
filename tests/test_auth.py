"""Pruebas unitarias de mensajes seguros para errores de autenticación."""

import unittest

from ui.auth import _mensaje_error_auth


class AuthenticationMessageTests(unittest.TestCase):
    def test_invalid_credentials_use_specific_message(self):
        self.assertEqual(
            _mensaje_error_auth(Exception("Invalid login credentials")),
            "Correo o contraseña incorrectos.",
        )

    def test_unconfirmed_email_uses_specific_message(self):
        self.assertEqual(
            _mensaje_error_auth(Exception("Email not confirmed")),
            "Tu correo aún no ha sido confirmado. Revisa tu bandeja de entrada.",
        )

    def test_unexpected_provider_error_is_not_exposed(self):
        secret_detail = "postgres.internal.example:5432 password=do-not-leak"
        message = _mensaje_error_auth(Exception(secret_detail))
        self.assertNotIn(secret_detail, message)
        self.assertIn("No se pudo completar la operación", message)

    def test_password_validation_uses_specific_message(self):
        self.assertEqual(
            _mensaje_error_auth(Exception("Password is too short")),
            "La contraseña debe tener al menos 6 caracteres.",
        )


if __name__ == "__main__":
    unittest.main()
