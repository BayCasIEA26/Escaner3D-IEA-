// ============================================================
// GESTIÓN DEL PROCESO DE ESCANEO — Scanner.h
// Propósito: Declarar las funciones públicas que controlan el
//            inicio, pausa, reanudación y ejecución del escaneo.
// ============================================================

#ifndef SCANNER_H
#define SCANNER_H

#include <Arduino.h>

// ============================================================================
// FUNCIONES DE CONTROL DE ESTADO DEL ESCANEO
// ============================================================================

/**
 * Inicia el proceso completo de escaneo 3D.
 * Realiza validaciones de seguridad, fija los parámetros de recorrido,
 * reinicia contadores y posiciona la máquina en la fase de búsqueda de origen.
 */
void startScan();

/**
 * Interrumpe temporalmente el escaneo sin perder la posición ni el progreso.
 * Los motores se mantienen energizados; el sistema queda listo para continuar
 * exactamente donde se detuvo.
 */
void pauseScan();

/**
 * Reanuda un escaneo que fue pausado previamente.
 * Retoma el proceso en la misma fase, ángulo y altura en que quedó,
 * sin reiniciar mediciones ni recorrido.
 */
void resumeScan();

/**
 * Cancela el escaneo y retorna el sistema a reposo de forma segura.
 * Libera la plataforma giratoria para que pueda moverse manualmente,
 * pero mantiene el eje vertical energizado con par de sujeción
 * para evitar que el cabezal caiga por gravedad.
 */
void stopScan();

// ============================================================================
// RUTINA PRINCIPAL DE EJECUCIÓN — Llamada desde el bucle principal
// ============================================================================

/**
 * Avanza un paso en la secuencia del escaneo sin bloquear el programa.
 * Se ejecuta repetidamente dentro de loop(): en cada llamada realiza
 * una acción: buscar origen => medir => girar => elevar => repetir.
 * Coordinación interna por sub-estados sin detener el flujo del sistema.
 */
void runScanner();

#endif // SCANNER_H
