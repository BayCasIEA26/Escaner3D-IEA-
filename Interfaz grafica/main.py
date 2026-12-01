# ============================================================
# PUNTO DE ENTRADA DE LA APLICACIÓN — main.py
# Proyecto: Interfaz Gráfica para Escáner 3D
# Autor: Univ. Bayron Ariel Surco Castro
# Propósito: Inicializar el entorno de la interfaz gráfica,
#            crear la ventana principal y mantener la aplicación
#            en ejecución hasta que el usuario la cierre.
# ============================================================

# Módulo del sistema: proporciona acceso a los argumentos de la línea de comandos
# y gestiona la salida del programa al finalizar
import sys

# Componente base de PySide6: administra la configuración global, los eventos
# y el ciclo de vida completo de la aplicación gráfica
from PySide6.QtWidgets import QApplication

# Clase de la ventana principal definida en el paquete 'gui'
from gui.main_window import MainWindow


def main():
    """
    Punto de entrada general de la aplicación Python.
    Inicializa la instancia global de PySide6 y ejecuta la ventana principal.
    """
    # Crea la instancia única de la aplicación gráfica, pasando los argumentos
    # del sistema para que el marco de trabajo los procese
    app = QApplication(sys.argv)
    
    # Instancia el objeto de la ventana principal, donde se definen todos
    # los controles, gráficos y conexiones del escáner
    window = MainWindow()
    
    # Muestra la ventana en pantalla
    window.show()
    
    # Inicia el bucle de eventos: queda a la espera de acciones del usuario
    # hasta cerrar la ventana, momento en que devuelve el código de salida
    sys.exit(app.exec())


# Bloque de ejecución directa: se llama a la función principal solo cuando
# este archivo se ejecuta directamente, no si se importa desde otro script
if __name__ == "__main__":
    main()