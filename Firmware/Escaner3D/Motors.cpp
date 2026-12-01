// ============================================================
// CONTROL DE MOTORES Y RUTINA DE ORIGEN — Motors.cpp
// Propósito: Configurar pines, resolución de movimiento,
//            energización de ejes, desplazamientos con rampa
//            y búsqueda del origen del eje vertical.
// ============================================================

#include "Motors.h"
#include "Config.h"

// ============================================================
// INICIALIZACIÓN COMPLETA DE LOS EJES
// Configura todas las conexiones físicas, establece el modo
// de micropaso y define el estado de energización al encender.
// ============================================================
void initMotors() {
  // --------------------------------------------------------------------------
  // CONFIGURACIÓN DE PINES - PLATAFORMA GIRATORIA (THETA)
  // Cada pin se define como salida para enviar señales al controlador A4988.
  // --------------------------------------------------------------------------
  pinMode(STEP_THETA, OUTPUT);   // Pin de pulsos de movimiento
  pinMode(DIR_THETA, OUTPUT);    // Pin de selección de sentido de giro
  pinMode(ENABLE_THETA, OUTPUT);  // Pin de habilitación de energización
  pinMode(MS1_THETA, OUTPUT);     // Pin de selección de resolución — bit 1
  pinMode(MS2_THETA, OUTPUT);     // Pin de selección de resolución — bit 2
  pinMode(MS3_THETA, OUTPUT);     // Pin de selección de resolución — bit 3

  // --------------------------------------------------------------------------
  // CONFIGURACIÓN DE PINES - EJE VERTICAL (Z)
  // --------------------------------------------------------------------------
  pinMode(STEP_Z, OUTPUT);        // Pin de pulsos de movimiento del elevador
  pinMode(DIR_Z, OUTPUT);         // Pin de selección de sentido de desplazamiento
  pinMode(ENABLE_Z, OUTPUT);       // Pin de habilitación del eje vertical
  pinMode(MS1_Z, OUTPUT);         // Pin de selección de resolución — bit 1
  pinMode(MS2_Z, OUTPUT);         // Pin de selección de resolución — bit 2
  pinMode(MS3_Z, OUTPUT);         // Pin de selección de resolución — bit 3

  // --------------------------------------------------------------------------
  // CONFIGURACIÓN FIN DE CARRERA (ENDSTOP Z)
  // Configurado como entrada simple. Requiere resistencia de Pull-Up externa (10k a 3.3V)
  // --------------------------------------------------------------------------
  pinMode(ENDSTOP_Z, INPUT);

  // Ajuste inicial de resolución a 1/16 de paso en ambos drivers:
  // MS1=ALTO, MS2=ALTO, MS3=ALTO → máxima resolución de movimiento
  setMicrosteppingTheta(HIGH, HIGH, HIGH);
  setMicrosteppingZ(HIGH, HIGH, HIGH);

  // ESTRATEGIA DE ENERGIZACIÓN AL INICIAR:
  // 1. Eje Z se energiza inmediatamente (nivel BAJO) para sostener el peso del carro
  //    y evitar caídas por gravedad.
  enableMotorZ(true);

  // 2. Plataforma permanece libre (nivel ALTO) para ahorrar energía
  //    y permitir mover la mesa manualmente si es necesario.
  enableMotorTheta(false);
}

// ============================================================
// CONFIGURACIÓN DE MICROPASO — EJE DE ROTACIÓN
// Establece la resolución de movimiento mediante los pines MS1, MS2 y MS3.
// ============================================================
void setMicrosteppingTheta(bool ms1, bool ms2, bool ms3) {
  digitalWrite(MS1_THETA, ms1);  // Asignar estado al bit 1
  digitalWrite(MS2_THETA, ms2);  // Asignar estado al bit 2
  digitalWrite(MS3_THETA, ms3);  // Asignar estado al bit 3
}

// ============================================================
// CONFIGURACIÓN DE MICROPASO — EJE VERTICAL
// ============================================================
void setMicrosteppingZ(bool ms1, bool ms2, bool ms3) {
  digitalWrite(MS1_Z, ms1);  // Asignar estado al bit 1
  digitalWrite(MS2_Z, ms2);  // Asignar estado al bit 2
  digitalWrite(MS3_Z, ms3);  // Asignar estado al bit 3
}

// ============================================================
// HABILITACIÓN DEL MOTOR DE ROTACIÓN
// En drivers A4988:
//   Nivel BAJO  = Circuito activo => el motor mantiene posición con par
//   Nivel ALTO  = Salidas desenergizadas => el motor gira libremente
// ============================================================
void enableMotorTheta(bool enable) {
  digitalWrite(ENABLE_THETA, enable ? LOW : HIGH);
}

// ============================================================
// HABILITACIÓN DEL MOTOR DEL EJE VERTICAL
// ============================================================
void enableMotorZ(bool enable) {
  digitalWrite(ENABLE_Z, enable ? LOW : HIGH);
}

// ============================================================
// HABILITACIÓN GLOBAL DE AMBOS EJES
// Activa o desenergiza los dos motores al mismo tiempo.
// ============================================================
void enableAllMotors(bool enable) {
  enableMotorTheta(enable);
  enableMotorZ(enable);
}

// ============================================================================
// DESPLAZAMIENTO CON PERFIL TRAPEZOIDAL DE VELOCIDAD
// Acelera desde velocidad inicial hasta velocidad de crucero,
// mantiene velocidad constante y desacelera suavemente antes de detenerse.
// Mantiene la ejecución hasta completar el recorrido.
// ============================================================================
void moverConRampa(int pinStep, int pinDir, long pasos, bool direccion,
                   int delayInicioUs, int delayObjetivoUs, int pasosRampa) {
  // Validación de seguridad: Si no hay pasos que recorrer, salir sin acción
  if (pasos <= 0) return;

  // Fijar el sentido de rotación antes de enviar cualquier pulso
  digitalWrite(pinDir, direccion ? HIGH : LOW);

  // Protección: La rampa de aceleración y desaceleración no puede ocupar
  // más de la mitad del recorrido total. Si excede, se reduce automáticamente.
  if (pasosRampa > pasos / 2) {
    pasosRampa = pasos / 2;
  }

  int delayActual = delayInicioUs;  // Retardo entre pulsos — comienza en valor de arranque

  // Cálculo del decremento por paso: cuánto se reduce el tiempo entre pulsos
  // en cada paso durante la fase de aceleración
  float pasoDecremento = (pasosRampa > 0) ? (float)(delayInicioUs - delayObjetivoUs) / pasosRampa : 0;

  // Bucle principal: recorrer paso a paso hasta completar el desplazamiento
  for (long i = 0; i < pasos; i++) {
    // ------------------------------------------------------------------------
    // GENERACIÓN DEL PULSO DE MOVIMIENTO
    // Duración mínima de 2 microsegundos en ALTO para que el driver A4988
    // reconozca la señal de forma confiable.
    // ------------------------------------------------------------------------
    digitalWrite(pinStep, HIGH);
    delayMicroseconds(2);
    digitalWrite(pinStep, LOW);

    // ------------------------------------------------------------------------
    // CÁLCULO DE VELOCIDAD POR ETAPAS
    // ------------------------------------------------------------------------

    // FASE 1: RAMPA DE ACELERACIÓN
    // Disminuye progresivamente el tiempo entre pulsos => aumenta velocidad
    if (i < pasosRampa) {
      delayActual = delayInicioUs - (int)(i * pasoDecremento);
    }
    // FASE 3: RAMPA DE DESACELERACIÓN
    // Aumenta progresivamente el tiempo entre pulsos => reduce velocidad
    else if (i >= (pasos - pasosRampa)) {
      long pasosRestantes = pasos - 1 - i;
      delayActual = delayObjetivoUs + (int)((pasosRampa - pasosRestantes) * pasoDecremento);
    }
    // FASE 2: VELOCIDAD DE CRUCERO
    // Fuera de las zonas de cambio, se mantiene el retardo fijo => velocidad constante
    else {
      delayActual = delayObjetivoUs;
    }

    // Esperar el tiempo calculado antes del siguiente pulso
    // Define la frecuencia de pulsos y por tanto la velocidad instantánea
    delayMicroseconds(delayActual);
  }
}

// ============================================================================
// RUTINA DE BÚSQUEDA DEL ORIGEN — EJE VERTICAL
// Desciende hasta activar el interruptor de límite inferior, retrocede
// y establece esa posición como el punto cero de referencia absoluto.
// ============================================================================
bool ejecutarHomingZ() {
  // Cambiar el estado del sistema a modo de referencia
  currentState = STATE_HOMING;

  // Asegurar que el motor del elevador tenga activada la energización
  enableMotorZ(true);

  // Definir dirección hacia abajo, hacia el interruptor físico
  digitalWrite(DIR_Z, LOW);

  // Límite de seguridad: recorrido máximo de 250 mm. Si se supera sin
  // activar el interruptor, se detiene para evitar daños en la estructura.
  long maxPasosSeguridad = 200 * PASOS_POR_MM_Z;
  long contadorPasos = 0;

  // BÚSQUEDA: Desplazarse paso a paso mientras el interruptor no se active
  // El interruptor pasa a nivel BAJO al ser presionado
  while (digitalRead(ENDSTOP_Z) == HIGH) {
    digitalWrite(STEP_Z, HIGH);
    delayMicroseconds(2);
    digitalWrite(STEP_Z, LOW);
    // Velocidad moderada constante durante el descenso
    // permite detener con precisión al tocar el interruptor
    delayMicroseconds(500);

    contadorPasos++;

    // Si se agota el recorrido de seguridad sin encontrar el interruptor
    if (contadorPasos > maxPasosSeguridad) {
      currentState = STATE_ERROR;
      return false;
    }
  }

  // Pausa breve tras el contacto: permite que las vibraciones mecánicas
  // se disipen antes de retroceder
  delay(100);

  // RETIRO DE SEGURIDAD: Subir la distancia de offset definida para
  // liberar el interruptor y establecer el punto de partida
  long pasosOffset = OFFSET_HOME_Z_MM * PASOS_POR_MM_Z;
  moverConRampa(STEP_Z, DIR_Z, pasosOffset, true, DELAY_INICIO_US, DELAY_CRUCERO_Z, 100);

  // SINCRONIZACIÓN A CERO ABSOLUTO: Actualizar simultáneamente
  // la posición física y la lógica para evitar desalineaciones
  currentZ = 0.0;          // Altura medida en milímetros
  pasosZActual = 0;        // Conteo de pasos internos reiniciado
  zReferenciado = true;    // Marcar el eje como calibrado y listo

  // Volver el sistema a estado de reposo tras completar la referencia
  currentState = STATE_IDLE;
  return true;
}
