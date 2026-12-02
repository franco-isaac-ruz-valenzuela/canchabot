"""Empaqueta solo fuentes y evidencias autorizadas, sin bases ni secretos locales."""
import zipfile
from pathlib import Path

BASE = Path(__file__).parent


def main():
    archivos = set(BASE.glob('*.py')) | set(BASE.glob('*.md')) | set(BASE.glob('requirements*.txt'))
    archivos.update(BASE.glob('test_*.cjs'))
    archivos.update(BASE / n for n in ('.env.example', '.gitignore', '.dockerignore',
                    '.vercelignore', 'Dockerfile', 'vercel.json', 'firebase.json', 'firestore.rules', 'INICIAR.ps1', 'INICIAR_EP3.ps1'))
    for carpeta in ('frontend', 'docs'):
        archivos.update(p for p in (BASE / carpeta).rglob('*') if p.is_file() and p.suffix in
                        {'.html', '.js', '.css', '.jpg', '.md', '.pdf', '.pptx', '.json', '.txt', '.mjs', '.jsonl', '.png'})
    archivos.update(BASE.glob('configurar-*.ps1'))
    destino = BASE / 'output' / 'CanchaBot_EP3.zip'
    destino.parent.mkdir(parents=True, exist_ok=True)
    archivos = sorted(p for p in archivos if p.is_file())
    with zipfile.ZipFile(destino, 'w', compression=zipfile.ZIP_DEFLATED) as paquete:
        for archivo in archivos:
            relativo = archivo.relative_to(BASE).as_posix()
            if archivo.name.startswith('.env') and archivo.name != '.env.example':
                raise ValueError('Se intentó incluir un archivo privado.')
            paquete.write(archivo, relativo)
    with zipfile.ZipFile(destino) as paquete:
        if paquete.testzip() is not None:
            raise ValueError('El ZIP no pasó la comprobación de integridad.')
        for nombre in paquete.namelist():
            if any(parte in {'.env', '.env.local', '.venv', '.gcloud', '.vercel'} for parte in Path(nombre).parts) or '.sqlite' in nombre:
                raise ValueError('Archivo local privado en la entrega.')
    print(f'Entrega preparada: {destino} ({len(archivos)} archivos)')


if __name__ == '__main__':
    main()
