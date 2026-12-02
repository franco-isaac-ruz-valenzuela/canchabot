"""Abre el dashboard local sin cargar credenciales, Firestore ni el agente."""
import argparse
from flask import Flask
from monitoreo import monitoreo


def crear_app():
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 5_000_000
    app.register_blueprint(monitoreo)
    @app.after_request
    def cabeceras(respuesta):
        respuesta.headers['Cache-Control'] = 'no-store'
        respuesta.headers['X-Content-Type-Options'] = 'nosniff'
        return respuesta
    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--puerto', type=int, default=8001)
    args = parser.parse_args()
    if not 1024 <= args.puerto <= 65535:
        parser.error('Usa un puerto entre 1024 y 65535.')
    print(f'Dashboard EP3: http://127.0.0.1:{args.puerto}/monitoreo/', flush=True)
    crear_app().run(host='127.0.0.1', port=args.puerto, debug=False)
