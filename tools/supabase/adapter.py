"""Identify the persona token's Supabase account; older CLIs have no whoami."""
import re

EMAIL = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+')


def who(ctx):
    result = ctx.capture()
    if result.returncode == 0:
        data = ctx.json_object(result.stdout) or {}
        email = data.get('email') if isinstance(data.get('email'), str) else None
        if not email:
            match = EMAIL.search(result.stdout)
            email = match.group(0) if match else None
        return {'status': 'signed_in', 'account': email, 'detail': None if email else 'Account not reported'}
    if 'unknown command "whoami"' in result.stdout + result.stderr:
        return {'status': 'configured', 'detail': 'Update the Supabase CLI to show the account'}
    return {'status': 'error'}
