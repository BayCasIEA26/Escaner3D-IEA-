// ============================================================
// ESCÁNER 3D DE PERFILADO VERTICAL CON PLATAFORMA ROTATORIA
// Archivo Principal: Escaner3D.ino
// Proyecto de Grado
// Fecha: 2026-11-05
// Propósito: Programa principal. Coordina la inicialización del sistema,
//            la recepción de instrucciones por el puerto serie y la
//            ejecución del proceso de escaneo mediante máquina de estados.
// ============================================================

#include <Arduino.h>              // Entorno base de programación Arduino
#include "Config.h"               // Constantes, pines, estados y variables globales
#include "Motors.h"               // Control de motores y rutina de origen del eje Z
#include "Sensors.h"              // Inicialización y lectura de sensores VL53L0X
#include "CommandHandler.h"       // Intérprete de comandos recibidos por el usuario
#include "Scanner.h"              // Gestión del proceso automático de escaneo

// ============================================================
// BÚFER DE RECEPCIÓN DEL PUERTO SERIE
// Acumula caracteres recibidos hasta formar una línea completa.
// ============================================================
const int MAX_COMMAND_LENGTH = 64;  // Longitud máxima admitida por cada instrucción
char serialBuffer[MAX_COMMAND_LENGTH];  // Arreglo de almacenamiento temporal
int bufferIndex = 0;                   // Posición de escritura actual en el búfer

// ============================================================
// FUNCIÓN DE INICIALIZACIÓN — Se ejecuta UNA sola vez al encender
// ============================================================
void setup() {
  // Iniciar comunicación serie a velocidad de 115 200 baudios
  Serial.begin(115200);
  
  // Esperar hasta 3 segundos a que se establezca la conexión con el monitor serie
  // (útil en conexión USB; en conexión nativa continúa inmediatamente)
  while (!Serial && millis() < 3000);

  // Activar pines, resolución de movimiento y energización de los motores
  initMotors();

  // Inicializar bus I2C y configurar direcciones de los sensores VL53L0X
  // Si la inicialización falla, el sistema se detiene en bucle indefinido
  // como medida de seguridad: no se puede escanear sin mediciones válidas.
  if (!initSensors()) {
    Serial.println("ERROR_INIT_SENSORS");
    while (1) {
      delay(1000); // Bloqueo de seguridad si falla la inicialización I2C
    }
  }

  // Notificar al usuario que el equipo está listo para recibir instrucciones
  Serial.println("SYSTEM_READY");
}

// ============================================================
// BUCLE PRINCIPAL — Se repite continuamente
// ============================================================
void loop() {
  // ----------------------------------------------------------
  // ETAPA 1: RECEPCIÓN DE INSTRUCCIONES POR PUERTO SERIE
  // Lee carácter por carácter conforme llega. Al detectar el
  // final de línea, envía el texto completo para su procesamiento.
  // ----------------------------------------------------------
  while (Serial.available() > 0) {
    char incomingChar = Serial.read();  // Leer un carácter del búfer de entrada

    // Si se recibe salto de línea => línea completa recibida
    if (incomingChar == '\n') {
      serialBuffer[bufferIndex] = '\0'; // Agregar terminador nulo para formar cadena válida
      String incomingCmd = String(serialBuffer); // Convertir a formato de texto
      processCommand(incomingCmd);      // Enviar al módulo de interpretación
      bufferIndex = 0;                  // Reiniciar índice para la próxima instrucción
    } 
    // Ignorar retorno de carro para compatibilidad con distintos sistemas
    else if (incomingChar != '\r') {
      // Almacenar carácter solo si hay espacio disponible
      if (bufferIndex < MAX_COMMAND_LENGTH - 1) {
        serialBuffer[bufferIndex++] = incomingChar;
      } else {
        // Desbordamiento evitado: reiniciar búfer si el comando es excesivamente largo
        bufferIndex = 0;
      }
    }
  }

  // ----------------------------------------------------------
  // ETAPA 2: AVANCE DEL ESCANEO AUTOMÁTICO
  // Llama a la máquina de estados en cada iteración.
  // Según el estado actual, realiza la acción correspondiente:
  // girar, medir, elevar o finalizar.
  // ----------------------------------------------------------
  runScanner();
}
