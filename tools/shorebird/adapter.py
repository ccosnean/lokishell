"""Read the account Shorebird reports for the persona's API key."""


def who(ctx):
    # `--json` writes one envelope to stdout: {"status": ..., "data"|"error": ...}.
    envelope = ctx.json_object(ctx.capture().stdout)
    if not envelope:
        return {'status': 'error'}
    if envelope.get('status') == 'success':
        user = (envelope.get('data') or {}).get('user') or {}
        email = user.get('email')
        return {'status': 'signed_in', 'account': email or None,
                'detail': None if email else 'Account not reported'}
    if (envelope.get('error') or {}).get('code') == 'precondition_failed':
        return {'status': 'signed_out'}
    return {'status': 'error'}
