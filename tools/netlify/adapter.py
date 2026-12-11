"""Show the Netlify user that owns the persona token."""


def who(ctx):
    result = ctx.capture()
    user = ctx.json_object(result.stdout) if result.returncode == 0 else None
    if not user:
        return {'status': 'error'}
    for key in ('email', 'full_name', 'slug'):
        if isinstance(user.get(key), str) and user[key]:
            return {'status': 'signed_in', 'account': user[key]}
    return {'status': 'signed_in', 'detail': 'Account not reported'}
