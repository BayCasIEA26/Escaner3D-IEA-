# ============================================================
# GENERACIÓN DE MALLA STL DESDE NUBE DE PUNTOS — stl_worker.py
# Propósito: Hilo en segundo plano que convierte una nube de puntos
#            cruda en un modelo sólido STL mediante reconstrucción
#            por método Poisson, limpieza, cierre de tapas y suavizado.
# ============================================================

# Operaciones numéricas y matriciales
import numpy as np
# Procesamiento de nubes de puntos y mallas
import open3d as o3d
# Exportación y limpieza final del modelo
import pyvista as pv
# Hilos y señales para ejecución en segundo plano sin bloquear la GUI
from PySide6.QtCore import QThread, Signal, QObject


def calcular_distancia_promedio(pcd, k_vecinos=10):
    """
    Calcular la distancia media entre cada punto y sus vecinos cercanos.
    Se muestrea un subconjunto representativo para acelerar el cálculo.
    Devuelve un valor de respaldo si la nube es muy pequeña.
    """
    puntos = np.asarray(pcd.points)
    if len(puntos) <= k_vecinos:
        return 1.5  # Valor por defecto cuando no hay suficientes puntos
    
    # Estructura de búsqueda espacial eficiente
    kdtree = o3d.geometry.KDTreeFlann(pcd)
    distancias = []
    
    # Muestreo: procesar cada N puntos para reducir tiempo de cálculo
    paso = max(1, len(puntos) // 500)
    for i in range(0, len(puntos), paso):
        # Buscar k+1 vecinos e ignorar el primero (el punto consigo mismo)
        _, _, d = kdtree.search_knn_vector_3d(puntos[i], k_vecinos + 1)
        distancias.extend(np.sqrt(d[1:]))
    
    # Promedio de distancias o valor por defecto
    return np.mean(distancias) if distancias else 1.5


class STLWorkerSignals(QObject):
    """
    Conjunto de señales para comunicar el hilo de procesamiento con la interfaz.
    Devuelve: éxito/fracaso, mensaje descriptivo y el objeto malla generado.
    """
    finished = Signal(bool, str, object)

    
class STLWorkerThread(QThread):
    """
    Hilo en segundo plano que ejecuta toda la cadena de reconstrucción:
    validación => filtrado => normales => Poisson => limpieza => cierre =>
    suavizado adaptativo => exportación STL.
    """
    
    def __init__(self, point_cloud: list, file_path: str):
        """Recibir la nube de puntos y la ruta de destino antes de iniciar."""
        super().__init__()
        self.point_cloud = point_cloud  # Acepta tuplas con o sin metadatos de borde
        self.file_path = file_path
        self.signals = STLWorkerSignals()
        self.finished_signal = self.signals.finished

    def run(self):
        """Método principal ejecutado al iniciar el hilo."""
        try:
            # --- PASO 1: CARGA Y VALIDACIÓN DE DATOS ---
            raw_data = np.array(self.point_cloud, dtype=np.float64)
            if raw_data.size == 0:
                raise ValueError("La nube de puntos está vacía.")
            
            # Separar coordenadas espaciales y bandera de aristas (si existe)
            coords = raw_data[:, :3]
            edges_flag = raw_data[:, 3] if raw_data.shape[1] >= 4 else np.zeros(len(raw_data))
            
            # Verificar que la altura escaneada sea suficiente para formar volumen
            z_min, z_max = coords[:, 2].min(), coords[:, 2].max()
            altura = z_max - z_min
            if altura < 5.0:
                raise ValueError(f"Altura insuficiente ({altura:.1f} mm). No se puede generar malla.")
            
            # --- PASO 2: CONVERTIR A FORMATO DE PROCESAMIENTO ---
            pcd = o3d.geometry.PointCloud()
            pcd.points = o3d.utility.Vector3dVector(coords)
            
            # --- PASO 3: REDUCCIÓN DE DENSIDAD (Voxelizado) ---
            # Calcular tamaño de grano automático según densidad real
            dist_prom = calcular_distancia_promedio(pcd) if len(coords) > 10 else 1.5
            voxel_size = max(dist_prom * 2.0, 2.0)  # Tamaño mínimo garantizado
            pcd = pcd.voxel_down_sample(voxel_size=voxel_size)
            
            # Validar puntos restantes tras la limpieza
            if len(pcd.points) < 30:
                raise ValueError(f"Puntos insuficientes tras limpieza: {len(pcd.points)}")
            
            # --- PASO 4: ELIMINACIÓN DE VALORES ATÍPICOS ---
            pcd, _ = pcd.remove_statistical_outlier(nb_neighbors=15, std_ratio=2.5)
            
            # --- PASO 5: ESTIMACIÓN DE NORMALES SUPERFICIALES ---
            pcd.estimate_normals(
                search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=5.0, max_nn=20)
            )
            
            # --- PASO 6: CORRECCIÓN DE ORIENTACIÓN DE NORMALES ---
            # Alinear normales hacia afuera respecto al eje radial (desde el centro)
            n = np.asarray(pcd.normals)
            p = np.asarray(pcd.points)
            radial = np.column_stack([p[:, 0], p[:, 1], np.zeros(len(p))])
            n[np.einsum('ij,ij->i', n, radial) < 0] *= -1
            pcd.normals = o3d.utility.Vector3dVector(n)
            
            # --- PASO 7: RECONSTRUCCIÓN DE SUPERFICIE (Poisson) ---
            mesh, densities = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(
                pcd, depth=6, linear_fit=True
            )
            
            # --- PASO 8: LIMPIEZA POR DENSIDAD ---
            # Eliminar zonas de baja confianza (pocos puntos contribuyeron)
            dens_np = np.asarray(densities)
            if len(dens_np) == len(mesh.vertices):
                umbral = max(np.quantile(dens_np, 0.01), dens_np.mean() * 0.1)
                mesh.remove_vertices_by_mask(dens_np < umbral)
                mesh.remove_unreferenced_vertices()
            
            # --- PASO 9: SIMPLIFICACIÓN DE GEOMETRÍA ---
            max_caras = 15000  # Límite para rendimiento ligero
            if len(mesh.triangles) > max_caras:
                mesh = mesh.simplify_quadric_decimation(target_number_of_triangles=max_caras)
            
            # --- PASO 10: RECORTE VERTICAL ---
            # Eliminar proyecciones espurias fuera del rango escaneado
            bbox = o3d.geometry.AxisAlignedBoundingBox(
                min_bound=(-1000, -1000, z_min - 0.5),
                max_bound=(1000, 1000, z_max + 0.5)
            )
            mesh = mesh.crop(bbox)
            
            # --- PASO 11: CIERRE DE TAPAS SUPERIOR E INFERIOR ---
            verts = np.asarray(mesh.vertices)
            z_epsilon = 1.5  # Margen de tolerancia vertical
            
            # Identificar puntos cercanos a los límites superior e inferior
            mascara_sup = verts[:, 2] >= (z_max - z_epsilon)
            mascara_inf = verts[:, 2] <= (z_min + z_epsilon)
            
            puntos_sup = verts[mascara_sup]
            puntos_inf = verts[mascara_inf]
            
            nuevos_vertices = []
            nuevos_triangulos = []
            idx_base = len(verts)  # Índice para nuevos vértices
            
            # --- Tapa superior ---
            if len(puntos_sup) >= 3:
                centro_xy_sup = np.mean(puntos_sup[:, :2], axis=0)
                dist_sup = np.linalg.norm(puntos_sup[:, :2] - centro_xy_sup, axis=1)
                radio_medio_sup = np.median(dist_sup)
                contorno_sup = puntos_sup[dist_sup <= radio_medio_sup * 1.5]
                
                if len(contorno_sup) >= 3:
                    centro_sup = np.array([centro_xy_sup[0], centro_xy_sup[1], z_max])
                    nuevos_vertices.append(centro_sup)
                    idx_centro_sup = idx_base
                    idx_base += 1
                    
                    # Ordenar puntos del contorno por ángulo para cerrar correctamente
                    xy_rel = contorno_sup[:, :2] - centro_xy_sup
                    angulos = np.arctan2(xy_rel[:, 1], xy_rel[:, 0])
                    contorno_ordenado = contorno_sup[np.argsort(angulos)]
                    
                    n_pts_c = len(contorno_ordenado)
                    for i in range(n_pts_c):
                        v1 = np.where(np.all(np.isclose(verts, contorno_ordenado[i], atol=0.15), axis=1))[0]
                        v2 = np.where(np.all(np.isclose(verts, contorno_ordenado[(i+1)%n_pts_c], atol=0.15), axis=1))[0]
                        if len(v1) > 0 and len(v2) > 0:
                            nuevos_triangulos.append([idx_centro_sup, v1[0], v2[0]])
            
            # --- Tapa inferior ---
            if len(puntos_inf) >= 3:
                centro_xy_inf = np.mean(puntos_inf[:, :2], axis=0)
                dist_inf = np.linalg.norm(puntos_inf[:, :2] - centro_xy_inf, axis=1)
                radio_medio_inf = np.median(dist_inf)
                contorno_inf = puntos_inf[dist_inf <= radio_medio_inf * 1.5]
                
                if len(contorno_inf) >= 3:
                    centro_inf = np.array([centro_xy_inf[0], centro_xy_inf[1], z_min])
                    nuevos_vertices.append(centro_inf)
                    idx_centro_inf = idx_base
                    idx_base += 1
                    
                    # Ordenar por ángulo en sentido inverso para normales coherentes
                    xy_rel = contorno_inf[:, :2] - centro_xy_inf
                    angulos = np.arctan2(xy_rel[:, 1], xy_rel[:, 0])
                    contorno_ordenado = contorno_inf[np.argsort(angulos)]
                    
                    n_pts_c = len(contorno_ordenado)
                    for i in range(n_pts_c):
                        v1 = np.where(np.all(np.isclose(verts, contorno_ordenado[i], atol=0.15), axis=1))[0]
                        v2 = np.where(np.all(np.isclose(verts, contorno_ordenado[(i+1)%n_pts_c], atol=0.15), axis=1))[0]
                        if len(v1) > 0 and len(v2) > 0:
                            nuevos_triangulos.append([idx_centro_inf, v2[0], v1[0]])
            
            # Incorporar tapas a la malla
            if nuevos_vertices and nuevos_triangulos:
                mesh.vertices = o3d.utility.Vector3dVector(
                    np.vstack([verts, np.array(nuevos_vertices, dtype=np.float64)])
                )
                mesh.triangles = o3d.utility.Vector3iVector(
                    np.vstack([np.asarray(mesh.triangles), np.array(nuevos_triangulos, dtype=np.int32)])
                )
            
            # --- PASO 12: LIMPIEZA FINAL DE LA MALLA ---
            mesh.remove_degenerate_triangles()
            mesh.remove_duplicated_vertices()
            mesh.remove_non_manifold_edges()
            mesh.remove_unreferenced_vertices()
            
            if len(mesh.triangles) < 10:
                raise ValueError("Malla muy pequeña. Escanea más lento.")
            
            # --- PASO 13: CONVERSIÓN A PYVISTA Y CIERRE DE AGUJEROS ---
            verts_final = np.asarray(mesh.vertices)
            tris_final = np.asarray(mesh.triangles)
            faces = np.hstack([np.full((tris_final.shape[0], 1), 3), tris_final]).ravel()
            pv_mesh = pv.PolyData(verts_final, faces)
            
            pv_mesh = pv_mesh.clean(tolerance=1e-6)
            pv_mesh = pv_mesh.fill_holes(altura * 3.0)  # Cerrar huecos restantes
            
            # --- PASO 14: SUAVIZADO ADAPTATIVO ---
            # Si hay detección de aristas, suavizado más conservador para preservar bordes
            n_aristas_cargadas = np.sum(edges_flag) if len(edges_flag) > 0 else 0
            if n_aristas_cargadas > 0:
                pv_mesh = pv_mesh.smooth_taubin(n_iter=3, pass_band=0.2)
            else:
                pv_mesh = pv_mesh.smooth_taubin(n_iter=5, pass_band=0.3)
            
            # --- PASO 15: EXPORTACIÓN ---
            pv_mesh.compute_normals(inplace=True)
            pv_mesh.save(self.file_path)
            
            # Informar estado final
            cerradas = pv_mesh.n_open_edges == 0
            msg = f"💾 STL guardado | {pv_mesh.n_cells} caras | "
            msg += "✅ Malla CERRADA Y HERMÉTICA con Normales Hacia Afuera" if cerradas else f"⚠️ {pv_mesh.n_open_edges} aristas abiertas"
            
            self.finished_signal.emit(True, msg, pv_mesh)
            
        except Exception as e:
            self.finished_signal.emit(False, f"❌ Error: {str(e)}", None)
