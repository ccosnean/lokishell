"""Describe the saved key's kind from its public prefix; no request, no key material shown."""

KINDS = {'sk_test_': 'Secret test-mode key', 'sk_live_': 'Secret live-mode key',
         'rk_test_': 'Restricted test-mode key', 'rk_live_': 'Restricted live-mode key'}


def who(ctx):
    key = ctx.path('auth/stripe-key').read_text().strip()
    kind = next((label for prefix, label in KINDS.items() if key.startswith(prefix)), 'API key')
    return {'status': 'configured', 'detail': kind}
