// ============================================================
// MÓDULO DE GESTIÓN DE COMANDOS — CommandHandler.cpp
// Propósito: Recibir, validar y ejecutar cada orden ingresada
//            por el puerto serie; proteger el sistema durante
//            el escaneo y coordinar el control de motores y sensores.
// ============================================================

#include "CommandHandler.h"   // Declaraciones propias del módulo
#include "Sensors.h"          // Acceso a funciones de lectura de sensores
#include "Motors.h"           // Acceso a funciones de control de motores

// === ETAPA 3: Conexión con el gestor del escaneo automático ===
#include "Scanner.h"

// ============================================================
// FUNCIÓN AUXILIAR: Convertir Estado a Texto
// Devuelve el nombre legible del estado actual del sistema.
// ============================================================
String getStateString() {
  switch (currentState) {
    case STATE_IDLE:      return "IDLE";      // En reposo, esperando instrucciones
    case STATE_SCANNING:  return "SCANNING";  // Adquisición de datos en curso
    case STATE_PAUSED:    return "PAUSED";    // Escaneo interrumpido temporalmente
    case STATE_HOMING:    return "HOMING";    // Búsqueda del origen en el eje Z
    case STATE_ERROR:     return "ERROR";     // Falla detectada, operación detenida
    default:              return "UNKNOWN";   // Valor no reconocido
  }
}

// ============================================================================
// FUNCIONES AUXILIARES DE PROTECCIÓN
// ============================================================================

// Indica si hay un escaneo en curso o pausado => ciertas órdenes se bloquean
static bool escaneoActivo() {
  return (currentState == STATE_SCANNING || currentState == STATE_PAUSED);
}

// Comprueba si un comando debe bloquearse durante el escaneo.
// Se permiten en todo momento: PING, STATUS, GET_CONFIG, PAUSE, RESUME, STOP.
static bool bloqueadoDuranteEscaneo(const String &cmd) {
  return cmd == "TEST_SENSOR" ||
         cmd == "HOME" ||
         cmd == "TEST_ROT" ||
         cmd == "TEST_Z" ||
         cmd.startsWith("SET_ANGLE,") ||
         cmd.startsWith("SET_ZSTEP,") ||
         cmd.startsWith("SET_HEIGHT,") ||
         cmd.startsWith("SET_ZOFFSET,") ||
         cmd.startsWith("ENABLE_THETA,") ||
         cmd.startsWith("ENABLE_Z,") ||
         cmd.startsWith("ENABLE_SENSOR_B,") ||
         cmd.startsWith("MOVE_ROT,") ||
         cmd.startsWith("MOVE_Z,");
}

// Interpreta un argumento que SOLO puede ser "0" o "1".
// Evita el comportamiento de toInt() que convierte cualquier texto a 0.
static bool parseEstado01(String texto, int &estado) {
  texto.trim();                         // Eliminar espacios sobrantes
  if (texto == "1") { estado = 1; return true; }
  if (texto == "0") { estado = 0; return true; }
  return false;                         // Cualquier otro valor => inválido
}

// Conversión estricta a número flotante: devuelve verdadero SOLO si
// toda la cadena es un número válido. Previene interpretaciones erróneas.
static bool parseFloatStrict(String s, float &out) {
  s.trim();
  if (s.length() == 0) return false;
  char *end;
  out = strtof(s.c_str(), &end);        // Convertir usando función estándar de C++
  return *end == '\0';                  // ¿Se recorrió toda la cadena sin errores?
}

// ============================================================
// FUNCIÓN PRINCIPAL: Procesar Comando Recibido
// Es llamada desde el bucle principal con cada línea completa recibida.
// ============================================================
void processCommand(String cmd) {
  // 1. Limpiar espacios y saltos al inicio y final
  cmd.trim();
  if (cmd.length() == 0) return;       // Ignorar líneas vacías

  // 2. Convertir todo a mayúsculas => el sistema no distingue entre mayúsculas y minúsculas
  cmd.toUpperCase();

  // --------------------------------------------------------------------------
  // PROTECCIÓN DE ESTADO: Rechazar comandos conflictivos durante escaneo
  // --------------------------------------------------------------------------
  if (escaneoActivo() && bloqueadoDuranteEscaneo(cmd)) {
    Serial.print("ERROR_BUSY,");
    Serial.println(getStateString());   // Informar qué está haciendo el sistema
    return;
  }

  // --------------------------------------------------------------------------
  // SECCIÓN 1: DIAGNÓSTICO Y CONSULTA DE ESTADO
  // --------------------------------------------------------------------------
  
  // Verificar que el sistema responde
  if (cmd == "PING") {
    Serial.println("PONG");
  }
  
  // Consultar el modo de operación actual
  else if (cmd == "STATUS") {
    Serial.print("STATUS,");
    Serial.println(getStateString());
  }
  
  // Medir y mostrar distancia de ambos sensores (milímetros)
  else if (cmd == "TEST_SENSOR") {
    float d1 = readDistance(1);          // Sensor principal
    float d2 = readDistance(2);          // Sensor secundario
    Serial.print("SENSOR,");
    Serial.print(d1, 2); Serial.print(",");
    Serial.println(d2, 2);
  }

  // Reinicia el microcontrolador ESP32 por software y notifica a la GUI
  else if (cmd == "RESET") {
    Serial.println("INFO,ESP_RESETTING");
    delay(50); // Breve pausa para asegurar que el mensaje sea transmitido por serie
    ESP.restart(); // Función nativa de ESP8266/ESP32 para reiniciar el hardware
  }
  
  // --------------------------------------------------------------------------
  // SECCIÓN 2: CONTROL DEL ESCANEO AUTOMÁTICO
  // --------------------------------------------------------------------------
  
  // Iniciar el proceso completo de adquisición
  else if (cmd == "START") {
    startScan();
  }
  
  // Detener temporalmente manteniendo la posición
  else if (cmd == "PAUSE") {
    pauseScan();
  }
  
  // Continuar desde donde se pausó
  else if (cmd == "RESUME") {
    resumeScan();
  }
  
  // Cancelar el escaneo y volver a reposo
  else if (cmd == "STOP") {
    stopScan();
  }
  
  // --------------------------------------------------------------------------
  // SECCIÓN 3: CONFIGURACIÓN DE PARÁMETROS
  // --------------------------------------------------------------------------

  // Definir paso angular entre mediciones (grados)
  else if (cmd.startsWith("SET_ANGLE,")) {
    float val;
    if (parseFloatStrict(cmd.substring(10), val) && val >= 0.1 && val <= 360.0) {
      config_angleStep = val;
      Serial.print("CONFIRM_ANGLE,");
      Serial.println(config_angleStep, 2);
    } else {
      Serial.println("ERROR_INVALID_ANGLE");
    }
  }
  
  // Definir avance vertical entre capas (milímetros)
  else if (cmd.startsWith("SET_ZSTEP,")) {
    float val;
    if (parseFloatStrict(cmd.substring(10), val) && val >= 0.1 && val <= 50.0) {
      config_zStep = val;
      Serial.print("CONFIRM_ZSTEP,");
      Serial.println(config_zStep, 2);
    } else {
      Serial.println("ERROR_INVALID_ZSTEP");
    }
  }
  
  // Definir altura máxima del objeto a escanear (milímetros)
  else if (cmd.startsWith("SET_HEIGHT,")) {
    float val = cmd.substring(11).toFloat();
    if (val > 0 && val <= Z_MAX_FISICO) {  // Validar contra límite mecánico real
      config_maxHeight = val;
      Serial.print("CONFIRM_HEIGHT,");
      Serial.println(config_maxHeight, 2);
    } else {
      Serial.println("ERROR_INVALID_HEIGHT");
    }
  }
  
  // Mostrar todos los parámetros actuales
  else if (cmd == "GET_CONFIG") {
    Serial.print("CONFIG,");
    Serial.print(config_angleStep, 2);   Serial.print(",");
    Serial.print(config_zStep, 2);       Serial.print(",");
    Serial.print(config_maxHeight, 2);   Serial.print(",");
    Serial.println(config_zOffset, 2);   
  }

  // Definir altura de la base o soporte del objeto (milímetros)
  else if (cmd.startsWith("SET_ZOFFSET,")) {
    float val;
    if (parseFloatStrict(cmd.substring(12), val) && val >= 0.0 && val <= 100.0) {
      config_zOffset = val;
      Serial.print("CONFIRM_ZOFFSET,");
      Serial.println(config_zOffset, 2);
    } else {
      Serial.println("ERROR_INVALID_ZOFFSET_FORMAT");
    }
  }

  // --------------------------------------------------------------------------
  // SECCIÓN 4: HABILITACIÓN DE MOTORES Y SENSORES
  // --------------------------------------------------------------------------
  // Activar o liberar la plataforma giratoria (1 = activar, 0 = liberar)
  else if (cmd.startsWith("ENABLE_THETA,")) {
    int estado;
    if (parseEstado01(cmd.substring(13), estado)) {
      enableMotorTheta(estado == 1);
      Serial.print("CONFIRM_ENABLE_THETA,"); Serial.println(estado);
    } else {
      Serial.println("ERROR_INVALID_ENABLE_VALUE");
    }
  }

  // Activar o liberar el elevador vertical
  else if (cmd.startsWith("ENABLE_Z,")) {
    int estado;
    if (parseEstado01(cmd.substring(9), estado)) {
      enableMotorZ(estado == 1);
      Serial.print("CONFIRM_ENABLE_Z,"); Serial.println(estado);
    } else {
      Serial.println("ERROR_INVALID_ENABLE_VALUE");
    }
  }

  // Activar o desactivar el segundo sensor de medición
  else if (cmd.startsWith("ENABLE_SENSOR_B,")) {
    int estado;
    if (parseEstado01(cmd.substring(16), estado)) {
      config_enableSensorB = (estado == 1);
      Serial.print("CONFIRM_ENABLE_SENSOR_B,"); Serial.println(estado);
    } else {
      Serial.println("ERROR_INVALID_ENABLE_VALUE");
    }
  }

  // --------------------------------------------------------------------------
  // SECCIÓN 5: MOVIMIENTOS MANUALES Y BÚSQUEDA DE ORIGEN
  // --------------------------------------------------------------------------
  // Ejecutar la rutina de referencia del eje vertical
  else if (cmd == "HOME") {
    Serial.println("INFO,HOMING_START");
    if (ejecutarHomingZ()) {
      Serial.println("BACK_HOME");       // Finalizó con éxito
    } else {
      Serial.println("ERROR_HOMING_FAILED"); // No se encontró el interruptor
    }
  }

  // Prueba: giro completo de 360° para verificar alineación y suavidad
  else if (cmd == "TEST_ROT") {
    enableMotorTheta(true);
    Serial.println("INFO,ROTATING_360");
    long pasosVuelta = 360.0 * PASOS_POR_GRADO;
    moverConRampa(STEP_THETA, DIR_THETA, pasosVuelta, true, DELAY_INICIO_US, DELAY_CRUCERO_ROT, PASOS_RAMPA_DEF);
    Serial.println("OK_TEST_ROT");
  }

  // Prueba: subir y bajar 20 mm para verificar el elevador
  else if (cmd == "TEST_Z") {
    enableMotorZ(true);
    Serial.println("INFO,MOVING_Z_TEST");
    long pasosTest = 20.0 * PASOS_POR_MM_Z;
    moverConRampa(STEP_Z, DIR_Z, pasosTest, true, DELAY_INICIO_US, DELAY_CRUCERO_Z, PASOS_RAMPA_DEF);
    delay(500);  // Pausa entre subida y bajada
    moverConRampa(STEP_Z, DIR_Z, pasosTest, false, DELAY_INICIO_US, DELAY_CRUCERO_Z, PASOS_RAMPA_DEF);
    Serial.println("OK_TEST_Z");
  }

  // Girar la plataforma un ángulo determinado (positivo = horario, negativo = antihorario)
  else if (cmd.startsWith("MOVE_ROT,")) {
    float grados;
    if (!parseFloatStrict(cmd.substring(9), grados)) {
      Serial.println("ERROR_INVALID_MOVE_FORMAT");
      return;
    }
    bool dir = grados >= 0;
    long pasos = abs(grados) * PASOS_POR_GRADO;
    enableMotorTheta(true);
    Serial.print("MOVING_ROT,"); Serial.println(grados, 2);
    moverConRampa(STEP_THETA, DIR_THETA, pasos, dir, DELAY_INICIO_US, DELAY_CRUCERO_ROT, PASOS_RAMPA_DEF);
    Serial.println("OK_MOVE_ROT");
  }

  // Desplazar el elevador una distancia determinada (positivo = subir, negativo = bajar)
  else if (cmd.startsWith("MOVE_Z,")) {
    if (!zReferenciado) {               // No se permite sin haber definido el origen
      Serial.println("ERROR_Z_NOT_HOMED");
      return;
    }

    float mm = cmd.substring(7).toFloat();
    
    // Cálculo en pasos enteros para evitar error acumulado por redondeo
    long pasosMovimiento = lroundf(abs(mm) * PASOS_POR_MM_Z);
    float mmReal = (float)pasosMovimiento / PASOS_POR_MM_Z;
    float nuevaAlturaEstimada = currentZ + (mm >= 0 ? mmReal : -mmReal);

    // Verificar que no se supere el recorrido físico
    if (nuevaAlturaEstimada < 0.0 || nuevaAlturaEstimada > Z_MAX_FISICO) {
      Serial.print("ERROR_Z_OUT_OF_BOUNDS,CURRENT_Z,");
      Serial.print(currentZ, 2);
      Serial.print(",TARGET_Z,");
      Serial.println(nuevaAlturaEstimada, 2);
    } else {
      bool dir = mm >= 0;
      enableMotorZ(true);
      
      Serial.print("MOVING_Z,"); Serial.println(mmReal, 2);
      moverConRampa(STEP_Z, DIR_Z, pasosMovimiento, dir, DELAY_INICIO_US, DELAY_CRUCERO_Z, PASOS_RAMPA_DEF);
      
      // Actualizar posición de forma sincronizada en pasos y milímetros
      pasosZActual += (dir ? pasosMovimiento : -pasosMovimiento);
      currentZ = (float)pasosZActual / PASOS_POR_MM_Z;
      
      Serial.println("OK_MOVE_Z");
    }
  }

  // --------------------------------------------------------------------------
  // SECCIÓN 6: COMANDO NO RECONOCIDO
  // --------------------------------------------------------------------------
  else {
    Serial.print("ERROR_UNKNOWN_COMMAND: ");
    Serial.println(cmd);
  }
}
