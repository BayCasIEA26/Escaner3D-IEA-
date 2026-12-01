// ============================================================
// GESTIÓN Y CALIBRACIÓN DE SENSORES VL53L0X — Sensors.cpp
// Propósito: Inicializar ambos sensores por bus I2C con direcciones
//            independientes, aplicar calibración por interpolación,
//            filtrar lecturas y detectar aristas reales vs. ruido.
// ============================================================

#include "Sensors.h"

// Objetos de control para cada sensor
static Adafruit_VL53L0X lox1 = Adafruit_VL53L0X();
static Adafruit_VL53L0X lox2 = Adafruit_VL53L0X();

// ============================================================================
// TABLAS DE CALIBRACIÓN — INTERPOLACIÓN LINEAL
// y_tabla = valor real medido con patrón
// x_tabla1 / x_tabla2 = valor devuelto por cada sensor
// ============================================================================

const float y_tabla[N_TABLA] = {
  30.000, 35.000, 40.000, 45.000, 50.000, 55.000, 60.000, 65.000, 70.000,
  75.000, 80.000, 85.000, 90.000, 95.000, 100.000, 105.000, 110.000, 115.000,
  120.000, 125.000, 130.000
};

const float x_tabla1[N_TABLA] = {
  17.424, 22.744, 28.064, 33.384, 38.703, 44.023, 49.343, 54.663, 59.983,
  65.303, 70.623, 75.942, 81.262, 86.582, 91.902, 97.222, 102.542, 107.861,
  113.181, 118.501, 123.821
};

const float x_tabla2[N_TABLA] = {
  7.834, 11.883, 16.222, 20.825, 25.671, 30.735, 35.995, 41.427, 47.008,
  52.714, 58.523, 64.411, 70.354, 76.331, 82.316, 88.288, 94.222, 100.095,
  105.885, 111.568, 117.120
};

// ============================================================================
// FUNCIONES AUXILIARES INTERNAS
// ============================================================================

// Ordenamiento por inserción para arreglos pequeños => rápido y sin reservas dinámicas
static void ordenarAsc(float *a, int n) {
  for (int i = 1; i < n; i++) {
    float k = a[i]; int j = i - 1;
    while (j >= 0 && a[j] > k) { a[j + 1] = a[j]; j--; }
    a[j + 1] = k;
  }
}

// Promedio de valores en el rango [ini, fin)
static float promedio(const float *a, int ini, int fin) {
  float s = 0;
  for (int i = ini; i < fin; i++) s += a[i];
  return s / (fin - ini);
}

// Toma N lecturas crudas y devuelve solo las válidas (mayores a 0)
static int tomarMuestras(int sensorNum, float *dest, int intentos) {
  int n = 0;
  for (int i = 0; i < intentos; i++) {
    float z = readRawDistance(sensorNum);
    if (z > 0) dest[n++] = z;
  }
  return n;
}

// ANÁLISIS DE LECTURAS: Distinguir superficie uniforme, ruido o arista real
static float resolverMuestras(float *s, int n, bool &borde, float &disp) {
  borde = false;
  disp = 0;
  if (n < MIN_MUESTRAS_VALIDAS) return -1.0; // Muy pocas lecturas confiables

  ordenarAsc(s, n);
  disp = s[n - 1] - s[0]; // Amplitud total de dispersión

  // Caso 1: Lecturas agrupadas => superficie uniforme
  if (disp <= TOLERANCIA_RECORTE_MM) return promedio(s, 0, n);

  // Caso 2: Buscar el salto más grande entre lecturas ordenadas
  int corte = -1;
  float saltoMax = 0;
  for (int i = 0; i < n - 1; i++) {
    float d = s[i + 1] - s[i];
    if (d > saltoMax) { 
      saltoMax = d; 
      corte = i + 1; 
    }
  }

  int cercanas = corte;
  int lejanas = n - corte;
  
  // FILTRO DE ARISTA REAL: Exigir salto mínimo y lecturas suficientes en ambos lados
  const float SALTO_MINIMO_ARISTA = 4.0f; // mm

  if (saltoMax < SALTO_MINIMO_ARISTA || cercanas < 2 || lejanas < 2) {
    borde = false;
    return s[n / 2]; // Ruido => devolver mediana
  }

  // Caso 3: Arista real detectada
  borde = true;
  
  // En objetos convexos, la cara más cercana define el borde
  if (cercanas >= 2) {
    return promedio(s, 0, corte);
  }
  
  return promedio(s, corte, n);
}

// Corrección de calibración: convertir valor bruto a distancia real
static float aplicarInterpolacion(float x, const float *x_tbl) {
  // Fuera de rango útil de la tabla
  if (x < x_tbl[0] || x > x_tbl[N_TABLA - 1]) {
    return -1.0;
  }

  // Encontrar par adyacente e interpolar
  for (int i = 0; i < N_TABLA - 1; i++) {
    if (x >= x_tbl[i] && x <= x_tbl[i + 1]) {
      float x1 = x_tbl[i];
      float x2 = x_tbl[i + 1];
      float y1 = y_tabla[i];
      float y2 = y_tabla[i + 1];

      return y1 + ((x - x1) * (y2 - y1)) / (x2 - x1);
    }
  }
  return -1.0;
}

// ============================================================================
// FUNCIONES PÚBLICAS
// ============================================================================

// Inicialización secuencial: activar un sensor a la vez para asignar direcciones I2C
bool initSensors() {
  Wire.begin(I2C_SDA, I2C_SCL);
  
  // Pines de apagado/activación
  pinMode(XSHUT_SENSOR_A, OUTPUT);
  pinMode(XSHUT_SENSOR_B, OUTPUT);

  // Apagar ambos al iniciar
  digitalWrite(XSHUT_SENSOR_A, LOW);
  digitalWrite(XSHUT_SENSOR_B, LOW);
  delay(10);

  // Encender y registrar Sensor 1
  digitalWrite(XSHUT_SENSOR_A, HIGH);
  delay(10);
  if (!lox1.begin()) {
    Serial.println("ERROR_INIT_SENSOR_1");
    return false;
  }
  lox1.setAddress(LOX1_ADDRESS);

  // Encender y registrar Sensor 2 con dirección distinta
  digitalWrite(XSHUT_SENSOR_B, HIGH);
  delay(10);
  if (!lox2.begin()) {
    Serial.println("ERROR_INIT_SENSOR_2");
    return false;
  }
  lox2.setAddress(LOX2_ADDRESS);

  return true;
}

// Lectura directa sin procesamiento: devuelve valor crudo o -1 si falla
float readRawDistance(int sensorNum) {
  uint16_t dist = 0;
  uint8_t status = 0;

  if (sensorNum == 1) {
    dist = lox1.readRange();
    status = lox1.readRangeStatus();
  } else if (sensorNum == 2) {
    dist = lox2.readRange();
    status = lox2.readRangeStatus();
  } else {
    return -1.0;
  }

  // Validar estado, rango y límite superior
  if (status == 0 && dist > 0 && dist <= MAX_LECTURA_CRUDA_MM) {
    return (float)dist;
  }
  return -1.0;
}

// PIPELINE COMPLETO: Muestreo → filtrado → detección de borde → calibración
float readDistance(int sensorNum, bool *esBorde, float *dispersion) {
  float s[MUESTRAS_MAX];
  
  // ETAPA 1: Lectura base
  int n = tomarMuestras(sensorNum, s, MUESTRAS_BASE);

  if (n == 0) {
    if (esBorde) *esBorde = false;
    if (dispersion) *dispersion = 0;
    return -1.0;
  }

  // ETAPA 2: Muestreo adaptativo → más lecturas si hay dispersión
  bool dudoso = (n < MUESTRAS_BASE);
  if (!dudoso && n >= 2) {
    float mn = s[0], mx = s[0];
    for (int i = 1; i < n; i++) {
      if (s[i] < mn) mn = s[i];
      if (s[i] > mx) mx = s[i];
    }
    dudoso = (mx - mn) > TOLERANCIA_RECORTE_MM;
  }
  
  if (dudoso) {
    n += tomarMuestras(sensorNum, s + n, MUESTRAS_EXTRA);
  }

  // ETAPA 3: Análisis de superficie o arista
  bool borde = false;
  float disp = 0;
  float z_filtrada = resolverMuestras(s, n, borde, disp);
  
  if (esBorde) *esBorde = borde;
  if (dispersion) *dispersion = disp;
  if (z_filtrada < 0) return -1.0;

  // ETAPA 4: Aplicar curva de calibración específica del sensor
  float z_final = (sensorNum == 1) ? aplicarInterpolacion(z_filtrada, x_tabla1)
                                   : aplicarInterpolacion(z_filtrada, x_tabla2);

  if (z_final < 0) return -2.0; // Fuera de rango útil de calibración
  return z_final;
}
