// ============================================================
// CABECERA DE CONTROL DE MOTORES — Motors.h
// Propósito: Declarar todas las funciones de control de movimiento
//            accesibles desde otros archivos del programa.
// ============================================================

#ifndef MOTORS_H
#define MOTORS_H

#include "Config.h"  // Reconoce pines, constantes y tipos del sistema

// ============================================================
// INICIALIZACIÓN
// ============================================================
// Configura todas las salidas de control de los drivers A4988
// y la entrada del interruptor de fin de carrera del eje Z.
void initMotors();

// ============================================================
// CONFIGURACIÓN DE RESOLUCIÓN DE MICROPASO
// ============================================================
// Establece los niveles lógicos de las señales MS1, MS2 y MS3
// para definir la resolución de movimiento de la plataforma giratoria.
void setMicrosteppingTheta(bool ms1, bool ms2, bool ms3);

// Establece los niveles lógicos de MS1, MS2 y MS3 para el eje vertical.
void setMicrosteppingZ(bool ms1, bool ms2, bool ms3);

// ============================================================
// CONTROL DE ENERGIZACIÓN
// ============================================================
// Activa o libera el motor de la plataforma:
//   Nivel BAJO  = Motor energizado => mantiene posición con par
//   Nivel ALTO  = Motor liberado => puede girar manualmente
void enableMotorTheta(bool enable);

// Activa o libera el motor del carro vertical.
void enableMotorZ(bool enable);

// Energiza o desenergiza ambos motores al mismo tiempo.
void enableAllMotors(bool enable);

// ============================================================
// DESPLAZAMIENTO CON PERFIL DE VELOCIDAD SUAVE
// ============================================================
// Genera una secuencia de pulsos STEP variando el tiempo entre ellos
// para acelerar, mantener velocidad constante y desacelerar de forma suave,
// evitando saltos o pérdida de pasos.
void moverConRampa(int pinStep, int pinDir, long pasos, bool direccion, 
                   int delayInicioUs, int delayObjetivoUs, int pasosRampa);

// ============================================================
// BÚSQUEDA DEL ORIGEN DE REFERENCIA
// ============================================================
// Desplaza el eje Z hacia abajo paso a paso hasta activar el interruptor
// de fin de carrera; retrocede la distancia de offset y establece esa
// posición como el punto cero de referencia absoluto.
bool ejecutarHomingZ();

#endif // MOTORS_H
