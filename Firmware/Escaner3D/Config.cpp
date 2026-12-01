// ============================================================
// ASIGNACIÓN DE VARIABLES GLOBALES — Config.cpp
// Propósito: Reservar memoria y establecer los valores iniciales
//            de todas las variables compartidas por el programa.
// Estos valores pueden modificarse durante la ejecución según
// las instrucciones recibidas por el puerto serie.
// ============================================================

#include "Config.h"

// ============================================================
// ESTADO Y CONFIGURACIÓN DEL SISTEMA
// ============================================================

// Modo de operación actual: al encender, el equipo queda en reposo
// a la espera de recibir instrucciones.
SystemState currentState = STATE_IDLE;

// Ángulo que gira la plataforma entre cada medición. Valor por defecto: 1 grado.
float config_angleStep = 1.0;

// Distancia que sube el cabezal al finalizar cada vuelta completa. Valor por defecto: 1 milímetro.
float config_zStep = 1.0;

// Altura máxima hasta donde se realiza el escaneo. Valor por defecto: 100 milímetros.
float config_maxHeight = 100.0;

// Activación del segundo sensor: si es verdadero, se toman lecturas de ambos sensores;
// si es falso, solo se utiliza el sensor principal. Valor por defecto: activado.
bool config_enableSensorB = true;

// Bandera de referencia del eje vertical: indica si ya se ejecutó la búsqueda
// del origen mecánico. Si es falsa, se bloquean movimientos y escaneo para evitar
// desalineaciones o colisiones. Valor por defecto: sin referenciar.
bool zReferenciado = false;

// ============================================================
// SEGUIMIENTO DE POSICIÓN Y PROGRESO
// ============================================================

// Altura actual del cabezal de medición, expresada en milímetros
// desde el punto de referencia cero.
float currentZ = 0.0;

// Ángulo acumulado de rotación de la plataforma durante la vuelta en curso,
// expresado en grados sexagesimales.
float currentAngle = 0.0;

// Cantidad total de puntos de medición registrados desde que inició el escaneo.
unsigned long pointsScanned = 0;

// Posición del eje vertical expresada en pasos enteros del motor.
// Se utiliza internamente para evitar errores de redondeo acumulados.
long pasosZActual = 0;

// Altura del soporte o base donde se coloca el objeto a escanear.
// Se suma a la altura recorrida para obtener la coordenada real. Valor por defecto: 0 milímetros.
float config_zOffset = 0.0;
