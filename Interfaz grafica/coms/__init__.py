# =============================================================================
# MÓDULO DE COMUNICACIONES SERIE (COMS)
#
# Encargado de la gestión de puertos de hardware, lectura/escritura asíncrona
# e integración del hilo en segundo plano (QThread).
#
# Componentes contenidos en este paquete:
#   · serial_thread.py → Hilo dedicado a la conexión, lectura, análisis
#                        y envío de tramas hacia/desde el ESP32.
#
# Funcionamiento:
#   Todo el intercambio de datos ocurre en segundo plano para no afectar
#   la responsividad de la ventana gráfica. Las señales de Qt transportan
#   la información recibida hacia el hilo principal de forma segura.
# =============================================================================