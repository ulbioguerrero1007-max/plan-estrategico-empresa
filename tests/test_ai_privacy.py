import unittest
from types import SimpleNamespace

from services.ai_service import _validar_consentimiento_ia


class AiPrivacyConsentTests(unittest.TestCase):
    def test_missing_user_is_denied(self):
        with self.assertRaises(PermissionError):
            _validar_consentimiento_ia(None)

    def test_privacy_notice_must_be_accepted(self):
        user = SimpleNamespace(user_metadata={"ai_data_processing_consent": True})
        with self.assertRaises(PermissionError):
            _validar_consentimiento_ia(user)

    def test_ai_consent_is_separate_and_optional(self):
        user = SimpleNamespace(user_metadata={"privacy_policy_accepted": True})
        with self.assertRaises(PermissionError):
            _validar_consentimiento_ia(user)

    def test_explicit_consent_allows_provider_client_creation_path(self):
        user = SimpleNamespace(user_metadata={
            "privacy_policy_accepted": True,
            "ai_data_processing_consent": True,
        })
        self.assertTrue(_validar_consentimiento_ia(user))


if __name__ == "__main__":
    unittest.main()
