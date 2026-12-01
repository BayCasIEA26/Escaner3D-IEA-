# ============================================================
# GESTIÓN DE COMUNICACIÓN SERIE EN HILO SEGUNDO PLANO — serial_thread.py
# Propósito: Leer, interpretar y transmitir datos hacia y desde el ESP32
#            sin congelar la ventana gráfica. Todo el procesamiento ocurre
#            en un hilo independiente mediante señales de Qt.
# ============================================================

# Módulo para control del puerto serie USB-UART
import serial
# Herramienta para listar puertos disponibles en el sistema
import serial.tools.list_ports
# Clase base de hilo de ejecución y señales de comunicación entre hilos
from PySide6.QtCore import QThread, Signal


class SerialReaderThread(QThread):
    """
    Hilo en segundo plano para manejar la lectura e interpretación de tramas
    del puerto serie sin bloquear el hilo de renderizado gráfico de la ventana.
    """

    # ---------------------- SEÑALES DE COMUNICACIÓN ----------------------
    # Las señales permiten enviar datos desde este hilo hacia la interfaz gráfica
    # de forma segura, respetando las reglas de ejecución de Qt

    data_received = Signal(float, float, float, float, float, int, int)
    # Trama DATA: zA, zB, ángulo, distancia1, distancia2, borde1, borde2

    status_changed = Signal(str)
    # Notificación de cambio de estado del escáner: IDLE, SCANNING, PAUSED, ERROR, COMPLETE

    log_received = Signal(str)
    # Línea de texto genérico para mostrar en la consola de eventos de la interfaz

    connection_status = Signal(bool)
    # Estado físico del puerto: True = conectado, False = desconectado o error


    def __init__(self, port: str, baudrate: int):
        """
        Inicializar el hilo con los parámetros de conexión.
        No abre el puerto todavía; se conecta al llamar a start().
        """
        super().__init__()
        self.port = port              # Identificador del puerto COM
        self.baudrate = baudrate      # Velocidad de transmisión: 115200 bps
        self.is_running = True        # Bandera para detener el bucle de escucha de forma ordenada
        self.ser = None               # Objeto de conexión serie; None = sin conexión activa


    def run(self):
        """
        Método principal del hilo: se ejecuta automáticamente al llamar a start().
        Abre el puerto, mantiene la escucha continua y cierra recursos al finalizar.
        """
        try:
            # Abrir conexión con tiempo de espera de 1 segundo por lectura
            self.ser = serial.Serial(self.port, self.baudrate, timeout=1.0)
            
            # Notificar conexión exitosa
            self.connection_status.emit(True)
            self.log_received.emit(f"Conexión serie establecida en {self.port} a {self.baudrate} bps.")

            # Bucle de escucha: se mantiene activo mientras no se ordene detener
            while self.is_running:
                if self.ser and self.ser.is_open:
                    # readline() espera eficientemente hasta recibir salto de línea
                    # o hasta cumplir el segundo de tiempo de espera
                    line = self.ser.readline().decode('utf-8', errors='ignore').strip()
                    if line:
                        self.parse_line(line)  # Enviar línea al analizador
                else:
                    break  # El puerto se cerró inesperadamente

        except serial.SerialException as e:
            # Error de acceso físico: puerto desconectado, ocupado o fallo de hardware
            self.log_received.emit(f"⚠️ Desconexión o error crítico en el puerto serie: {e}")
        except Exception as e:
            # Cualquier otro fallo no previsto
            self.log_received.emit(f"❌ Error inesperado en el hilo serie: {e}")
        finally:
            # Bloque de cierre: se ejecuta siempre, haya error o no
            if self.ser:
                try:
                    if self.ser.is_open:
                        self.ser.close()  # Liberar el puerto físico
                except Exception:
                    pass  # Ignorar errores al cerrar para no enmascarar el original
            self.connection_status.emit(False)
            self.log_received.emit("Puerto serie cerrado.")


    def parse_line(self, line: str):
        """
        Interpretar cada línea de texto recibida desde el firmware.
        Clasifica el contenido y emite la señal correspondiente a la interfaz.
        """
        if line.startswith("DATA,"):
            # Trama de medición: DATA,zA,zB,ángulo,d1,d2,borde1,borde2
            parts = line.split(',')
            if len(parts) == 8:
                try:
                    z_a = float(parts[1])
                    z_b = float(parts[2])
                    angle = float(parts[3])
                    d1 = float(parts[4])
                    d2 = float(parts[5])
                    b1 = int(parts[6])
                    b2 = int(parts[7])
                    
                    # Enviar datos numéricos para graficar y guardar
                    self.data_received.emit(z_a, z_b, angle, d1, d2, b1, b2)
                except ValueError:
                    self.log_received.emit(f"Trama DATA corrupta: {line}")

        elif line.startswith("STATUS,") or line.startswith("STATE:"):
            # Mensaje de estado general con formatos compatibles
            state_msg = line.replace("STATUS,", "").replace("STATE:", "").strip()
            self.status_changed.emit(state_msg)
            self.log_received.emit(f"ESP32 Estado: {state_msg}")

        # ---------- Mensajes de inicio y progreso del escaneo ----------
        elif line == "INFO,SCAN_STARTED" or line == "INFO,STARTING_POINT_ACQUISITION":
            self.status_changed.emit("SCANNING")
            self.log_received.emit(f"ESP32: {line}")

        elif line == "INFO,SCAN_PAUSED":
            self.status_changed.emit("PAUSED")
            self.log_received.emit(f"ESP32: {line}")

        elif line == "INFO,SCAN_RESUMED":
            self.status_changed.emit("SCANNING")
            self.log_received.emit(f"ESP32: {line}")

        elif line == "INFO,SCAN_STOPPED":
            self.status_changed.emit("IDLE")
            self.log_received.emit(f"ESP32: {line}")

        elif line.startswith("INFO,SCAN_COMPLETED"):
            self.status_changed.emit("COMPLETE")
            self.log_received.emit(f"ESP32: {line}")

        elif line.startswith("ERROR_"):
            # Cualquier mensaje de error explícito del firmware
            self.status_changed.emit("ERROR")
            self.log_received.emit(f"⚠️ ESP32 Error: {line}")

        else:
            # Línea sin formato reconocido: mostrar como registro general
            self.log_received.emit(f"ESP32: {line}")


    def send_data(self, data_string: str):
        """
        Enviar un comando de texto al ESP32.
        Añade el carácter de fin de línea requerido por el firmware.
        """
        if self.ser and self.ser.is_open:
            try:
                formatted_cmd = (data_string + "\n").encode('utf-8')
                self.ser.write(formatted_cmd)
                self.log_received.emit(f"Enviado -> {data_string}")
            except serial.SerialException as e:
                self.log_received.emit(f"Error al transmitir orden: {e}")


    def reset_esp32(self):
        """
        Forzar reinicio del microcontrolador por dos vías:
        1. Envío del comando 'RESET' por software.
        2. Pulso en líneas RTS/DTR que activa el circuito de reinicio por hardware.
        """
        if self.ser and self.ser.is_open:
            try:
                # 1. Orden de reinicio por software
                self.send_data("RESET")

                # 2. Pulso físico en el pin EN mediante las señales RTS/DTR
                self.ser.dtr = False
                self.ser.rts = True
                self.msleep(100)  # Esperar 100 ms para completar el pulso
                self.ser.rts = False
                self.ser.dtr = False

                self.log_received.emit("🔄 Pulso de reinicio por hardware (RTS/EN) transmitido a la tarjeta.")
            except Exception as e:
                self.log_received.emit(f"Error al intentar reiniciar el ESP32: {e}")


    def stop(self):
        """
        Detener el hilo de forma controlada.
        Cambia la bandera y espera a que el bucle termine de forma ordenada.
        """
        self.is_running = False
        self.wait()  # Bloquea hasta que el hilo finalice completamente