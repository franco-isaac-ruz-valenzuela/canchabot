"""Guarda resultados reales de unittest y versiones sin leer credenciales."""
import importlib.metadata
import json
import unittest
from datetime import datetime
from pathlib import Path
from reservas import ZONA


def main():
    base = Path(__file__).parent
    carpeta = base / 'docs' / 'evidencias'
    carpeta.mkdir(parents=True, exist_ok=True)
    suite = unittest.defaultTestLoader.discover(str(base), pattern='test_*.py')
    with (carpeta / 'pruebas.txt').open('w', encoding='utf-8') as salida:
        salida.write('Fecha Chile: ' + datetime.now(ZONA).isoformat() + '\n')
        resultado = unittest.TextTestRunner(stream=salida, verbosity=2).run(suite)
    reporte = {'fecha_chile': datetime.now(ZONA).isoformat(), 'ejecutadas': resultado.testsRun,
               'fallos': len(resultado.failures), 'errores': len(resultado.errors),
               'omitidas': len(resultado.skipped), 'correcto': resultado.wasSuccessful(),
               'alcance': 'Pruebas locales; dobles para proveedor LLM, identidad y correo. Sin validación remota de Firestore.',
               'versiones': {n: importlib.metadata.version(n) for n in (
                   'langchain', 'langchain-core', 'langchain-openai', 'langchain-groq', 'langgraph')}}
    (carpeta / 'pruebas.json').write_text(json.dumps(reporte, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(reporte, ensure_ascii=True, indent=2))
    raise SystemExit(0 if resultado.wasSuccessful() else 1)


if __name__ == '__main__':
    main()
