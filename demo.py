"""Demostración reproducible de herramientas, persistencia y conflicto, sin LLM."""
import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from reservas import Reservas, ZONA


def main():
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as carpeta:
        archivo = Path(carpeta) / 'demo.sqlite'
        servicio = Reservas(archivo)
        inicio = (datetime.now(ZONA) + timedelta(days=2)).strftime('%Y-%m-%d') + ' 19:00'
        servicio.guardar('ana', {'fecha': inicio[:10], 'hora': '19:00', 'cancha': 1, 'duracion': 60})
        servicio = Reservas(archivo)
        print('1. Contexto recuperado tras reiniciar:', servicio.recordar('ana'))
        oferta = servicio.proponer('ana', 1, inicio)
        print('2. Propuesta:', oferta)
        oferta_otro = servicio.proponer('luis', 1, inicio)
        print('3. Otro cliente confirma:', servicio.confirmar('luis', oferta_otro['token']))
        print('4. Cambio de condición:', servicio.confirmar('ana', oferta['token']))
        alternativa = servicio.alternativas(inicio)[0]
        print('5. Alternativa:', alternativa)
        oferta = servicio.proponer('ana', alternativa['cancha'], alternativa['inicio'])
        reserva = servicio.confirmar('ana', oferta['token'])
        print('6. Reserva final:', json.dumps(reserva, ensure_ascii=False))
        print('7. Cancelación:', servicio.cancelar('ana', reserva['codigo']))


if __name__ == '__main__':
    main()
