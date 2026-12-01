// ============================================================
// CABECERA DE GESTIÓN DE SENSORES VL53L0X — Sensors.h
// Propósito: Definir direcciones I2C, parámetros de muestreo,
//            umbrales de filtrado y declarar las funciones
//            públicas de lectura y calibración.
// ============================================================

#ifndef SENSORS_H
#define SENSORS_H

#include "Config.h"              // Reconocimiento de pines y constantes del sistema
#include <Adafruit_VL53L0X.h>    // Librería oficial del sensor

// ============================================================================
// DIRECCIONES I2C ASIGNADAS
// Se configuran secuencialmente en el arranque para evitar colisión en el bus
// ============================================================================
#define LOX1_ADDRESS 0x30   // Dirección del Sensor A (inferior)
#define LOX2_ADDRESS 0x31   // Dirección del Sensor B (superior)

// ============================================================================
// PARÁMETROS DE MUESTREO Y FILTRADO
// ============================================================================

const int MUESTRAS_BASE        = 3;   // Lecturas iniciales tomadas en cada medición
const int MUESTRAS_EXTRA       = 4;   // Lecturas adicionales si se detecta dispersión
const int MUESTRAS_MAX         = MUESTRAS_BASE + MUESTRAS_EXTRA;  // Límite total por muestraje
const int MIN_MUESTRAS_VALIDAS = 2;   // Mínimo aceptable para calcular un valor confiable

const float TOLERANCIA_RECORTE_MM = 3.0;   // Umbral de dispersión: mayor valor = activa muestreo extra
const float MAX_LECTURA_CRUDA_MM  = 150.0; // Límite físico de lectura sin calibración
const int N_TABLA                 = 21;    // Cantidad de pares de puntos en la tabla de calibración

// ============================================================================
// FUNCIONES PÚBLICAS
// ============================================================================

/**
 * Inicializa ambos sensores en el bus I2C.
 * Activa uno por uno mediante XSHUT para asignar direcciones distintas.
 * Devuelve TRUE si ambos se inicializan correctamente; FALSE si falla alguno.
 */
bool initSensors();

/**
 * Lectura directa sin procesamiento ni calibración.
 * Devuelve la distancia en milímetros o -1.0 si hay error o el valor está fuera de rango.
 */
float readRawDistance(int sensorNum);

/**
 * Lectura completa con procesamiento: muestreo adaptativo, filtrado,
 * detección de aristas y corrección por calibración.
 * Parámetros opcionales:
 *   esBorde → indica si se detectó una transición de superficie real
 *   dispersion → devuelve el rango de variación entre lecturas ordenadas
 * Códigos de retorno:
 *   > 0.0 => Distancia calibrada válida en milímetros
 *   -1.0  => Fallo de lectura o insuficientes muestras válidas
 *   -2.0  => Valor fuera del rango útil de la tabla de calibración
 */
float readDistance(int sensorNum, bool *esBorde = nullptr, float *dispersion = nullptr);

#endif // SENSORS_H
