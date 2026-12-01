# ============================================================
# PANEL DE CONTROL LATERAL DE LA INTERFAZ — control_panel.py
# Propósito: Construir el menú de mandos organizado en pestañas:
#            conexión, parámetros de escaneo, control manual,
#            exportación y post-procesado. Todo diseñado para
#            mostrarse correctamente en pantallas de cualquier tamaño.
# ============================================================

# Componentes de interfaz gráfica utilizados en este panel
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QGroupBox, QFormLayout, QComboBox,
    QPushButton, QDoubleSpinBox, QGridLayout, QTabWidget, QHBoxLayout,
    QScrollArea, QFrame, QSizePolicy
)
# Constantes de alineación y comportamiento
from PySide6.QtCore import Qt


class ControlPanelWidget(QWidget):
    """
    Panel lateral izquierdo organizado en pestañas para controlar el escáner 3D.
    Cada pestaña va dentro de un área con scroll para que los botones nunca
    se compriman ni se recorten en pantallas de poca altura.
    """

    def __init__(self, parent=None):
        """Inicializar el panel y construir todos sus elementos gráficos."""
        super().__init__(parent)
        self.setup_ui()


    def _wrap_in_scroll(self, content: QWidget) -> QScrollArea:
        """
        Envolver un contenido en un área con desplazamiento vertical.
        Esto permite que en pantallas bajas se deslice el panel en lugar
        de recortar controles o hacerlos inaccesibles.
        """
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)          # El interior se adapta al área visible
        scroll.setFrameShape(QFrame.NoFrame)     # Sin borde exterior
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)  # Solo desplazamiento vertical
        scroll.setWidget(content)                # Insertar el contenido dentro del área
        return scroll


    def setup_ui(self):
        """Crear y ordenar todos los controles del panel."""
        # Distribución principal vertical sin márgenes externos
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # ---------------------------------------------------------------------
        # SECCIÓN SUPERIOR: CONEXIÓN AL PUERTO SERIE
        # ---------------------------------------------------------------------
        group_connection = QGroupBox("1. Conexión Serie")
        layout_conn = QFormLayout()

        # Selección de puerto disponible
        self.combo_ports = QComboBox()
        self.btn_refresh = QPushButton("🔄 Actualizar Puertos")

        # Selección de velocidad de transmisión
        self.combo_baud = QComboBox()
        self.combo_baud.addItems(["9600", "57600", "115200"])
        self.combo_baud.setCurrentText("115200")  # Velocidad predeterminada

        # Botón de conexión/desconexión
        self.btn_connect = QPushButton("🔌 Conectar")

        # Ordenar elementos en el formulario
        layout_conn.addRow("Puerto COM:", self.combo_ports)
        layout_conn.addRow(self.btn_refresh)
        layout_conn.addRow("Baudrate:", self.combo_baud)
        layout_conn.addRow(self.btn_connect)
        group_connection.setLayout(layout_conn)

        main_layout.addWidget(group_connection)

        # ---------------------------------------------------------------------
        # CONTENEDOR DE PESTAÑAS
        # ---------------------------------------------------------------------
        self.tabs = QTabWidget()
        tab_auto = QWidget()    # Pestaña de escaneo automático
        tab_manual = QWidget()  # Pestaña de control manual y diagnóstico

        # Cada pestaña se envuelve con barra de desplazamiento
        self.tabs.addTab(self._wrap_in_scroll(tab_auto), " Escaneo ")
        self.tabs.addTab(self._wrap_in_scroll(tab_manual), " Manual / Test ")

        main_layout.addWidget(self.tabs)

        # =====================================================================
        # PESTAÑA 1: ESCANEO AUTOMÁTICO
        # =====================================================================
        layout_auto = QVBoxLayout(tab_auto)

        # -- Grupo: Parámetros que definen la geometría del escaneo --
        group_config = QGroupBox("Parámetros de Escaneo")
        layout_config = QFormLayout()

        self.spin_angle = QDoubleSpinBox()
        self.spin_angle.setRange(0.1, 360.0)   # Paso angular mínimo 0.1°, máximo vuelta completa
        self.spin_angle.setValue(1.0)          # Valor por defecto
        self.spin_angle.setSuffix(" °")

        self.spin_zstep = QDoubleSpinBox()
        self.spin_zstep.setRange(0.1, 50.0)    # Avance vertical por capa
        self.spin_zstep.setValue(1.0)
        self.spin_zstep.setSuffix(" mm")

        self.spin_height = QDoubleSpinBox()
        self.spin_height.setRange(1.0, 200.0)  # Altura total del objeto a escanear
        self.spin_height.setValue(100.0)
        self.spin_height.setSuffix(" mm")

        self.spin_z_offset = QDoubleSpinBox()
        self.spin_z_offset.setRange(0.0, 100.0)  # Altura del soporte/base física
        self.spin_z_offset.setValue(0.0)
        self.spin_z_offset.setSuffix(" mm")

        self.btn_send_config = QPushButton("⚙️ Enviar Configuración")
        self.btn_send_config.setEnabled(False)  # Activo solo tras conectar

        layout_config.addRow("Paso Angular:", self.spin_angle)
        layout_config.addRow("Paso Z:", self.spin_zstep)
        layout_config.addRow("Altura Obj. (Máx):", self.spin_height)
        layout_config.addRow("Offset Base (Z):", self.spin_z_offset)
        layout_config.addRow(self.btn_send_config)
        group_config.setLayout(layout_config)

        # -- Grupo: Comandos de inicio, pausa y detención --
        group_scan_ctrl = QGroupBox("Comandos Principales")
        grid_scan = QGridLayout()

        self.btn_start = QPushButton("▶️ START")
        self.btn_pause = QPushButton("⏸️ PAUSE")
        self.btn_resume = QPushButton("⏯️ RESUME")
        self.btn_stop = QPushButton("⏹️ STOP")
        self.btn_home = QPushButton("🏠 HOME Z")
        self.btn_test_sensor = QPushButton("🧪 TEST SENSORS")

        grid_scan.addWidget(self.btn_start, 0, 0)
        grid_scan.addWidget(self.btn_pause, 0, 1)
        grid_scan.addWidget(self.btn_resume, 1, 0)
        grid_scan.addWidget(self.btn_stop, 1, 1)
        grid_scan.addWidget(self.btn_home, 2, 0)
        grid_scan.addWidget(self.btn_test_sensor, 2, 1)
        group_scan_ctrl.setLayout(grid_scan)

        # -- Grupo: Guardado y apertura de archivos --
        group_export = QGroupBox("Archivos / Exportación")
        layout_export = QVBoxLayout()

        self.btn_open_ply = QPushButton("📂 Abrir .PLY")
        self.btn_open_ply.setStyleSheet("background-color: #d97706; color: #ffffff; font-weight: bold; padding: 4px;")

        self.btn_open_stl = QPushButton("📂 Abrir .STL")
        self.btn_open_stl.setStyleSheet("background-color: #6d28d9; color: #ffffff; font-weight: bold; padding: 4px;")

        self.btn_export_ply = QPushButton("💾 Guardar .PLY")
        self.btn_export_ply.setStyleSheet("background-color: #1e7e34; color: #ffffff; font-weight: bold; padding: 4px;")

        self.btn_export_stl = QPushButton("🎲 Guardar .STL")
        self.btn_export_stl.setStyleSheet("background-color: #1565c0; color: white; font-weight: bold; padding: 4px;")

        layout_export.addWidget(self.btn_open_ply)
        layout_export.addWidget(self.btn_open_stl)
        layout_export.addWidget(self.btn_export_ply)
        layout_export.addWidget(self.btn_export_stl)
        group_export.setLayout(layout_export)

        # -- Grupo: Mejora de la nube de puntos --
        group_post = QGroupBox("Post-Procesado 3D")
        layout_post = QVBoxLayout()

        self.btn_post_process = QPushButton("✨ Aplicar Post-procesado")
        self.btn_post_process.setStyleSheet("background-color: #b45309; color: #ffffff; font-weight: bold; padding: 4px;")
        self.btn_post_process.setEnabled(False)

        layout_post.addWidget(self.btn_post_process)
        group_post.setLayout(layout_post)

        # Ensamblar pestaña de escaneo
        layout_auto.addWidget(group_config)
        layout_auto.addWidget(group_scan_ctrl)
        layout_auto.addWidget(group_export)
        layout_auto.addWidget(group_post)
        layout_auto.addStretch()  # Empuja todo hacia arriba

        # =====================================================================
        # PESTAÑA 2: CONTROL MANUAL Y DIAGNÓSTICO
        # =====================================================================
        layout_manual = QVBoxLayout(tab_manual)

        # -- Grupo: Comprobación de comunicación --
        group_diag = QGroupBox("Diagnóstico y Estado")
        grid_diag = QGridLayout()

        self.btn_ping = QPushButton("📡 PING")
        self.btn_status = QPushButton("📊 STATUS")
        self.btn_get_config = QPushButton("📋 GET_CONFIG")

        self.btn_reset_esp = QPushButton("🔴 RESET ESP32")
        self.btn_reset_esp.setStyleSheet("background-color: #721c24; color: #ffffff; font-weight: bold;")

        grid_diag.addWidget(self.btn_ping, 0, 0)
        grid_diag.addWidget(self.btn_status, 0, 1)
        grid_diag.addWidget(self.btn_get_config, 1, 0)
        grid_diag.addWidget(self.btn_reset_esp, 1, 1)
        group_diag.setLayout(grid_diag)

        # -- Grupo: Activación/desactivación de motores --
        group_enable = QGroupBox("Estado de Drivers (Enable)")
        grid_enable = QGridLayout()

        self.btn_enable_theta = QPushButton("⚡ Toggle Driver θ")
        self.btn_enable_z = QPushButton("⚡ Toggle Driver Z")
        self.btn_toggle_sensor_b = QPushButton("📡 Toggle Sensor B")

        grid_enable.addWidget(self.btn_enable_theta, 0, 0)
        grid_enable.addWidget(self.btn_enable_z, 0, 1)
        grid_enable.addWidget(self.btn_toggle_sensor_b, 1, 0, 1, 2)
        group_enable.setLayout(grid_enable)

        # -- Grupo: Movimiento manual de ejes --
        group_move = QGroupBox("Movimiento Manual y Pruebas")
        layout_move = QVBoxLayout()

        layout_test_m = QHBoxLayout()
        self.btn_test_rot = QPushButton("🔄 Test Rotación")
        self.btn_test_z = QPushButton("↕️ Test Eje Z")
        layout_test_m.addWidget(self.btn_test_rot)
        layout_test_m.addWidget(self.btn_test_z)

        form_manual = QFormLayout()

        self.spin_move_rot = QDoubleSpinBox()
        self.spin_move_rot.setRange(-360.0, 360.0)  # Giros en ambos sentidos
        self.spin_move_rot.setValue(45.0)
        self.spin_move_rot.setSuffix(" °")
        self.btn_move_rot = QPushButton("Mover θ")

        layout_move_rot = QHBoxLayout()
        layout_move_rot.addWidget(self.spin_move_rot)
        layout_move_rot.addWidget(self.btn_move_rot)

        self.spin_move_z = QDoubleSpinBox()
        self.spin_move_z.setRange(-200.0, 200.0)     # Subida y bajada
        self.spin_move_z.setValue(10.0)
        self.spin_move_z.setSuffix(" mm")
        self.btn_move_z = QPushButton("Mover Z")

        layout_move_z = QHBoxLayout()
        layout_move_z.addWidget(self.spin_move_z)
        layout_move_z.addWidget(self.btn_move_z)

        form_manual.addRow("Mover Rotación:", layout_move_rot)
        form_manual.addRow("Mover Eje Z:", layout_move_z)

        layout_move.addLayout(layout_test_m)
        layout_move.addLayout(form_manual)
        group_move.setLayout(layout_move)

        # Ensamblar pestaña de control manual
        layout_manual.addWidget(group_diag)
        layout_manual.addWidget(group_enable)
        layout_manual.addWidget(group_move)
        layout_manual.addStretch()

        # ---------------------------------------------------------------------
        # LISTA DE BOTONES DESACTIVADOS HASTA CONEXIÓN
        # Todos estos controles se habilitan solo cuando el puerto serie está abierto
        # ---------------------------------------------------------------------
        self.control_buttons = [
            self.btn_start, self.btn_pause, self.btn_resume, self.btn_stop,
            self.btn_home, self.btn_test_sensor, self.btn_send_config,
            self.btn_ping, self.btn_status, self.btn_get_config, self.btn_reset_esp,
            self.btn_enable_theta, self.btn_enable_z, self.btn_toggle_sensor_b,
            self.btn_test_rot, self.btn_test_z, self.btn_move_rot, self.btn_move_z,
            self.btn_post_process
        ]

        for btn in self.control_buttons:
            btn.setEnabled(False)

        # ---------------------------------------------------------------------
        # ASEGURAR TAMAÑO MÍNIMO DE BOTONES
        # Evita que Qt los comprima o recorte en pantallas pequeñas
        # ---------------------------------------------------------------------
        for btn in self.findChildren(QPushButton):
            btn.setMinimumHeight(32)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)