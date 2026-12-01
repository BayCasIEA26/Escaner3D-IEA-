# ====================**=========================================================
# MÓDULO DE PROCESAMIENTO Y TRANSFORMACIÓN DE COORDENADAS — processing/__init__.py
#
# Propósito: Archivo de inicialización que convierte la carpeta 'processing'
# en un paquete reconocible e importable de Python.
#
# Contenido del paquete:
#   • transform.py      => Conversión de lecturas a coordenadas 3D cartesianas
#   • post_worker.py    => Filtrado, relleno de huecos y optimización de nube
#   • stl_worker.py     => Reconstrucción de malla sólida y exportación STL
#
# Funcionalidad: Permite importar componentes con sintaxis estructurada:
#   from processing.transform import CoordinateTransformer
#   from processing.post_worker import PostProcessWorkerThread
#   from processing.stl_worker import STLWorkerThread
# =============================================================================