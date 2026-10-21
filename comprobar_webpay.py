"""Crea una transacción sandbox ficticia. No paga ni ingresa tarjetas."""
import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from configuracion import cargar
from reservas import Reservas, ZONA
from webpay import PagosWebpay, WebpayNoDisponible


def main():
    cargar()
    base = Path(__file__).parent
    reporte = {'fecha_chile': datetime.now(ZONA).isoformat(), 'ambiente': 'integracion',
               'alcance': 'Crear transacción real de prueba. No se ingresa tarjeta ni se autoriza un pago.'}
    with tempfile.TemporaryDirectory(dir=base) as carpeta:
        servicio = Reservas(Path(carpeta) / 'sandbox.sqlite')
        inicio = (datetime.now(ZONA) + timedelta(days=3)).strftime('%Y-%m-%d') + ' 19:00'
        oferta = servicio.proponer('cliente-ficticio', 1, inicio)
        reserva = servicio.confirmar('cliente-ficticio', oferta['token'])
        try:
            transaccion = PagosWebpay(servicio).crear('cliente-ficticio', reserva['codigo'])
            reporte.update(correcto=True, monto=transaccion['monto'], url=transaccion['url'],
                           token_recibido=bool(transaccion['token']))
        except (WebpayNoDisponible, ValueError) as error:
            reporte.update(correcto=False, tipo_error=type(error).__name__)
    destino = base / 'docs' / 'evidencias' / 'webpay_sandbox.json'
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(reporte, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(reporte, ensure_ascii=True, indent=2))
    raise SystemExit(0 if reporte['correcto'] else 1)


if __name__ == '__main__':
    main()
