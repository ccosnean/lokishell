"""AWS sign-in choices and a caller-identity check that tells expiry from failure."""

METHODS = {'login': ['aws', 'login'], 'sso': ['aws', 'configure', 'sso'], 'keys': ['aws', 'configure']}
NO_CREDENTIALS = 253  # AWS CLI v2: configuration or credentials missing


def login(ctx):
    method = ctx.options.get('method', 'login')
    if method not in METHODS:
        raise ValueError('Use --set method=login (console sign-in), sso (IAM Identity Center), '
                         'or keys (access keys).')
    ctx.run(METHODS[method])


def who(ctx):
    result = ctx.capture()
    arn = result.stdout.strip()
    if result.returncode == 0 and arn.startswith('arn:') and '\n' not in arn:
        return {'status': 'signed_in', 'account': arn}
    if result.returncode == NO_CREDENTIALS:
        return {'status': 'signed_out'}
    if result.returncode and 'expired' in result.stderr.lower():
        return {'status': 'signed_out', 'detail': 'Session expired'}
    return {'status': 'error'}
