"""Report the persona's flyctl login without starting flyctl when none is saved."""
import re

# A non-empty `access_token:` value in config.yml; flyctl writes no other credential file.
SAVED = re.compile(r'''(?m)^access_token:[ \t]*(?!(?:""|''|~|null)?[ \t]*$)\S''')


def who(ctx):
    config = ctx.path('fly/config.yml')
    if not config.is_file() or not SAVED.search(config.read_text()):
        return {'status': 'signed_out'}
    result = ctx.capture()
    email = result.stdout.strip()
    if result.returncode or not email or '\n' in email:
        return {'status': 'error'}
    return {'status': 'signed_in', 'account': email}
