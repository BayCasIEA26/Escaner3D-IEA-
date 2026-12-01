// ============================================================
// CABECERA DEL MÓDULO DE GESTIÓN DE COMANDOS — CommandHandler.h
// Propósito: Declarar las funciones accesibles desde otros archivos
//            para interpretar instrucciones y consultar el estado del sistema.
// ============================================================

#ifndef COMMAND_HANDLER_H
#define COMMAND_HANDLER_H

#include "Config.h"  // Acceso a la definición de estados y variables globales

// ============================================================
// FUNCIÓN PRINCIPAL DE PROCESAMIENTO
// Recibe una línea de texto completa desde el programa principal,
// la interpreta y ejecuta la acción correspondiente: configurar,
// mover motores, leer sensores o controlar el escaneo.
// ============================================================
void processCommand(String cmd);

// ============================================================
// CONSULTA DE ESTADO EN FORMATO DE TEXTO
// Convierte el valor interno del estado del sistema en una cadena
// legible para mostrar por el puerto serie al usuario.
// ============================================================
String getStateString();

#endif // COMMAND_HANDLER_H
