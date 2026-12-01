# ============================================================
# VENTANA PRINCIPAL DE LA APLICACIÓN — main_window.py
# Propósito: Integrar el panel de control, la comunicación serie,
#            el procesamiento de coordenadas, el visor 3D en tiempo
#            real y la gestión de archivos (PLY/STL) en una única
#            interfaz gráfica fluida y robusta.
# ============================================================

# Módulo del sistema para manejo de rutas de archivos y directorios de forma portable
from pathlib import Path

# Herramienta para listar y consultar puertos serie disponibles en el sistema operativo
import serial.tools.list_ports

# Biblioteca principal de visualización científica y procesamiento 3D
import pyvista as pv

# Componentes de la interfaz gráfica de PySide6 para la construcción de la ventana y controles
from PySide6.QtWidgets import (
    QMainWindow, QFileDialog, QMessageBox, QWidget, QHBoxLayout, QVBoxLayout, QGroupBox, 
    QLabel, QProgressBar, QTextEdit
)
# Gestión de imágenes y recursos gráficos
from PySide6.QtGui import QPixmap

# Clases de soporte, gestión de eventos, hilos, slots y temporizadores de Qt
from PySide6.QtCore import Qt, Slot, QThread, QTimer, QTime

# Importación de componentes propios del sistema modular
from gui.control_panel import ControlPanelWidget
from coms.serial_thread import SerialReaderThread
from processing.transform import CoordinateTransformer
from gui.viewer_3d import Open3DViewerWidget
from gui.viewer_3d import PyVistaViewerWidget
from processing.stl_worker import STLWorkerThread
from processing.post_worker import PostProcessWorkerThread

# -----------------------------------------------------------------------------
# RUTAS DINÁMICAS Y PORTABLES PARA LOS ASSETS
# Path(__file__).resolve().parent -> Carpeta 'gui'
# Path(__file__).resolve().parent.parent -> Carpeta raíz del proyecto
# Garantiza que las imágenes carguen correctamente sin importar el directorio de ejecución.
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"

class MainWindow(QMainWindow):
    """
    Ventana principal de la aplicación gráfica.
    Administra el diseño visual, la sincronización de hilos en segundo plano,
    el almacenamiento temporal de la nube de puntos y la interacción con los visores 3D.
    """
    def __init__(self):
        """Inicializar la ventana principal, variables de estado, temporizadores y componentes UI."""
        super().__init__()
        self.setWindowTitle("Control Escáner 3D - Proyecto de Grado")
        self.resize(1100, 700)

        # Variables de control y comunicación
        self.serial_thread = None
        self.transformer = CoordinateTransformer(r_zero=103.6) #103.6
        self.point_cloud = []          # Almacena tuplas (x, y, z, is_edge)
        self.filtered_point_cloud = [] # Nube optimizada tras el post-procesado

        # Bandera de control para renderizado optimizado
        self.needs_render_update = False

        # --- INICIALIZACIÓN DEL CRONÓMETRO DE ESCANEO ---
        self.scan_timer = QTimer(self)
        self.scan_timer.setInterval(1000)  # Intervalo de 1 segundo
        self.scan_timer.timeout.connect(self.update_scan_time)
        self.elapsed_seconds = 0
       
        # --- TEMPORIZADOR DE REFRESCO DEL VISOR 3D (5 Hz) ---
        self.render_timer = QTimer(self)
        self.render_timer.setInterval(200)  # Refrescar cada 200 ms (~5 FPS)
        self.render_timer.timeout.connect(self.flush_render_buffer)
        self.render_timer.start()

        # Estado físico de energización de motores y sensores
        self.theta_enabled = False
        self.z_enabled = False
        self.sensor_b_enabled = True

        # Construir interfaz, conectar eventos y buscar puertos COM
        self.setup_ui()
        self.connect_events()
        self.refresh_com_ports()

    def setup_ui(self):
        """Crear, organizar y estilizar todos los widgets que componen la ventana principal."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # Panel lateral izquierdo de control con ancho mínimo asegurado
        self.control_panel = ControlPanelWidget()
        self.control_panel.setMinimumWidth(340)  

        # Distribución derecha: Cabecera (Logos y Estado) + Visor 3D + Consola de Eventos
        right_layout = QVBoxLayout()

        # =========================================================
        # CONTENEDOR SUPERIOR: [LOGO IZQ] + [ESTADO DEL SISTEMA] + [LOGO DER]
        # =========================================================
        top_container_layout = QHBoxLayout()
        top_container_layout.setContentsMargins(0, 0, 0, 0)

        # -------------------------------------------------------------
        # 1. LOGO IZQUIERDA
        # -------------------------------------------------------------
        self.lbl_logo_left = QLabel()
        self.lbl_logo_left.setFixedSize(200, 130)
        self.lbl_logo_left.setScaledContents(True)
        
        # Carga de imagen con ruta dinámica y portable
        ruta_logo_izq = ASSETS_DIR / "logo_izq.png"
        pixmap_left = QPixmap(str(ruta_logo_izq))
        
        if not pixmap_left.isNull():
            self.lbl_logo_left.setPixmap(pixmap_left)
        else:
            self.lbl_logo_left.setText("Sin Logo")
            print(f"⚠️ No se pudo cargar la imagen izquierda en: {ruta_logo_izq}")

        # -------------------------------------------------------------
        # 2. GRUPO DE ESTADO DEL SISTEMA (CENTRAL)
        # -------------------------------------------------------------
        group_status = QGroupBox("Estado del Sistema")
        layout_status = QVBoxLayout()

        # Contenedor para aislar las etiquetas informativas (Estado, Puntos y Tiempo)
        status_info_widget = QWidget()
        status_info_layout = QHBoxLayout(status_info_widget)
        status_info_layout.setContentsMargins(0, 0, 0, 0)
        status_info_layout.setSpacing(10)  

        self.lbl_state = QLabel("Estado: DESCONECTADO")
        self.lbl_state.setMinimumWidth(220)

        self.lbl_points = QLabel("Puntos Capturados: 0")
        self.lbl_points.setMinimumWidth(180)

        self.lbl_time = QLabel("Tiempo: 00:00")
        self.lbl_time.setMinimumWidth(120)

        # Distribuir elementos de forma equilibrada con espaciado flexible
        status_info_layout.addWidget(self.lbl_state)
        status_info_layout.addStretch()
        status_info_layout.addWidget(self.lbl_points)
        status_info_layout.addStretch()
        status_info_layout.addWidget(self.lbl_time)

        # Barra de progreso general del escaneo
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)

        layout_status.addWidget(status_info_widget)
        layout_status.addWidget(self.progress_bar)
        group_status.setLayout(layout_status)

        # -------------------------------------------------------------
        # 3. LOGO DERECHA
        # -------------------------------------------------------------
        self.lbl_logo_right = QLabel()
        self.lbl_logo_right.setFixedSize(130, 100)
        self.lbl_logo_right.setScaledContents(True)
        
        # Carga de imagen con ruta dinámica y portable
        ruta_logo_der = ASSETS_DIR / "logo_der.png"
        pixmap_right = QPixmap(str(ruta_logo_der))
        
        if not pixmap_right.isNull():
            self.lbl_logo_right.setPixmap(pixmap_right)
        else:
            self.lbl_logo_right.setText("Sin Logo")
            print(f"⚠️ No se pudo cargar la imagen derecha en: {ruta_logo_der}")

        # --- ENSAMBLAR CONTENEDOR SUPERIOR ---
        top_container_layout.addWidget(self.lbl_logo_left)
        top_container_layout.addSpacing(10)
        top_container_layout.addWidget(group_status, stretch=1)  # Se expande en el centro
        top_container_layout.addSpacing(10)
        top_container_layout.addWidget(self.lbl_logo_right)

        # -------------------------------------------------------------
        # VISOR 3D Y CONSOLA DE REGISTROS
        # -------------------------------------------------------------
        self.viewer_3d = PyVistaViewerWidget()

        group_log = QGroupBox("Consola de Eventos y Comunicaciones")
        layout_log = QVBoxLayout()
        self.log_console = QTextEdit()
        self.log_console.setReadOnly(True)
        self.log_console.setStyleSheet("background-color: #1e1e1e; color: #00FF00; font-family: Consolas;")
        
        # Limitar a 1000 líneas para evitar saturación de memoria en ejecuciones largas
        self.log_console.document().setMaximumBlockCount(1000)
        layout_log.addWidget(self.log_console)
        group_log.setLayout(layout_log)

        # Ensamblar layout vertical derecho en orden jerárquico
        right_layout.addLayout(top_container_layout)
        right_layout.addWidget(self.viewer_3d, stretch=3)
        right_layout.addWidget(group_log, stretch=1)

        # Ensamblar layout principal de la ventana
        main_layout.addWidget(self.control_panel, stretch=1)
        main_layout.addLayout(right_layout, stretch=3)
        

    def connect_events(self):
        """Vincular todas las señales de interacción de los botones y controles con sus respectivos slots."""
        cp = self.control_panel

        # Conexión y gestión de puertos
        cp.btn_refresh.clicked.connect(self.refresh_com_ports)
        cp.btn_connect.clicked.connect(self.toggle_connection)
        cp.btn_send_config.clicked.connect(self.send_config)

        # Comandos de escaneo automático
        cp.btn_start.clicked.connect(self.start_scan)
        cp.btn_pause.clicked.connect(lambda: self.send_command("PAUSE"))
        cp.btn_resume.clicked.connect(lambda: self.send_command("RESUME"))
        cp.btn_stop.clicked.connect(self.stop_scan)
        cp.btn_home.clicked.connect(lambda: self.send_command("HOME"))
        cp.btn_test_sensor.clicked.connect(lambda: self.send_command("TEST_SENSOR"))

        # Diagnóstico y comandos manuales
        cp.btn_ping.clicked.connect(lambda: self.send_command("PING"))
        cp.btn_status.clicked.connect(lambda: self.send_command("STATUS"))
        cp.btn_get_config.clicked.connect(lambda: self.send_command("GET_CONFIG"))
        cp.btn_reset_esp.clicked.connect(self.reset_esp32_action)

        # Control de motores y sensores específicos
        cp.btn_enable_theta.clicked.connect(self.toggle_enable_theta)
        cp.btn_enable_z.clicked.connect(self.toggle_enable_z)
        cp.btn_toggle_sensor_b.clicked.connect(self.toggle_sensor_b_manual)
        cp.btn_test_rot.clicked.connect(lambda: self.send_command("TEST_ROT"))
        cp.btn_test_z.clicked.connect(lambda: self.send_command("TEST_Z"))

        # Movimientos parametrizados por ejes
        cp.btn_move_rot.clicked.connect(
            lambda: self.send_command(f"MOVE_ROT,{cp.spin_move_rot.value()}")
        )
        cp.btn_move_z.clicked.connect(
            lambda: self.send_command(f"MOVE_Z,{cp.spin_move_z.value()}")
        )

        # Importación, exportación y post-procesado
        cp.btn_open_ply.clicked.connect(self.import_ply)
        cp.btn_open_stl.clicked.connect(self.import_stl)
        cp.btn_export_ply.clicked.connect(self.export_to_ply)
        cp.btn_export_stl.clicked.connect(self.export_stl)
        cp.btn_post_process.clicked.connect(self.apply_post_processing)

    @Slot()
    def toggle_enable_theta(self):
        """Conmuta la energización del motor de rotación Theta."""
        self.theta_enabled = not self.theta_enabled
        state = 1 if self.theta_enabled else 0
        self.send_command(f"ENABLE_THETA,{state}")

    @Slot()
    def toggle_enable_z(self):
        """Conmuta la energización del motor de desplazamiento vertical Z."""
        self.z_enabled = not self.z_enabled
        state = 1 if self.z_enabled else 0
        self.send_command(f"ENABLE_Z,{state}")

    @Slot()
    def toggle_sensor_b_manual(self):
        """Conmuta el estado del Sensor B de forma manual y actualiza la etiqueta visual del botón."""
        self.sensor_b_enabled = not self.sensor_b_enabled
        state = 1 if self.sensor_b_enabled else 0
        self.send_command(f"ENABLE_SENSOR_B,{state}")
        
        status_text = "ACTIVADO" if self.sensor_b_enabled else "DESACTIVADO"
        self.control_panel.btn_toggle_sensor_b.setText(f"📡 Sensor B: {status_text}")
        
    @Slot()
    def reset_esp32_action(self):
        """Envía orden de reinicio al ESP32 y limpia los registros y nubes de puntos locales."""
        if self.serial_thread and self.serial_thread.isRunning():
            self.serial_thread.reset_esp32()
            self.point_cloud.clear()
            self.filtered_point_cloud.clear()
            self.lbl_points.setText("Puntos Capturados: 0")
            self.progress_bar.setValue(0)
            self.lbl_state.setText("Estado ESP32: REINICIANDO...")
            self.log_msg("⚠️ Reinicio ejecutado. Nube de puntos 3D reiniciada.")

    @Slot()
    def refresh_com_ports(self):
        """Busca y lista los puertos COM seriales disponibles en el sistema."""
        self.control_panel.combo_ports.clear()
        ports = serial.tools.list_ports.comports()
        if not ports:
            self.control_panel.combo_ports.addItem("Sin puertos disponibles")
            self.control_panel.btn_connect.setEnabled(False)
        else:
            for port in ports:
                self.control_panel.combo_ports.addItem(f"{port.device} - {port.description}")
            self.control_panel.btn_connect.setEnabled(True)
            self.log_msg(f"Puertos COM actualizados. ({len(ports)} detectados)")

    @Slot()
    def toggle_connection(self):
        """Inicia o detiene la conexión serial mediante el hilo independiente `SerialReaderThread`."""
        if self.serial_thread is None or not self.serial_thread.isRunning():
            selected_str = self.control_panel.combo_ports.currentText()
            port = selected_str.split(" - ")[0] if " - " in selected_str else selected_str
            baudrate = int(self.control_panel.combo_baud.currentText())

            self.serial_thread = SerialReaderThread(port, baudrate)
            self.serial_thread.connection_status.connect(self.on_connection_status_change)
            self.serial_thread.data_received.connect(self.handle_incoming_data)
            self.serial_thread.status_changed.connect(self.update_system_state)
            self.serial_thread.log_received.connect(self.log_msg)
            
            # Limpiar la referencia del hilo automáticamente al finalizar
            self.serial_thread.finished.connect(self.on_thread_finished)
            
            self.serial_thread.start()
        else:
            self.serial_thread.stop()

    @Slot()
    def on_thread_finished(self):
        """Slot ejecutado al detenerse por completo el hilo serie."""
        self.serial_thread = None
        self.log_msg("🧹 Referencia del hilo serie liberada correctamente.")

    @Slot(bool)
    def on_connection_status_change(self, is_connected: bool):
        """Actualiza el estado de la interfaz gráfica y habilita/deshabilita controles según la conexión."""
        cp = self.control_panel
        if is_connected:
            cp.btn_connect.setText("❌ Desconectar")
            for btn in cp.control_buttons:
                btn.setEnabled(True)
            self.lbl_state.setText("Estado: CONECTADO")
        else:
            cp.btn_connect.setText("🔌 Conectar")
            for btn in cp.control_buttons:
                btn.setEnabled(False)
            self.lbl_state.setText("Estado: DESCONECTADO")

    @Slot()
    def send_config(self):
        """Envía secuencialmente los parámetros de configuración geométrica al ESP32."""
        cp = self.control_panel
        
        angle = cp.spin_angle.value()
        z_step = cp.spin_zstep.value()
        height = cp.spin_height.value()
        z_offset = cp.spin_z_offset.value()

        # Envío escalonado con breves pausas para no saturar el buffer serie del microcontrolador
        self.send_command(f"SET_ANGLE,{angle}")
        QThread.msleep(50)
        
        self.send_command(f"SET_ZSTEP,{z_step}")
        QThread.msleep(50)
        
        self.send_command(f"SET_HEIGHT,{height}")
        QThread.msleep(50)

        self.send_command(f"SET_ZOFFSET,{z_offset}")
        
        self.log_msg(f"⚙️ Parámetros enviados: Ángulo={angle}°, Paso Z={z_step}mm, Altura={height}mm, Zoffset={z_offset}mm")

    def send_command(self, cmd: str):
        """Envía un comando de texto plano a través del hilo serie activo."""
        if self.serial_thread and self.serial_thread.isRunning():
            self.serial_thread.send_data(cmd)

    @Slot(float, float, float, float, float, int, int)
    def handle_incoming_data(self, z_a: float, z_b: float, angle: float, d1: float, d2: float, b1: int, b2: int):
        """Procesa las tramas de medición recibidas, calcula puntos cartesianos y actualiza contadores."""
        if not self.scan_timer.isActive():
            self.scan_timer.start()
            
        new_points = self.transformer.process_telemetry_frame(z_a, z_b, angle, d1, d2, b1, b2)
        
        if new_points:
            for pt in new_points:
                self.point_cloud.append(pt)
            
            # Activar bandera para actualización pendiente en el siguiente ciclo de render
            self.needs_render_update = True

        # Actualizar contador visual de puntos
        self.lbl_points.setText(f"Puntos Capturados: {len(self.point_cloud)}")

        # Cálculo dinámico de la barra de progreso considerando la altura y el offset base
        max_height = self.control_panel.spin_height.value()
        z_offset = self.control_panel.spin_z_offset.value()
        current_max_z = max(z_a, z_b)
        
        altura_util = max_height - z_offset
        if altura_util > 0:
            progress = int(min(max(0.0, (current_max_z - z_offset) / altura_util) * 100, 100))
        else:
            progress = 0
            
        self.progress_bar.setValue(progress)

        # Registro detallado en consola de los puntos adquiridos
        if len(new_points) > 0:
            msg_parts = []
            for i, pt in enumerate(new_points):
                sensor_name = "PtA" if i == 0 else "PtB"
                tag = " [BORDE]" if pt[3] == 1 else ""
                msg_parts.append(f"{sensor_name}{tag}: ({pt[0]:.1f}, {pt[1]:.1f}, {pt[2]:.1f})")
            self.log_msg(" | ".join(msg_parts))

    @Slot()
    def flush_render_buffer(self):
        """Ejecutado cada 200 ms (~5 Hz) para refrescar el visor 3D de forma eficiente sin congelar la GUI."""
        if self.needs_render_update and self.point_cloud:
            main_pts = [pt[:3] for pt in self.point_cloud]
            edge_pts = [pt[:3] for pt in self.point_cloud if len(pt) >= 4 and pt[3] == 1]

            self.viewer_3d.update_cloud_with_edges(main_pts, edge_pts)
            self.needs_render_update = False
            
    @Slot(str)
    def update_system_state(self, state_text: str):
        """Actualiza el estado reportado por el firmware del ESP32 en la interfaz."""
        self.lbl_state.setText(f"Estado ESP32: {state_text}")
        
        # Detener cronómetro y habilitar post-procesado al finalizar el escaneo
        if state_text.upper() in ["IDLE", "COMPLETE", "FINISH"] and self.scan_timer.isActive():
            self.scan_timer.stop()
            if len(self.point_cloud) > 0:
                self.control_panel.btn_post_process.setEnabled(True)
                self.log_msg("✨ Escaneo completo. Botón de post-procesado habilitado.")
                
    @Slot(str)
    def log_msg(self, text: str):
        """Añade un mensaje formateado a la consola de eventos de la interfaz."""
        self.log_console.append(f"> {text}")

    def closeEvent(self, event):
        """Intercepta el evento de cierre de la ventana para asegurar la finalización segura de hilos y workers."""
        # 1. Detener hilo serie
        if self.serial_thread and self.serial_thread.isRunning():
            self.log_msg("🛑 Cerrando hilo de comunicación serie...")
            self.serial_thread.stop()
            if not self.serial_thread.wait(1000):
                self.serial_thread.terminate()

        # 2. Esperar worker de STL si está activo
        if hasattr(self, 'stl_worker') and self.stl_worker and self.stl_worker.isRunning():
            self.log_msg("⏳ Esperando a que finalice el proceso STL en segundo plano...")
            self.stl_worker.quit()
            if not self.stl_worker.wait(2000):
                self.stl_worker.terminate()

        # 3. Esperar worker de post-procesado si está activo
        if hasattr(self, 'post_worker') and self.post_worker and self.post_worker.isRunning():
            self.log_msg("⏳ Esperando a que finalice el post-procesamiento 3D...")
            self.post_worker.quit()
            if not self.post_worker.wait(2000):
                self.post_worker.terminate()

        event.accept()

    @Slot()
    def export_to_ply(self):
        """Exporta la nube de puntos actual (original o filtrada) a formato PLY con metadatos de aristas."""
        cloud_to_export = self.filtered_point_cloud if self.filtered_point_cloud else self.point_cloud

        if not cloud_to_export:
            self.log_msg("⚠️ No hay puntos capturados para exportar.")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Nube de Puntos",
            "escaneo_3d.ply",
            "Archivos PLY (*.ply);;Todos los archivos (*.*)"
        )

        if not file_path:
            return

        if not file_path.endswith(".ply"):
            file_path += ".ply"

        num_points = len(cloud_to_export)

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write("ply\n")
                f.write("format ascii 1.0\n")
                f.write("comment Creado por Escanerg3D Control Panel con metadatos de aristas\n")
                f.write(f"element vertex {num_points}\n")
                f.write("property float x\n")
                f.write("property float y\n")
                f.write("property float z\n")
                f.write("property uchar is_edge\n")
                f.write("end_header\n")

                for pt in cloud_to_export:
                    is_e = 1 if len(pt) >= 4 and pt[3] == 1 else 0
                    f.write(f"{pt[0]:.3f} {pt[1]:.3f} {pt[2]:.3f} {is_e}\n")

            tipo_nube = "filtrada/optimizada" if self.filtered_point_cloud else "original"
            self.log_msg(f"💾 Nube de puntos {tipo_nube} exportada con éxito con aristas ({num_points} puntos) en: {file_path}")

        except Exception as e:
            self.log_msg(f"❌ Error al guardar el archivo PLY: {str(e)}")

    @Slot()
    def start_scan(self):
        """Sincroniza la configuración actual, reinicia contadores y envía la orden START al escáner."""
        if self.scan_timer.isActive():
            self.scan_timer.stop()
        self.elapsed_seconds = 0
        self.lbl_time.setText("Tiempo: 00:00")

        # Limpiar memorias y visores previos
        self.point_cloud.clear()
        self.filtered_point_cloud.clear()
        self.viewer_3d.clear()
        self.progress_bar.setValue(0)
        self.lbl_points.setText("Puntos Capturados: 0")

        # Enviar automáticamente parámetros actuales antes de iniciar
        cp = self.control_panel
        angle = cp.spin_angle.value()
        z_step = cp.spin_zstep.value()
        height = cp.spin_height.value()
        z_offset = cp.spin_z_offset.value()

        self.send_command(f"SET_ANGLE,{angle}")
        QThread.msleep(30)
        self.send_command(f"SET_ZSTEP,{z_step}")
        QThread.msleep(30)
        self.send_command(f"SET_HEIGHT,{height}")
        QThread.msleep(30)
        self.send_command(f"SET_ZOFFSET,{z_offset}")
        QThread.msleep(50)

        self.log_msg("🚀 Sincronizando configuración e iniciando nueva sesión de escaneo...")
        self.send_command("START")

    @Slot()
    def stop_scan(self):
        """Detiene el proceso de escaneo actual en curso."""
        if self.scan_timer.isActive():
            self.scan_timer.stop()
        self.send_command("STOP")
        self.log_msg("⏹️ Escaneo detenido por el usuario.")

    @Slot()
    def export_stl(self):
        """Inicia el hilo en segundo plano para generar y exportar la malla STL."""
        source_cloud = self.filtered_point_cloud if self.filtered_point_cloud else self.point_cloud

        if not source_cloud:
            self.log_msg("⚠️ No hay puntos capturados para exportar.")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, "Guardar archivo STL", "escaneo_3d.stl", "Archivos STL (*.stl)"
        )

        if not file_path:
            return

        if not file_path.lower().endswith(".stl"):
            file_path += ".stl"

        self.last_saved_stl_path = file_path

        tipo_nube = "filtrada/optimizada" if self.filtered_point_cloud else "original"
        self.log_msg(f"⏳ Generando malla 3D con protección de aristas usando la nube {tipo_nube} ({len(source_cloud)} puntos)...")
        self.control_panel.btn_export_stl.setEnabled(False)

        # Lanzar worker de STL en hilo independiente
        self.stl_worker = STLWorkerThread(source_cloud, file_path)
        self.stl_worker.finished_signal.connect(self.on_stl_export_finished)
        self.stl_worker.start()

    @Slot(bool, str, object)
    def on_stl_export_finished(self, success: bool, message: str, mesh_generada):
        """Slot ejecutado al finalizar la reconstrucción y exportación de la malla STL."""
        self.control_panel.btn_export_stl.setEnabled(True)
        self.log_msg(message)
        
        if success:
            try:
                self.viewer_3d.clear()
                self.viewer_3d.update_mesh_safe(mesh_generada)
                self.lbl_points.setText(f"Caras Triangulares: {mesh_generada.n_cells}")
                self.log_msg("🖥️ Modelo STL renderizado en pantalla con éxito.")
            except Exception as e:
                self.log_msg(f"⚠️ Error al renderizar el STL en pantalla: {str(e)}")
        else:
            self.log_msg(f"❌ Error crítico en worker STL: {message}")

    @Slot()
    def import_ply(self):
        """Abre y carga un archivo PLY externo con metadatos de aristas, visualizándolo en el visor 3D."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir Nube de Puntos PLY",
            "",
            "Archivos PLY (*.ply);;Todos los archivos (*.*)"
        )

        if not file_path:
            return

        try:
            self.log_msg(f"⏳ Cargando archivo PLY desde: {file_path}")
            mesh_data = pv.read(file_path)

            if mesh_data.n_points == 0:
                self.log_msg("⚠️ El archivo PLY seleccionado no contiene puntos válidos.")
                return

            # Limpiar estados previos
            self.point_cloud.clear()
            self.filtered_point_cloud.clear()

            raw_points = mesh_data.points
            
            # Verificar existencia de la propiedad 'is_edge'
            edge_flags = None
            if "is_edge" in mesh_data.point_data:
                edge_flags = mesh_data.point_data["is_edge"]

            # Poblar nube local con tuplas de 4 elementos (x, y, z, is_edge)
            for i, pt in enumerate(raw_points):
                x, y, z = float(pt[0]), float(pt[1]), float(pt[2])
                is_e = int(edge_flags[i]) if edge_flags is not None and i < len(edge_flags) else 0
                self.point_cloud.append((x, y, z, is_e))

            main_pts = [pt[:3] for pt in self.point_cloud]
            edge_pts = [pt[:3] for pt in self.point_cloud if len(pt) >= 4 and pt[3] == 1]

            self.viewer_3d.clear()
            self.viewer_3d.update_cloud_with_edges(main_pts, edge_pts)
            
            self.lbl_points.setText(f"Puntos Capturados: {len(self.point_cloud)}")
            self.progress_bar.setValue(0)

            if len(self.point_cloud) > 0:
                self.control_panel.btn_post_process.setEnabled(True)

            self.log_msg(f"📂 Archivo PLY cargado exitosamente ({len(self.point_cloud)} puntos, {len(edge_pts)} aristas detectadas).")

        except Exception as e:
            self.log_msg(f"❌ Error al abrir el archivo PLY: {str(e)}")

    @Slot()
    def import_stl(self):
        """Abre un archivo STL existente y lo visualiza como una superficie 3D sólida en el visor."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir Modelo 3D STL",
            "",
            "Archivos STL (*.stl);;Todos los archivos (*.*)"
        )

        if not file_path:
            return

        try:
            self.log_msg(f"⏳ Cargando modelo STL desde: {file_path}")
            mesh = pv.read(file_path)

            if mesh.n_points == 0:
                self.log_msg("⚠️ El archivo STL no contiene vértices o geometría válida.")
                return

            self.viewer_3d.update_mesh(mesh)
            self.lbl_points.setText(f"Caras Triangulares: {mesh.n_cells}")
            self.progress_bar.setValue(100)

            self.log_msg(f"🎲 Modelo STL cargado exitosamente ({mesh.n_faces} triángulos / {mesh.n_points} vértices).")

        except Exception as e:
            self.log_msg(f"❌ Error al abrir el archivo STL: {str(e)}")

    @Slot()
    def update_scan_time(self):
        """Incrementa el contador de tiempo transcurrido y actualiza la etiqueta en formato MM:SS."""
        self.elapsed_seconds += 1
        minutes = self.elapsed_seconds // 60
        seconds = self.elapsed_seconds % 60
        self.lbl_time.setText(f"Tiempo: {minutes:02d}:{seconds:02d}")

    @Slot()
    def apply_post_processing(self):
        """Inicia el hilo en segundo plano para aplicar el filtrado vectorial y suavizado con protección de aristas."""
        if not self.point_cloud:
            self.log_msg("⚠️ No hay puntos capturados para filtrar.")
            return

        angle_step = self.control_panel.spin_angle.value()
        z_step = self.control_panel.spin_zstep.value()

        self.log_msg(f"⏳ Aplicando filtrado vectorial con protección de aristas (Paso Z: {z_step}mm, Paso Theta: {angle_step}°)...")
        self.control_panel.btn_post_process.setEnabled(False)

        # Lanzar worker de post-procesamiento
        self.post_worker = PostProcessWorkerThread(self.point_cloud, angle_step=angle_step, z_step=z_step)
        self.post_worker.finished_signal.connect(self.on_post_processing_finished)
        self.post_worker.start()

    @Slot(bool, list, str)
    def on_post_processing_finished(self, success: bool, filtered_points: list, message: str):
        """Slot ejecutado al finalizar el filtrado de la nube de puntos en segundo plano."""
        self.control_panel.btn_post_process.setEnabled(True)
        self.log_msg(message)

        if success and filtered_points:
            self.filtered_point_cloud = filtered_points

            # Actualizar el visor 3D con la nueva nube optimizada
            self.viewer_3d.clear()
            self.viewer_3d.update_cloud(self.filtered_point_cloud)

            self.lbl_points.setText(f"Puntos Filtrados: {len(self.filtered_point_cloud)}")