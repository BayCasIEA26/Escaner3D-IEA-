// ============================================================
// ARCHIVO DE CONFIGURACIÓN GENERAL — Config.h
// Propósito: Definir asignación de pines, constantes mecánicas,
//            parámetros de movimiento, estados del sistema y
//            declaración de variables compartidas.
// ============================================================

#ifndef CONFIG_H
#define CONFIG_H

#include <Arduino.h>

// ============================================================================
// MAPEO DE CONEXIONES — ESP32
// ============================================================================

// --- BUS I2C Y SENSORES VL53L0X ---
#define I2C_SDA         21  // Línea de datos del bus I2C, compartida por ambos sensores
#define I2C_SCL         22  // Línea de reloj del bus I2C, compartida por ambos sensores
#define XSHUT_SENSOR_A  33  // Control de activación/desactivación del sensor A
                            // Ubicado por debajo de los 11 mm; delimita el límite de escaneo
#define XSHUT_SENSOR_B  32  // Control de activación/desactivación del sensor B

// --- EJE THETA: PLATAFORMA GIRATORIA — Driver A4988 ---
#define STEP_THETA     19  // Señal de pulso: cada señal = un paso del motor
#define DIR_THETA      23  // Sentido de giro: nivel alto = horario, nivel bajo = antihorario
#define ENABLE_THETA   16  // Habilitación del driver: activa con nivel BAJO
#define MS1_THETA      17  // Bit 1 de selección de resolución de micropaso
#define MS2_THETA       5  // Bit 2 de selección de resolución de micropaso
#define MS3_THETA      18  // Bit 3 de selección de resolución de micropaso

// --- EJE Z: CARRO VERTICAL — Driver A4988 ---
#define STEP_Z         13  // Señal de pulso de movimiento del elevador
#define DIR_Z           4  // Sentido de desplazamiento: nivel alto = subir, nivel bajo = bajar
#define ENABLE_Z       25  // Habilitación del driver del eje vertical
#define MS1_Z          26  // Bit 1 de resolución de micropaso
#define MS2_Z          27  // Bit 2 de resolución de micropaso
#define MS3_Z          14  // Bit 3 de resolución de micropaso

// --- FIN DE CARRERA EJE Z ---
// NOTA: El GPIO 35 es solo de entrada y no tiene resistencia interna;
// requiere resistencia externa de 10 kΩ conectada a 3.3 V.
#define ENDSTOP_Z      35

// ============================================================================
// CONSTANTES MECÁNICAS Y DE RESOLUCIÓN
// Cálculos basados en: motor de 200 pasos/rev, 1/16 de micropaso,
// relación de reducción 9:1 en rotación, avance de 40 mm por vuelta en Z.
// ============================================================================

// Resolución angular: 200 × 16 × 9 ÷ 360° = 80 pasos por cada grado de rotación
const float PASOS_POR_GRADO  = 80.0;

// Resolución lineal vertical: 200 × 16 ÷ 40 mm = 80 pasos por cada milímetro de recorrido
const float PASOS_POR_MM_Z   = 80.0;

// Distancia de retroceso tras tocar el interruptor:
// se separa el carro esa distancia para liberar el contacto y definir el origen
const float OFFSET_HOME_Z_MM = 7.0;

// Límite máximo de recorrido vertical: altura física que no debe superarse
const float Z_MAX_FISICO     = 200.0;

// ============================================================================
// PARÁMETROS DE VELOCIDAD Y RAMPAS
// ============================================================================

// Tiempo entre pulsos al arrancar y frenar: valor mayor = movimiento más lento
const int DELAY_INICIO_US    = 1500;

// Tiempo entre pulsos a velocidad constante en el elevador
const int DELAY_CRUCERO_Z    = 400;

// Tiempo entre pulsos a velocidad constante en la plataforma giratoria
const int DELAY_CRUCERO_ROT  = 480;

// Cantidad de pasos dedicados a acelerar y desacelerar progresivamente
const int PASOS_RAMPA_DEF    = 350;

// ============================================================================
// ESTADOS DE OPERACIÓN Y VARIABLES GLOBALES
// ============================================================================

// Posibles modos en los que puede encontrarse el equipo
enum SystemState {
  STATE_IDLE,       // En reposo, esperando instrucciones
  STATE_SCANNING,   // Realizando el escaneo automático
  STATE_PAUSED,     // Escaneo interrumpido temporalmente
  STATE_HOMING,     // Buscando el origen mecánico del eje Z
  STATE_ERROR       // Falla detectada, operación detenida por seguridad
};

// Declaraciones para que todos los archivos del programa reconozcan estas variables
// (se asignan en Config.cpp)
extern SystemState currentState;   // Modo de funcionamiento actual del sistema
extern float config_angleStep;    // Ángulo entre mediciones sucesivas (grados)
extern float config_zStep;        // Avance vertical entre capas (milímetros)
extern float config_maxHeight;    // Altura hasta donde se escanea (milímetros)
extern bool config_enableSensorB; // Activación del segundo sensor de medición
extern bool zReferenciado;        // Marca si ya se definió el origen del eje Z

// Variables de seguimiento del recorrido en tiempo real
extern float currentZ;            // Altura actual del cabezal (milímetros)
extern float currentAngle;        // Ángulo de rotación acumulado (grados)
extern unsigned long pointsScanned;// Cantidad de puntos registrados
extern long pasosZActual;         // Posición del eje Z expresada en pasos enteros
extern float config_zOffset;      // Altura de la base o soporte del objeto (milímetros)

#endif // CONFIG_H
