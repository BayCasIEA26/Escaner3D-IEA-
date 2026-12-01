# ============================================================
# FILTRADO Y OPTIMIZACIÓN DE NUBE DE PUNTOS — post_worker.py
# Propósito: Hilo en segundo plano que mejora la calidad de la nube
#            de puntos: convierte a coordenadas cilíndricas,
#            promedia lecturas repetidas, rellena huecos,
#            elimina ruido y protege bordes identificados.
# ============================================================

# Operaciones numéricas y matriciales
import numpy as np
# Ejecución en segundo plano con notificación a la interfaz
from PySide6.QtCore import QThread, Signal
# Filtro de mediana para supresión de ruido
from scipy.ndimage import median_filter
# Convolución ponderada para relleno de huecos
from scipy.signal import convolve2d


class PostProcessWorkerThread(QThread):
    """
    Hilo dedicado al post-procesado de la nube de puntos escaneada.
    Trabaja en coordenadas cilíndricas para aprovechar la estructura
    de barrido del escáner, preserva esquinas/bordes detectados y
    devuelve una malla limpia lista para exportar.
    """
    # Señal de finalización: (éxito, lista_de_puntos, mensaje)
    finished_signal = Signal(bool, list, str)

    def __init__(self, point_cloud: list, angle_step: float = 1.0, z_step: float = 1.0, r_zero: float = 200.0):
        """
        Recibir la nube original y los parámetros de escaneo antes de iniciar.
        point_cloud: Lista de tuplas (x, y, z) o (x, y, z, es_borde)
        angle_step: Paso angular entre lecturas (grados)
        z_step: Paso vertical entre capas (milímetros)
        r_zero: Radio de referencia (no se usa internamente, conservado por compatibilidad)
        """
        super().__init__()
        self.point_cloud = point_cloud
        self.angle_step = angle_step
        self.z_step = z_step
        self.r_zero = r_zero

    def run(self):
        """Ejecutar toda la cadena de filtrado al arrancar el hilo."""
        try:
            # --- VALIDACIÓN INICIAL ---
            if not self.point_cloud:
                raise ValueError("La nube de puntos está vacía.")
            
            # Convertir lista a arreglo NumPy para procesamiento vectorizado
            raw_data = np.array(self.point_cloud, dtype=np.float64)
            
            # Separar coordenadas espaciales y bandera de borde (si existe)
            x, y, z = raw_data[:, 0], raw_data[:, 1], raw_data[:, 2]
            edges = raw_data[:, 3] if raw_data.shape[1] >= 4 else np.zeros_like(x)

            # --- CONVERSIÓN A COORDENADAS CILÍNDRICAS ---
            # r: distancia desde el eje central
            r = np.hypot(x, y)
            # theta: ángulo alrededor del eje Z (0° a 360°)
            theta = np.degrees(np.arctan2(y, x)) % 360.0

            angle_step = self.angle_step
            z_step = self.z_step
            
            # --- MAPEAR PUNTOS A GRILLA REGULAR ---
            # Índice angular según paso configurado
            theta_idx = np.round(theta / angle_step).astype(int)
            # Índice vertical relativo a la base
            z_min = z.min()
            z_idx = np.round((z - z_min) / z_step).astype(int)
            
            # Dimensiones de la grilla
            n_z = int(z_idx.max() + 1)
            n_theta = int(round(360.0 / angle_step))
            
            # Asegurar que ningún índice quede fuera de los límites
            theta_idx = np.clip(theta_idx, 0, n_theta - 1)

            # --- ACUMULAR LECTURAS Y CALCULAR MEDIANA POR CELDA ---
            # Usamos lista de valores y mediana: mucho más robusto contra lecturas altas atípicas
            from collections import defaultdict
            cell_values = defaultdict(list)  # Almacena TODAS las lecturas de cada celda
            grid_edge = np.zeros((n_z, n_theta), dtype=bool)

            for ri, ti, zi, ei in zip(r, theta_idx, z_idx, edges):
                if 0 <= zi < n_z and 0 <= ti < n_theta:
                    if ri > 0:
                        cell_values[(zi, ti)].append(ri)  # Guardar cada lectura, no solo sumar
                    if ei == 1:
                        grid_edge[zi, ti] = True

            # Calcular MEDIANA en lugar de promedio
            grid_r = np.full((n_z, n_theta), np.nan, dtype=np.float32)
            for (zi, ti), valores in cell_values.items():
                grid_r[zi, ti] = np.median(valores)  # ← Mediana = valor del medio, inmune a valores extremos

            mask_valid = ~np.isnan(grid_r)
            
            # --- RELLENO INTELIGENTE DE HUECOS ---
            # Promediar solo celdas válidas vecinas (no sesgar con ceros)
            grid_smooth = np.copy(grid_r)
            if np.any(mask_valid):
                filled = np.copy(grid_r)
                # Hasta 2 pasadas para cerrar huecos pequeños
                for _ in range(1):
                    nan_mask = np.isnan(filled)
                    if not np.any(nan_mask): 
                        break  # Terminar si no queda nada por rellenar
                    
                    # Promedio ponderado real: suma de valores / cantidad de celdas válidas
                    valid_mask_float = mask_valid.astype(float)
                    kernel = np.ones((3, 3))
                    
                    sum_vals = convolve2d(np.nan_to_num(filled), kernel, mode='same', boundary='symm')
                    sum_weights = convolve2d(valid_mask_float, kernel, mode='same', boundary='symm')
                    
                    with np.errstate(invalid='ignore', divide='ignore'):
                        avg = sum_vals / sum_weights
                        
                    filled[nan_mask] = avg[nan_mask]
                grid_smooth = filled
            
            # --- FILTRO DE MEDIANA SUPRESIÓN DE RUIDO ---
            # Aplicar filtro preservando continuidad circular en eje theta (0° = 360°)
            pad = np.pad(grid_smooth, ((0, 0), (1, 1)), mode='wrap')
            filtered_grid = median_filter(pad, size=3, mode='nearest')[:, 1:-1]
            
            # --- PROTECCIÓN DE BORDES ---
            # Restaurar valor original en celdas identificadas como arista (evita redondez artificial)
            filtered_grid[grid_edge] = grid_r[grid_edge]
            filtered_grid[~mask_valid] = np.nan  # Restaurar huecos reales no rellenables

            # --- RECONSTRUCCIÓN DE NUBE FILTRADA EN COORDENADAS CARTESIANAS ---
            filtered_points = []
            z_values = z_min + np.arange(n_z) * z_step
            theta_values = np.arange(n_theta) * angle_step
            
            for zi in range(n_z):
                for ti in range(n_theta):
                    val_r = filtered_grid[zi, ti]
                    if not np.isnan(val_r) and val_r > 1.0:  # Excluir celdas vacías y ruido cercano al centro
                        ang = np.radians(theta_values[ti])
                        px = val_r * np.cos(ang)
                        py = val_r * np.sin(ang)
                        pz = z_values[zi]
                        is_e = 1 if grid_edge[zi, ti] else 0
                        filtered_points.append((round(px, 3), round(py, 3), round(pz, 3), is_e))
            
            # --- NOTIFICAR RESULTADO ---
            n_aristas = np.sum(grid_edge)
            msg = (f"✨ Post-procesado completado: {len(self.point_cloud)} → {len(filtered_points)} puntos. "
                   f"🛡️ Aristas protegidas: {n_aristas} | Resolución (Z: {z_step}mm, θ: {angle_step}°).")
            self.finished_signal.emit(True, filtered_points, msg)

        except Exception as e:
            self.finished_signal.emit(False, [], f"❌ Error en post-procesado: {str(e)}")