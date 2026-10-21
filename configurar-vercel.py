"""Configura variables de producción; nunca imprime valores secretos.

Ejecutar solo después de autorizar la cuenta de servicio y su clave en Vercel.
"""
import json
import os
import subprocess
from pathlib import Path
from google.auth import load_credentials_from_file
from google.auth.transport.requests import AuthorizedSession
from configuracion import cargar

BASE = Path(__file__).parent
NODE = 'C:/Program Files/nodejs/node.exe'
CLI = str(BASE / '.tools/vercel/node_modules/vercel/dist/index.js')
PROJECT = 'canchabot-ea09c'
ACCOUNT = f'canchabot-vercel@{PROJECT}.iam.gserviceaccount.com'


def variable(nombre, valor, secreto=False):
    args = [NODE, CLI, 'env', 'add', nombre, 'production', '--yes', '--force',
            '--sensitive' if secreto else '--no-sensitive']
    result = subprocess.run(args, input=valor, text=True, capture_output=True, cwd=BASE)
    if result.returncode:
        raise RuntimeError(f'No se pudo configurar {nombre}; salida {result.returncode}')
    print(f'Configurada: {nombre}', flush=True)


def respuesta(r):
    if not r.ok:
        raise RuntimeError(f'Google Cloud rechazó la operación: HTTP {r.status_code}')
    return r.json()


def main():
    cargar()
    if not os.environ.get('GROQ_API_KEY'):
        raise RuntimeError('Primero configura GROQ_API_KEY mediante configurar-groq.ps1')
    for name in ('AUTH_MODE', 'DB_BACKEND', 'FIREBASE_PROJECT_ID', 'FIREBASE_API_KEY',
                 'FIREBASE_AUTH_DOMAIN', 'FIREBASE_APP_ID', 'LLM_PROVIDER'):
        variable(name, os.environ[name])
    variable('GROQ_MODEL', os.environ.get('GROQ_MODEL', 'openai/gpt-oss-20b'))
    variable('GROQ_API_KEY', os.environ['GROQ_API_KEY'], True)

    cred, _ = load_credentials_from_file(os.environ['GOOGLE_APPLICATION_CREDENTIALS'],
                scopes=['https://www.googleapis.com/auth/cloud-platform'])
    session = AuthorizedSession(cred)
    root = f'https://iam.googleapis.com/v1/projects/{PROJECT}/serviceAccounts'
    account_url = root + '/' + ACCOUNT
    r = session.get(account_url, timeout=30)
    if r.status_code == 404:
        respuesta(session.post(root, json={'accountId': 'canchabot-vercel',
                    'serviceAccount': {'displayName': 'CanchaBot Vercel'}}, timeout=30))
    else:
        respuesta(r)
    resource = f'https://cloudresourcemanager.googleapis.com/v1/projects/{PROJECT}'
    policy = respuesta(session.post(resource + ':getIamPolicy',
                            json={'options': {'requestedPolicyVersion': 3}}, timeout=30))
    bindings = policy.setdefault('bindings', [])
    member = 'serviceAccount:' + ACCOUNT
    binding = next((b for b in bindings if b['role'] == 'roles/datastore.user' and 'condition' not in b), None)
    if binding is None:
        binding = {'role': 'roles/datastore.user', 'members': []}
        bindings.append(binding)
    if member not in binding['members']:
        binding['members'].append(member)
        respuesta(session.post(resource + ':setIamPolicy', json={'policy': policy}, timeout=30))
    print('Cuenta de servicio autorizada para datos Firestore.', flush=True)
    key = respuesta(session.post(account_url + '/keys',
                            json={'privateKeyType': 'TYPE_GOOGLE_CREDENTIALS_FILE'}, timeout=30))
    import base64
    secret = base64.b64decode(key['privateKeyData']).decode()
    try:
        variable('FIREBASE_SERVICE_ACCOUNT_JSON', secret, True)
    except Exception:
        session.delete('https://iam.googleapis.com/v1/' + key['name'], timeout=30)
        raise
    finally:
        secret = None
        key = None
    print('Configuración de producción completada. No se guardó la clave de servicio en disco.', flush=True)


if __name__ == '__main__':
    main()
