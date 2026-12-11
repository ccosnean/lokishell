"""Stripe gets the persona key; who describes it without sending a request."""
from tests.support import LokiFixture

KEY = 'rk_test_fictionalstripekey'


class StripeTests(LokiFixture):
    initial_tools = ()

    def test_persona_key_and_kind(self):
        row = self.check_token_integration('stripe', 'stripe', 'STRIPE_API_KEY', KEY)
        self.assertEqual((row['status'], row['detail']), ('configured', 'Restricted test-mode key'))

    def test_only_secret_or_restricted_keys_are_accepted(self):
        for key in ('pk_test_publishable', 'whsec_signing_secret'):
            with self.subTest(key=key):
                rejected = self.run_loki('add', 'stripe', input=key + '\n', check=False)
                self.assertIn('not a valid Stripe API key', rejected.stderr)
        self.assertFalse((self.directory('personal') / 'auth/stripe-key').exists())
