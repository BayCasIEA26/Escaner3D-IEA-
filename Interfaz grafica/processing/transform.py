# ============================================================
# TRANSFORMACIÓN DE COORDENADAS DE LECTURAS A 3D — transform.py
# Propósito: Convertir las distancias medidas por los sensores en
#            coordenadas cartesianas (X, Y, Z) a partir de la geometría
#            del sistema: radio fijo, ángulo de rotación y desfase vertical.
# ============================================================

# Funciones trigonométricas para conversión angular
import math
# Definición de tipos para documentación de interfaz
from typing import Tuple, List


class CoordinateTransformer:
    """
    Clase encargada de convertir las lecturas de los sensores en coordenadas 3D (X, Y, Z).
    
    Parámetros geométricos del sistema:
        r_zero: Distancia fija desde el centro de rotación hasta cada sensor (mm).
        Ambos sensores comparten el mismo ángulo azimutal.
        Desfase vertical de 11 mm entre sensores => captura de 2 capas simultáneas.
    """

    def __init__(self, r_zero: float = 103.6): 
        """
        Inicializar convertidor con radio base.
        """
        self.r_zero = r_zero  # Distancia centro => sensor en milímetros

    def set_r_zero(self, r_zero: float):
        """Actualizar el radio base en tiempo de ejecución tras recalibración."""
        self.r_zero = r_zero

    def cylindrical_to_cartesian(self, distance: float, angle_deg: float, z_height: float) -> Tuple[float, float, float]:
        """
        Convertir una lectura individual a coordenadas cartesianas.
        
        Lógica geométrica:
            r_efectivo = r_base - distancia_medida
            La medición se realiza hacia adentro, por lo que el radio
            disminuye cuando el objeto está más cerca del sensor.
        """
        # Radio efectivo desde el eje central hasta la superficie del objeto
        r = self.r_zero - distance

        # Convertir ángulo de rotación a radianes
        angle_rad = math.radians(angle_deg)

        # Proyección sobre plano XY
        x = r * math.cos(angle_rad)
        y = r * math.sin(angle_rad)
        # Altura Z directamente de la lectura
        z = z_height

        # Redondear a 3 decimales para reducir tamaño de datos
        return round(x, 3), round(y, 3), round(z, 3)

    def process_telemetry_frame(self, z_a: float, z_b: float, angle: float, d1: float, d2: float, b1: int = 0, b2: int = 0) -> List[Tuple[float, float, float, int]]:
        """
        Procesar una trama completa de escaneo: ambos sensores en la misma posición angular.
        Valida que la distancia medida esté dentro del rango físico del sistema.
        
        Parámetros:
            z_a, z_b   : Alturas absolutas para cada sensor (desfase de 11 mm aplicado antes)
            angle       : Ángulo de rotación actual en grados
            d1, d2      : Distancias medidas por Sensor A y Sensor B
            b1, b2      : Bandera opcional de detección de borde/esquina (0=no, 1=sí)
        
        Devuelve:
            Lista de puntos válidos: [(X, Y, Z, es_borde), ...]
        """
        points = []

        # --- Procesar Sensor A ---
        # Rango válido: mayor que cero y menor que el radio total del sistema
        if 0 < d1 <= self.r_zero:
            x, y, z = self.cylindrical_to_cartesian(distance=d1, angle_deg=angle, z_height=z_a)
            points.append((x, y, z, b1))

        # --- Procesar Sensor B ---
        if 0 < d2 <= self.r_zero:
            x, y, z = self.cylindrical_to_cartesian(distance=d2, angle_deg=angle, z_height=z_b)
            points.append((x, y, z, b2))

        return points
