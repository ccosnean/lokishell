"""Read `wrangler whoami --json` without exposing token permissions or accounts."""


def who(ctx):
    data = ctx.json_object(ctx.capture().stdout)
    if not data:
        return {'status': 'error'}
    if data.get('loggedIn') is False:
        return {'status': 'signed_out'}
    if data.get('loggedIn') is not True:
        return {'status': 'error'}
    email = data.get('email') if isinstance(data.get('email'), str) else None
    kind = data.get('authType') if isinstance(data.get('authType'), str) else None
    return {'status': 'signed_in', 'account': email, 'detail': None if email else kind or 'Account not reported'}
