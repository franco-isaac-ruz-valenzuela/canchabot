FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements-firebase.txt ./
RUN pip install --no-cache-dir -r requirements-firebase.txt
COPY agente.py alcance.py autenticacion.py configuracion.py reservas.py firebase_reservas.py servidor.py notificaciones.py verificacion_correo.py consultas.py ./
COPY memoria_semantica.py planificacion.py ./
COPY webpay.py ./
COPY navegacion.py ./
COPY frontend ./frontend
ENV PORT=8080 AUTH_MODE=firebase DB_BACKEND=firestore
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 180 servidor:app"]
