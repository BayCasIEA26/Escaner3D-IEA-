# ============================================================
# MEDICIÓN DE DIMENSIONES DE UNA PIEZA ESCANEADA — medir_pieza.py
# Proyecto: Escáner 3D por barrido (sensor VL53L0X) — análisis de
#           la nube de puntos en formato PLY
# Autor: Univ. Bayron Ariel Surco Castro
# Propósito: Leer un archivo PLY generado por el escáner (columnas
#            x, y, z en mm, con una columna opcional is_edge) y
#            medir la pieza: altura, dimensiones en planta (caja
#            alineada a ejes, rectángulo de área mínima, diámetros
#            de Feret, círculo ajustado), área de cada capa y
#            volumen aproximado por integración de áreas.
# Uso:
#   python medir_pieza.py pieza.ply [--angulo 1.0] [--offset 0]
#          [--por-capa] [--zmin Z] [--zmax Z] [--h0 H]
#          [--escala 1.0] [--corr 0.0]
# ============================================================

"""
Documentación de uso (línea de comandos) y advertencias del escáner.

Argumentos:
  ply            ruta del archivo PLY con la nube de puntos
  --angulo       paso angular usado en el escaneo (grados)
  --offset       offset de base Z usado (mm); la altura se mide
                 respecto al primer nivel con datos, así que es
                 solo informativo
  --zmin/--zmax  conservan solo los puntos con z dentro de ese
                 rango (mm); útil para medir la zona "limpia" y
                 descartar la plataforma (parte baja) o el borde
                 superior
  --por-capa     imprime la sección de cada capa (área, diámetro
                 equivalente, lados del rectángulo)
  --h0           altura (mm) del eje del sensor A sobre la
                 plataforma cuando z = 0; con ella se calcula la
                 altura real de la pieza sobre la plataforma
  --escala/--corr  corrección lineal de las dimensiones:
                   dim_real = escala * dim_medida + corr
"""

# Módulo estándar: definición y lectura de argumentos de consola
import argparse

# Arrays numéricos y operaciones algebraicas sobre la nube de puntos
import numpy as np

# Envolvente convexa (ConvexHull): base para el rectángulo mínimo
# y para los diámetros de Feret en planta
from scipy.spatial import ConvexHull


def leer_ply(ruta):
    """
    Lee un archivo PLY y devuelve la nube de puntos como matriz NumPy.

    El PLY tiene una cabecera de texto que termina en la línea
    "end_header"; justo después vienen los puntos, uno por línea,
    con las coordenadas x, y, z (en mm) y, opcionalmente, una
    columna adicional (por ejemplo, is_edge).

    Parámetro:
        ruta (str): ruta del archivo PLY.

    Retorno:
        np.ndarray de forma (N, 3) con las columnas x, y, z; la
        columna opcional de bordes se descarta.
    """
    # Abre el archivo ignorando los caracteres que no se puedan decodificar
    with open(ruta, encoding="utf-8", errors="ignore") as f:
        lineas = [l.strip() for l in f]

    # Salta la cabecera: los datos empiezan justo después de "end_header"
    i = lineas.index("end_header") + 1

    # Convierte cada línea de datos en un vector flotante y junta todo
    # en una matriz; las líneas vacías se ignoran
    datos = np.array([[float(v) for v in l.split()] for l in lineas[i:] if l])

    # Devuelve solamente las tres primeras columnas (x, y, z)
    return datos[:, :3]


def rect_minimo(xy):
    """
    Rectángulo de área mínima (calibres rotatorios) y diámetros de
    Feret de un conjunto de puntos en planta (x, y).

    Método: se calcula el casco convexo (ConvexHull) y, para cada
    arista del polígono, se rota el punto de vista hasta dejar esa
    arista horizontal; se miden entonces el ancho y el alto del
    conjunto rotado. El par con menor producto ancho × alto es el
    rectángulo mínimo. El Feret máximo es la mayor distancia entre
    dos vértices del casco; el Feret mínimo es la menor de las
    anchuras rotadas.

    Parámetro:
        xy (np.ndarray): matriz (N, 2) con las coordenadas x, y.

    Retorno:
        (largo, ancho, angulo_grados, feret_max, feret_min, area):
            largo/ancho    lado mayor y menor del rectángulo mínimo
            angulo_grados  orientación del rectángulo (0–90°)
            feret_max      diámetro de Feret máximo (punto a punto)
            feret_min      diámetro de Feret mínimo (menor anchura)
            area           área 2D del casco convexo (mm²)
    """
    # Envolvente convexa: el rectángulo mínimo y los Feret dependen
    # solo de los vértices del contorno exterior
    h = ConvexHull(xy)
    p = xy[h.vertices]

    mejor = None          # (área, largo, ancho, ángulo) del mejor rectángulo
    feret_min = np.inf    # menor anchura observada durante la rotación

    # Itera sobre cada arista del polígono convexo (algoritmo de
    # los calibres rotatorios)
    for i in range(len(p)):
        # Vector de la arista actual y su ángulo respecto al eje X
        e = p[(i + 1) % len(p)] - p[i]
        ang = np.arctan2(e[1], e[0])

        # Rota todos los puntos -ángulo para dejar la arista horizontal
        c, s = np.cos(-ang), np.sin(-ang)
        q = p @ np.array([[c, -s], [s, c]]).T

        # Ancho (eje X) y alto (eje Y) del conjunto ya rotado
        ancho = q[:, 0].max() - q[:, 0].min()
        alto = q[:, 1].max() - q[:, 1].min()

        # El Feret mínimo es la menor de las dos dimensiones rotadas
        feret_min = min(feret_min, alto)

        # Conserva la orientación con menor área (ancho × alto)
        if mejor is None or ancho * alto < mejor[0]:
            mejor = (ancho * alto, max(ancho, alto), min(ancho, alto),
                     np.degrees(ang) % 90)

    # Matriz de distancias por pares entre vértices; su máximo es el
    # diámetro de Feret máximo (distancia entre los puntos más lejanos)
    d = np.sqrt(((p[:, None, :] - p[None, :, :]) ** 2).sum(-1))

    # h.volume es, en 2D, el área del casco convexo (mm²)
    return mejor[1], mejor[2], mejor[3], d.max(), feret_min, h.volume


def ajustar_circulo(x, y):
    """
    Ajusta un círculo a los puntos (x, y) por mínimos cuadrados
    (método de Kasa) y devuelve el diámetro, el centro y el error.

    Se linealiza la ecuación del círculo
        x² + y² + D·x + E·y + F = 0
    y se resuelve por mínimos cuadrados; el centro es (-D/2, -E/2)
    y el radio r = sqrt((D² + E²)/4 − F).

    Parámetros:
        x, y (np.ndarray): coordenadas de los puntos.

    Retorno:
        (diametro, cx, cy, rms):
            diametro  2 × r en las mismas unidades de entrada (mm)
            cx, cy    centro del círculo ajustado (mm)
            rms       desviación media (RMS) de los puntos respecto
                      al borde del círculo; mide cuán circular es
                      la forma
    """
    # Sistema lineal: columnas [x, y, 1] que multiplican a [D, E, F]
    A = np.column_stack([x, y, np.ones_like(x)])
    (D, E, F), *_ = np.linalg.lstsq(A, -(x ** 2 + y ** 2), rcond=None)

    # Centro y radio a partir de los coeficientes ajustados
    cx, cy = -D / 2, -E / 2
    # max(..., 0.0) evita un sqrt negativo por ruido numérico
    r = np.sqrt(max(cx ** 2 + cy ** 2 - F, 0.0))

    # Error cuadrático medio de la distancia de cada punto al borde
    rms = np.sqrt(np.mean((np.hypot(x - cx, y - cy) - r) ** 2))

    return 2 * r, cx, cy, rms


def area_capa(x, y):
    """
    Área (mm²) de la sección de una capa a partir de sus puntos en
    planta, mediante la fórmula del lazo (shoelace).

    Los puntos se ordenan por ángulo polar alrededor del eje
    (origen de coordenadas) para que el polígono quede correctamente
    cerrado antes de aplicar la fórmula.

    Parámetros:
        x, y (np.ndarray): puntos de la capa.

    Retorno:
        float: área absoluta del polígono (mm²).
    """
    # Ordena los puntos por su ángulo polar respecto al eje central
    th = np.arctan2(y, x)
    o = np.argsort(th)
    x, y = x[o], y[o]

    # Fórmula del lazo: ½ |Σ (x_i · y_{i+1} − x_{i+1} · y_i)|
    # roll(..., -1) empareja cada punto con el siguiente; el último
    # vuelve a emparejarse con el primero (polígono cerrado)
    return 0.5 * abs(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def main():
    """
    Punto de entrada del programa: parsea los argumentos, filtra la
    nube de puntos y muestra por consola la altura, las dimensiones
    en planta, las capas opcionales y el volumen aproximado,
    aplicando la corrección lineal (escala + corr) cuando se indicó.
    """
    # ---- Definición de los argumentos de línea de comandos ----
    ap = argparse.ArgumentParser()
    ap.add_argument("ply")                                  # ruta del archivo PLY
    ap.add_argument("--angulo", type=float, default=1.0)    # paso angular del escaneo (grados)
    ap.add_argument("--offset", type=float, default=0.0)    # offset de base Z (mm), informativo
    ap.add_argument("--por-capa", action="store_true")      # activa el detalle por capa
    ap.add_argument("--h0", type=float, default=None)      # altura del sensor sobre la plataforma (mm)
    ap.add_argument("--zmin", type=float, default=None)     # cota inferior de z a conservar (mm)
    ap.add_argument("--zmax", type=float, default=None)     # cota superior de z a conservar (mm)
    ap.add_argument("--escala", type=float, default=1.0)    # factor de escala de la corrección
    ap.add_argument("--corr", type=float, default=0.0)      # corrección aditiva (mm)
    a = ap.parse_args()

    # ---- Funciones de corrección de las medidas ----
    # Longitud: corrección lineal dim_real = escala × dim_medida + corr
    k_len = lambda v: a.escala * v + a.corr
    # Área: escala al cuadrado (la corrección aditiva no aplica a áreas)
    k_area = lambda v: (a.escala ** 2) * v
    # Volumen: también escala², porque solo la planta se escala; la
    # altura no se corrige con este factor
    k_vol  = lambda v: (a.escala ** 2) * v

    # Carga la nube de puntos (x, y, z en mm)
    pts = leer_ply(a.ply)

    # Filtro opcional por rango de altura z (descarta la plataforma
    # de la parte baja o el borde superior de la pieza)
    if a.zmin is not None:
        pts = pts[pts[:, 2] >= a.zmin]
    if a.zmax is not None:
        pts = pts[pts[:, 2] <= a.zmax]

    # Control de calidad: con muy pocos puntos las medidas no son fiables
    if len(pts) < 100:
        raise SystemExit("Muy pocos puntos en el rango de z elegido (o el PLY esta vacio).")

    # Aviso informativo cuando se aplicó el filtro de altura
    if a.zmin is not None or a.zmax is not None:
        print(f"[Rango filtrado: z de {a.zmin if a.zmin is not None else '-'} "
              f"a {a.zmax if a.zmax is not None else '-'} mm]")

    # Separa las coordenadas y agrupa las capas por altura
    # (redondeo de z a 0.001 mm para identificar niveles iguales)
    x, y, z = pts.T
    zs = np.unique(np.round(z, 3))
    print(f"Puntos: {len(pts)} | capas: {len(zs)} | z de {z.min():.1f} a {z.max():.1f} mm")

    # ============================ ALTURA ============================
    print("\n== ALTURA ==")
    # Altura bruta entre extremos y altura robusta entre los
    # percentiles 1 y 99 (sin que valores extremos la distorsionen)
    print(f"z_max - z_min = {z.max() - z.min():.1f} mm  (percentil 1-99: "
          f"{np.percentile(z, 99) - np.percentile(z, 1):.1f} mm)")
    print(f"Base de la pieza en z = {z.min():.1f} mm (offset configurado: {a.offset:.1f} mm)")
    # Si se conoce h0, la altura real sobre la plataforma es z_max + h0
    if a.h0 is not None:
        print(f"Altura de la pieza sobre la plataforma = z_max + h0 = {z.max() + a.h0:.1f} mm")
    # Advertencia: el cono del sensor suaviza los bordes superior e inferior
    print("Nota: arriba y abajo el cono del sensor suaviza el borde; la altura puede")
    print("      salir algo mayor y la parte baja que quedo bajo el offset no se mide.")

    # ===== SILUETA EN PLANTA: radio robusto por sector angular =====
    # Convierte cada punto a ángulo (grados, en 0–360°) y radio
    # respecto al eje central de rotación
    th = np.degrees(np.arctan2(y, x)) % 360
    r = np.hypot(x, y)
    # Número de sector angular al que pertenece cada punto, según
    # el paso --angulo usado durante el escaneo
    idx = np.round(th / a.angulo).astype(int) % int(round(360 / a.angulo))

    def silueta(percentil):
        """
        Reconstruye la silueta en planta tomando, en cada sector
        angular, el radio del percentil indicado de entre todas las
        alturas; devuelve los puntos (x, y) de la silueta.

        Un percentil alto (p98) dibuja la envolvente exterior de la
        pieza; uno medio (p50, mediana) dibuja la sección típica.
        """
        xs, ys = [], []
        for i in np.unique(idx):
            # Radio representativo del sector según el percentil elegido
            rr = np.percentile(r[idx == i], percentil)
            ang = np.radians(i * a.angulo)
            # Convierte radio + ángulo de vuelta a coordenadas cartesianas
            xs.append(rr * np.cos(ang))
            ys.append(rr * np.sin(ang))
        return np.column_stack([xs, ys])

    # Mide dos siluetas: la envolvente (p98) y la sección típica (p50)
    for nombre, perc in (("ENVOLVENTE (maximo sobre todas las alturas, p98)", 98),
                         ("SECCION TIPICA (mediana de todas las alturas)", 50)):
        xy = silueta(perc)
        largo, ancho, ang_rect, feret_max, feret_min, area = rect_minimo(xy)
        d, cx, cy, rms = ajustar_circulo(xy[:, 0], xy[:, 1])
        # Distancia radial de cada punto de la silueta al eje (origen)
        rc = np.hypot(xy[:, 0], xy[:, 1])
        print(f"\n== DIMENSIONES EN PLANTA: {nombre} ==")
        print(f"Caja alineada a ejes X/Y : {k_len(xy[:, 0].max() - xy[:, 0].min()):.1f} x "
              f"{k_len(xy[:, 1].max() - xy[:, 1].min()):.1f} mm")
        print(f"Rectangulo minimo        : {k_len(largo):.1f} x {k_len(ancho):.1f} mm (girado {ang_rect:.1f} grados)")
        print(f"Diametro de Feret max/min: {k_len(feret_max):.1f} / {k_len(feret_min):.1f} mm")
        print(f"Circulo ajustado         : diametro {k_len(d):.1f} mm, centro ({cx:.1f}, {cy:.1f}) mm, "
              f"desviacion {rms:.2f} mm {'(forma casi circular)' if rms < 1.0 else '(no es circular)'}")
        print(f"Radio al contorno        : {k_len(rc.min()):.1f} a {k_len(rc.max()):.1f} mm")

    # ================= CAPAS Y VOLUMEN =================
    areas, zcap = [], []
    if a.por_capa:
        print("\n   z     n    area    d_equiv   lado_min x lado_max")
    # Recorre cada nivel de altura agrupado
    for zz in zs:
        # Selecciona los puntos cuya z coincide con la capa
        # (tolerancia de 0.0006 mm por ruido del sensor)
        m = np.isclose(z, zz, atol=0.0006)
        if m.sum() < 20:
            continue  # descarta capas con muy pocos puntos (ruido)
        ar = area_capa(x[m], y[m])
        areas.append(ar)
        zcap.append(zz)
        if a.por_capa:
            # Medidas de la capa para mostrarlas por consola
            l, w, _, _, _, _ = rect_minimo(np.column_stack([x[m], y[m]]))
            # Diámetro equivalente: círculo de la misma área que la capa
            d_equiv = 2 * np.sqrt(ar / np.pi)
            print(f"{zz:6.1f} {m.sum():4d} {k_area(ar):8.1f} {k_len(d_equiv):8.1f}   "
                  f"{k_len(w):6.1f} x {k_len(l):6.1f}")

    # Integra las áreas de las capas para obtener el volumen (trapecio)
    if len(zcap) >= 2:
        # Compatibilidad con versiones de NumPy: trapezoid (nuevo) o trapz (viejo)
        trapecio = getattr(np, 'trapezoid', None) or np.trapz
        vol = trapecio(areas, zcap)
        vol_corr = k_vol(vol)
        area_media = np.mean(areas)
        area_media_corr = k_area(area_media)
        print("\n== VOLUMEN APROXIMADO ==")
        # Conversión mm³ → cm³ (÷ 1000); es una cota superior si la
        # pieza tiene huecos o cavidades internas
        print(f"{vol_corr / 1000:.2f} cm3 (integrando el area de cada capa; cota superior si hay huecos)")
        # Conversión mm² → cm² (÷ 100) del área media de sección
        print(f"Area media de seccion: {area_media_corr / 100:.2f} cm2")
        # Muestra también los valores brutos cuando se aplicó escala
        if a.escala != 1.0:
            print(f"(Valores sin escala: Vol={vol/1000:.2f} cm3 | Area media={area_media/100:.2f} cm2)")


# Bloque de ejecución directa: main() solo se llama al ejecutar el
# script directamente, no cuando el archivo se importa desde otro módulo
if __name__ == "__main__":
    main()