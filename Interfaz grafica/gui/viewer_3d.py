# ============================================================
# VISOR 3D BASADO EN PYVISTA — viewer_3d.py
# Propósito: Componente de visualización tridimensional embebido
#            en la interfaz de Qt. Renderiza nubes de puntos,
#            puntos de borde y mallas sólidas de forma eficiente.
# ============================================================

# Manejo de arreglos numéricos para coordenadas
import numpy as np
# Componentes de la interfaz gráfica
from PySide6.QtWidgets import QWidget, QVBoxLayout
# Integración de PyVista con Qt
from pyvistaqt import QtInteractor
# Motor de visualización 3D
import pyvista as pv


class PyVistaViewerWidget(QWidget):
    """
    Widget 3D embebido directamente en la interfaz de PySide6 utilizando PyVista/VTK.
    Proporciona un entorno de visualización interactiva: nubes de puntos con mapa de color,
    puntos de borde resaltados en rojo, mallas sólidas y control de cámara isométrica.
    """

    def __init__(self, parent=None):
        """Inicializar el lienzo 3D, configurar apariencia y declarar actores gráficos."""
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)  # Sin bordes para aprovechar todo el espacio

        # --- Crear el visor 3D nativo integrado en Qt ---
        self.plotter = QtInteractor(self)
        layout.addWidget(self.plotter.interactor)

        # --- Configuración visual del entorno ---
        self.plotter.set_background("#121216")             # Fondo oscuro
        self.plotter.add_axes(line_width=2, color='white')  # Mostrar ejes XYZ en esquina inferior

        # --- Referencias a los objetos gráficos (para poder actualizarlos) ---
        self.point_cloud_actor = None    # Nube de puntos principal
        self.edge_cloud_actor = None      # Puntos de borde resaltados
        self.first_render = True          # Controla el ajuste inicial de la cámara


    def update_cloud(self, points: list):
        """
        Recibe la lista de puntos [(X, Y, Z) o (X, Y, Z, b), ...] y redibuja la nube
        aplicando un mapa de color según la altura Z.
        """
        # Si no hay puntos, limpiar la visualización
        if not points:
            if self.point_cloud_actor:
                self.plotter.remove_actor(self.point_cloud_actor)
                self.point_cloud_actor = None
            self.first_render = True
            return

        # Extraer únicamente las coordenadas espaciales (ignorar metadatos adicionales)
        np_pts = np.array(points, dtype=np.float64)[:, :3]
        cloud = pv.PolyData(np_pts)

        # Asignar el valor de altura como variable escalar para colorear los puntos
        cloud["Altura_Z"] = np_pts[:, 2]

        # Eliminar versión anterior antes de dibujar la nueva
        if self.point_cloud_actor:
            self.plotter.remove_actor(self.point_cloud_actor, render=False)

        # Dibujar nube con degradado de color
        self.point_cloud_actor = self.plotter.add_mesh(
            cloud,
            scalars="Altura_Z",
            cmap="cool",                       # Paleta: Cian (baja) => Magenta (alta)
            point_size=5.0,
            render_points_as_spheres=True,     # Puntos con apariencia esférica
            show_scalar_bar=True,               # Mostrar barra de escala de colores
            scalar_bar_args={
                "title": "Altura Z (mm)",
                "color": "white",
                "title_font_size": 14,
                "label_font_size": 12
            },
            reset_camera=False                 # Mantener vista actual si ya se navega
        )

        # En la primera carga, orientar cámara en vista isométrica
        if self.first_render and len(points) >= 5:
            self.plotter.reset_camera()
            self.plotter.view_isometric()
            self.plotter.camera.up = (0, 0, 1)  # Eje Z siempre vertical
            self.first_render = False

        self.plotter.render()


    def update_cloud_with_edges(self, points: list, edge_points: list):
        """
        Dibuja la nube principal con degradado de altura y superpone
        los puntos identificados como bordes en color rojo brillante.
        """
        # Si no hay nada que mostrar, limpiar todo
        if not points and not edge_points:
            self.clear()
            return

        # --- Dibujar nube principal ---
        if points:
            np_pts = np.array(points, dtype=np.float64)[:, :3]
            cloud = pv.PolyData(np_pts)
            cloud["Altura_Z"] = np_pts[:, 2]

            if self.point_cloud_actor:
                self.plotter.remove_actor(self.point_cloud_actor, render=False)

            self.point_cloud_actor = self.plotter.add_mesh(
                cloud,
                scalars="Altura_Z",
                cmap="cool",
                point_size=5.0,
                render_points_as_spheres=True,
                show_scalar_bar=True,
                scalar_bar_args={
                    "title": "Altura Z (mm)",
                    "color": "white",
                    "title_font_size": 14,
                    "label_font_size": 12
                },
                reset_camera=False
            )

        # --- Dibujar puntos de borde superpuestos ---
        if edge_points:
            np_edges = np.array(edge_points, dtype=np.float64)[:, :3]
            edge_cloud = pv.PolyData(np_edges)
            
            if self.edge_cloud_actor:
                self.plotter.remove_actor(self.edge_cloud_actor, render=False)

            self.edge_cloud_actor = self.plotter.add_mesh(
                edge_cloud,
                color="red",                     # Resaltado en rojo
                point_size=7.0,                  # Tamaño ligeramente mayor
                render_points_as_spheres=True,
                reset_camera=False
            )
        elif self.edge_cloud_actor:
            # Quitar puntos de borde si ya no hay ninguno
            self.plotter.remove_actor(self.edge_cloud_actor, render=False)
            self.edge_cloud_actor = None

        # Orientación inicial de cámara
        if self.first_render and (len(points) >= 1 or len(edge_points) >= 1):
            self.plotter.reset_camera()
            self.plotter.view_isometric()
            self.plotter.camera.up = (0, 0, 1)
            self.first_render = False

        self.plotter.render()


    def clear(self):
        """Limpia completamente el visor eliminando todos los objetos dibujados."""
        if self.point_cloud_actor:
            self.plotter.remove_actor(self.point_cloud_actor)
            self.point_cloud_actor = None
        if self.edge_cloud_actor:
            self.plotter.remove_actor(self.edge_cloud_actor)
            self.edge_cloud_actor = None
        self.first_render = True
        self.plotter.render()


    def closeEvent(self, event):
        """Garantizar el cierre ordenado del motor gráfico al cerrar la ventana."""
        self.plotter.close()
        super().closeEvent(event)


    def update_mesh_safe(self, mesh, color="#248cb6"):
        """
        Visualizar mallas sólidas con configuración optimizada para rendimiento.
        Evita efectos pesados que puedan saturar la GPU.
        """
        if mesh is None:
            self.clear()
            return

        # Limpiar nube de puntos si hay una malla nueva
        if self.point_cloud_actor:
            self.plotter.remove_actor(self.point_cloud_actor)

        # Dibujar superficie sólida con iluminación moderada
        self.point_cloud_actor = self.plotter.add_mesh(
            mesh,
            color=color,
            show_edges=False,
            lighting=True,
            smooth_shading=True,
            pbr=False,                         # Sin renderizado físico costoso
            metallic=0.1,
            roughness=0.6
        )

        # Luz complementaria desde la cámara
        light = pv.Light(
            position=(1, 1, 1),
            focal_point=(0, 0, 0),
            color="white",
            intensity=0.6
        )
        self.plotter.add_light(light)

        # Vista inicial isométrica
        self.plotter.reset_camera()
        self.plotter.view_isometric()
        self.plotter.camera.up = (0, 0, 1)
        self.plotter.render()


    def update_mesh(self, mesh, color="#248cb6"):
        """Cargar y visualizar archivos STL — reutiliza la versión segura por compatibilidad."""
        self.update_mesh_safe(mesh, color=color)


# Alias de compatibilidad: mantiene funcionando importaciones existentes en el proyecto
Open3DViewerWidget = PyVistaViewerWidget