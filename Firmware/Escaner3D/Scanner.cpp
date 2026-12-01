// ============================================================
// GESTIÓN DEL PROCESO DE ESCANEO AUTOMÁTICO — Scanner.cpp
// Propósito: Coordinar la búsqueda de origen, el giro paso a paso,
//            la lectura de sensores y el avance capa por capa sin
//            acumular errores de posición.
// ============================================================

#include "Scanner.h"
#include "Config.h"
#include "Motors.h"
#include "Sensors.h"

// Desfase físico vertical entre el Sensor 1 (A) y el Sensor 2 (B) en milímetros.
#define SENSOR_OFFSET_Z 11.0

// Sub-estados internos para coordinar movimiento y lectura sin bloquear el programa
enum ScanSubState {
  SCAN_SUB_HOME,      // Buscar el origen mecánico del eje Z
  SCAN_SUB_MEASURE,   // Tomar mediciones con los sensores
  SCAN_SUB_ROTATE,    // Girar la plataforma al siguiente ángulo
  SCAN_SUB_ELEVATE,   // Subir el cabezal a la siguiente capa
  SCAN_SUB_COMPLETE   // Escaneo finalizado
};

// Estado interno actual del escaneo
static ScanSubState subState = SCAN_SUB_HOME;

// ============================================================================
// VARIABLES DE CONTROL VERTICAL — Todo en pasos enteros para evitar deriva
// ============================================================================

// Posición inicial en pasos de la banda de lectura actual del sensor B
static long bandStartPasos = 0;

// Avance por capa convertido a pasos, fijado al iniciar el escaneo
static long zStepPasos = 80;        // avance por capa
static long bandaPasos = 880;       // 11 mm (SENSOR_OFFSET_Z) expresado en pasos
static long maxAlturaPasos = 8000;  // altura máxima de recorrido expresada en pasos

// ============================================================================
// VARIABLES DE CONTROL ANGULAR — Sin acumulación de error
// ============================================================================

// Número de muestra dentro de la vuelta actual (0 = posición de partida)
static int idxAngulo = 0;

// Cantidad de lecturas por vuelta completa, calculada al iniciar
static int muestrasPorVuelta = 1;

// Copia del paso angular fijada al iniciar: si se cambia durante el escaneo,
// no altera la geometría de la vuelta en curso
static float pasoAngularEscaneo = 1.0f;

// ============================================================================
// FUNCIONES DE CONTROL PÚBLICAS
// ============================================================================

// Iniciar un nuevo escaneo
void startScan() {
  // Evitar reiniciar si ya está escaneando
  if (currentState == STATE_SCANNING) {
    Serial.println("ERROR_ALREADY_SCANNING");
    return;
  }

  // Si está pausado, pedir RESUME o STOP antes de reiniciar
  if (currentState == STATE_PAUSED) {
    Serial.println("ERROR_SCAN_PAUSED_USE_RESUME_OR_STOP");
    return;
  }

  // Validar que la base no supere la altura máxima
  if (config_zOffset >= config_maxHeight) {
    Serial.println("ERROR_ZOFFSET_GE_HEIGHT");
    return;
  }

  // Validar que la altura total no exceda el límite físico del equipo
  if ((config_maxHeight + config_zOffset) > Z_MAX_FISICO) {
    Serial.println("ERROR_HEIGHT_PLUS_OFFSET_EXCEEDS_Z_MAX");
    return;
  }
  
  // Inicializar estado y contadores
  currentState = STATE_SCANNING;
  subState = SCAN_SUB_HOME;
  currentZ = 0.0;
  currentAngle = 0.0;
  pointsScanned = 0;

  // Convertir y fijar parámetros verticales a pasos enteros
  pasosZActual = lroundf(config_zOffset * PASOS_POR_MM_Z);
  bandStartPasos = pasosZActual;
  zStepPasos = lroundf(config_zStep * PASOS_POR_MM_Z);
  if (zStepPasos < 1) zStepPasos = 1;   // Evitar avance cero que detendría el escaneo
  bandaPasos = lroundf(SENSOR_OFFSET_Z * PASOS_POR_MM_Z);
  maxAlturaPasos = lroundf(config_maxHeight * PASOS_POR_MM_Z);

  // Altura total = altura del objeto + altura del soporte
  maxAlturaPasos = lroundf((config_maxHeight + config_zOffset) * PASOS_POR_MM_Z);

  // Calcular cantidad de lecturas por vuelta
  // Tolerancia -0.001 evita una lectura extra por error de redondeo flotante
  pasoAngularEscaneo = config_angleStep;
  muestrasPorVuelta = (int)ceilf(360.0f / pasoAngularEscaneo - 0.001f);
  if (muestrasPorVuelta < 1) muestrasPorVuelta = 1;
  idxAngulo = 0;
  
  Serial.println("INFO,SCAN_STARTED");
}

// Pausar el escaneo en curso
void pauseScan() {
  if (currentState == STATE_SCANNING) {
    currentState = STATE_PAUSED;
    Serial.println("INFO,SCAN_PAUSED");
  } else {
    Serial.println("ERROR_NOT_SCANNING");
  }
}

// Reanudar un escaneo pausado
void resumeScan() {
  if (currentState == STATE_PAUSED) {
    currentState = STATE_SCANNING;
    Serial.println("INFO,SCAN_RESUMED");
  } else {
    Serial.println("ERROR_NOT_PAUSED");
  }
}

// Cancelar el escaneo y volver a reposo
void stopScan() {
  if (currentState == STATE_SCANNING || currentState == STATE_PAUSED) {
    currentState = STATE_IDLE;
    subState = SCAN_SUB_HOME;
    
    // Liberar solo la plataforma; el eje Z se mantiene energizado
    // para evitar que caiga por gravedad
    enableMotorTheta(false);
    
    Serial.println("INFO,SCAN_STOPPED");
  } else {
    Serial.println("ERROR_NOT_SCANNING");
  }
}

// ============================================================================
// MÁQUINA DE ESTADOS PRINCIPAL — Se llama repetidamente desde el bucle principal
// ============================================================================
void runScanner() {
  // Solo avanzar si se está ejecutando un escaneo activo
  if (currentState != STATE_SCANNING) return;

  switch (subState) {

    // PASO 1: Buscar el origen mecánico antes de empezar a medir
    case SCAN_SUB_HOME:
      Serial.println("INFO,HOMING_BEFORE_SCAN");
      if (ejecutarHomingZ()) {
        currentState = STATE_SCANNING; // Restablecer estado tras homing
        currentZ = 0.0;
        pasosZActual = 0;
        bandStartPasos = 0;
        currentAngle = 0.0;
        idxAngulo = 0;

        // Elevar hasta la altura del soporte/base
        if (config_zOffset > 0.0) {
          long pasosOffset = lroundf(config_zOffset * PASOS_POR_MM_Z);
          pasosZActual = pasosOffset;
          currentZ = config_zOffset;
          enableMotorZ(true);
          moverConRampa(STEP_Z, DIR_Z, pasosOffset, true, DELAY_INICIO_US, DELAY_CRUCERO_Z, PASOS_RAMPA_DEF);
          delay(50);
          Serial.print("INFO,Z_OFFSET_APPLIED,");
          Serial.println(config_zOffset, 2);
        }

        bandStartPasos = pasosZActual;
        subState = SCAN_SUB_MEASURE;
        Serial.println("INFO,STARTING_POINT_ACQUISITION");
      } else {
        Serial.println("ERROR_HOMING_FAILED");
        currentState = STATE_ERROR;
      }
      break;

    // PASO 2: Leer los sensores y enviar los datos por el puerto serie
    case SCAN_SUB_MEASURE: {
      bool b1 = false, b2 = false;
      float dist1 = readDistance(1, &b1);
      float dist2 = -1.0;

      // Altura relativa restando el offset para que la base sea Z = 0
      float zA = currentZ - config_zOffset;
      float zB = currentZ + SENSOR_OFFSET_Z - config_zOffset;

      // Determinar lectura del sensor B según su activación y rango
      if (!config_enableSensorB) {
        dist2 = -1.0;
      } else if (zB > config_maxHeight) {
        dist2 = -3.0; // Fuera de rango de altura configurada
      } else {
        dist2 = readDistance(2, &b2);
      }

      // Enviar trama de datos: zA, zB, ángulo, distancias y banderas de borde
      Serial.print("DATA,");
      Serial.print(zA, 2);            Serial.print(",");
      Serial.print(zB, 2);            Serial.print(",");
      Serial.print(currentAngle, 2);  Serial.print(",");
      Serial.print(dist1, 2);         Serial.print(",");
      Serial.print(dist2, 2);         Serial.print(",");
      Serial.print(b1 ? 1 : 0);       Serial.print(",");
      Serial.println(b2 ? 1 : 0);

      Serial.flush();

      pointsScanned += config_enableSensorB ? 2 : 1; 
      subState = SCAN_SUB_ROTATE;
      break;
    }

    // PASO 3: Girar la plataforma al siguiente ángulo
    // Movimiento calculado entre posiciones absolutas en pasos enteros
    // => la suma de todos los giros de una vuelta es exactamente 360°
    case SCAN_SUB_ROTATE: {
      idxAngulo++;
      bool vueltaCompleta = (idxAngulo >= muestrasPorVuelta);

      long pasosInicio = lroundf((idxAngulo - 1) * pasoAngularEscaneo * PASOS_POR_GRADO);
      long pasosFin = vueltaCompleta
          ? lroundf(360.0f * PASOS_POR_GRADO)                  // Cerrar vuelta exacta
          : lroundf(idxAngulo * pasoAngularEscaneo * PASOS_POR_GRADO);

      long pasos = pasosFin - pasosInicio;

      enableMotorTheta(true);
      moverConRampa(STEP_THETA, DIR_THETA, pasos, true, DELAY_INICIO_US, DELAY_CRUCERO_ROT, PASOS_RAMPA_DEF);

      delay(35); // Estabilización tras el movimiento

      if (!vueltaCompleta) {
        // Ángulo real calculado desde pasos exactos, no desde flotante acumulado
        currentAngle = (float)pasosFin / PASOS_POR_GRADO;
        subState = SCAN_SUB_MEASURE;
      } else {
        // Vuelta cerrada: reiniciar índice y ángulo a cero
        idxAngulo = 0;
        currentAngle = 0.0f;
        subState = SCAN_SUB_ELEVATE;
      }
      break;
    }

    // PASO 4: Subir el cabezal a la siguiente capa
    // Salto inteligente: cuando el sensor B queda fuera de rango, se suma el desfase
    case SCAN_SUB_ELEVATE: {
      long nextPasos = pasosZActual + zStepPasos;

      // Si el sensor B está activo y se aproxima el límite de su banda,
      // adelantar el desfase para mantener lecturas válidas
      if (config_enableSensorB) {
        if ((nextPasos - bandStartPasos) >= bandaPasos) {
          nextPasos += bandaPasos;              // Paso normal + salto inteligente
          bandStartPasos = nextPasos;
        }
      }

      if (nextPasos <= maxAlturaPasos) {
        long pasosZ = nextPasos - pasosZActual; // Movimiento exacto en pasos
        pasosZActual = nextPasos;
        currentZ = (float)pasosZActual / PASOS_POR_MM_Z; // Altura real desde pasos

        enableMotorZ(true);
        moverConRampa(STEP_Z, DIR_Z, pasosZ, true, DELAY_INICIO_US, DELAY_CRUCERO_Z, PASOS_RAMPA_DEF);

        delay(35);
        
        // Informar progreso de altura relativa del objeto
        float alturaRelativaObjeto = currentZ - config_zOffset;
        Serial.print("INFO,PROGRESS_Z,");
        Serial.print(alturaRelativaObjeto, 2);
        Serial.print("/");
        Serial.println(config_maxHeight, 2);

        subState = SCAN_SUB_MEASURE;
      } else {
        subState = SCAN_SUB_COMPLETE; // Altura máxima alcanzada
      }
      break;
    }

    // PASO 5: Escaneo finalizado
    case SCAN_SUB_COMPLETE: {
      Serial.print("INFO,SCAN_COMPLETED,TOTAL_POINTS,");
      Serial.println(pointsScanned);

      // Volver a la posición de origen como verificación final
      if (ejecutarHomingZ()) {
        Serial.println("INFO,HOMING_RETURN_SUCCESS");
        currentState = STATE_IDLE;
      } else {
        Serial.println("ERROR_HOMING_RETURN_FAILED");
        currentState = STATE_ERROR; // Mantener error visible
      }
      
      // Liberar plataforma; el eje Z permanece energizado
      enableMotorTheta(false);
      break;
    }
  }
}
