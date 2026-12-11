"""Read the default subscription's user from the persona's azureProfile.json."""
import json


def who(ctx):
    path = ctx.path('azure/azureProfile.json')
    if not path.is_file():
        return {'status': 'signed_out'}
    # The Azure CLI writes this file with a UTF-8 byte order mark.
    subscriptions = json.loads(path.read_text(encoding='utf-8-sig')).get('subscriptions') or []
    if not subscriptions:
        return {'status': 'signed_out'}
    current = next((entry for entry in subscriptions if entry.get('isDefault')), subscriptions[0])
    user = current.get('user') or {}
    kind = {'servicePrincipal': 'Service principal'}.get(user.get('type'))
    return {'status': 'configured', 'account': user.get('name') or None, 'detail': kind}
