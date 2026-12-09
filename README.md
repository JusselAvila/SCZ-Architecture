<p align="center"><img src="assets/logo-chapala.png" alt="Logo de Chapala Butchery" width="160"></p>
<p align="center"><b>Equipo Chapala Butchery</b> · Josue Cartagena · Jussel Avila</p>

# Simulador Avanzado de Arquitectura de Computadoras (CPU de 8 bits) y Computación Cuántica

**SIS-131 Arquitectura de Computadoras · Examen Final II-2026 · Universidad Católica Boliviana «San Pablo» (Sede Santa Cruz) · Docente: Ing. Paulo César Loayza Carrasco**

[🇬🇧 English version](README_EN.md) · 🌐 **Portal:** https://jusselavila.github.io/SCZ-Architecture/ · 📥 **Simulador:** [`dist/Simulador_Arquitectura_v1.1.ods`](dist/Simulador_Arquitectura_v1.1.ods) · ⚛️ **Qiskit:** [`quantum/bell_state.py`](quantum/bell_state.py) · 🎞️ **Diapositiva cuántica 3D:** [`slides/quantum_3d.html`](slides/quantum_3d.html)

Un libro de LibreOffice Calc con macros que simula una computadora completa de **un solo núcleo, un proceso y un hilo**, con una CPU de 8 bits **microprogramada** bajo arquitectura **Von Neumann pura**. Cada micro-paso del reloj enciende señales de la micro-palabra de control, abre buffers tri-estado, mueve datos por los buses y pasa por la MMU, la memoria virtual paginada, las cachés L1/L2 y la E/S mapeada en memoria (teclado y LCD 8×1). El proyecto se completa con un módulo de computación cuántica en Qiskit.

## Contenido
1. [Arquitectura general](#1-arquitectura-general)
2. [Registros](#2-registros)
3. [Ciclo de instrucción](#3-ciclo-de-instrucción)
4. [Buses y buffers tri-estado](#4-buses-y-buffers-tri-estado)
5. [Micro-palabra de control (27 señales + ALU)](#5-micro-palabra-de-control-27-señales--alu)
6. [Conjunto de instrucciones (ISA)](#6-conjunto-de-instrucciones-isa)
7. [Jerarquía de memoria](#7-jerarquía-de-memoria)
8. [E/S mapeada en memoria](#8-es-mapeada-en-memoria)
9. [Directorio de programas y editor CRUD](#9-directorio-de-programas-y-editor-crud)
10. [Manual de instalación](#10-manual-de-instalación)
11. [Manual de operación](#11-manual-de-operación)
12. [Módulo de computación cuántica](#12-módulo-de-computación-cuántica)
13. [Metodología: Kanban y Gitflow](#13-metodología-kanban-y-gitflow)
14. [Estructura del repositorio](#14-estructura-del-repositorio)
15. [Equipo](#15-equipo)

## 1. Arquitectura general

```mermaid
flowchart TB
    subgraph CPU["CPU 8 bits · 1 núcleo · Von Neumann"]
        REG["AX · BX · CX · DX"]
        CTL["PC · IR · MAR · MDR · TMP · Z"]
        ALU["ALU + flags ZF CF SF"]
        UC["Unidad de control microprogramada<br/>27 señales + campo ALU"]
        MMU["MMU"]
    end
    L1I["L1I · 8 B"]
    L1D["L1D · 8 B"]
    L2["L2 unificada · 32 B<br/>4 líneas × 8 B"]
    RAM["RAM física · 256 B<br/>8 marcos × 32 B"]
    SWAP["Memoria virtual (Swap) · 512 B<br/>16 páginas × 32 B"]
    IO["Marco M7 · E/S mapeada<br/>teclado 8 B · LCD 8 B"]
    CPU ---|"buses de direcciones, datos y control"| L1I
    CPU --- L1D
    L1I --- L2
    L1D --- L2
    L2 --- RAM
    RAM ---|"page fault · swap-in / swap-out"| SWAP
    RAM --- IO
```

| Componente | Tamaño | Detalle |
|---|---|---|
| Registros de datos | 4 × 8 bits | AX, BX, CX, DX |
| Registros de control | — | PC 9 bits, IR 16 bits, MAR 9 bits, MDR 8 bits, TMP y Z de la ALU, flags ZF CF SF |
| L1I / L1D | 8 B cada una | 1 línea de 8 B; L1I solo código del flujo del PC, L1D solo datos |
| L2 | 32 B | unificada, 4 líneas × 8 B, totalmente asociativa, reemplazo LRU |
| RAM | 256 B | 8 marcos × 32 B; M0–M6 paginados, M7 fijo para E/S |
| Memoria virtual | 512 B | 16 páginas × 32 B en el Swap (disco) |
| Teclado | 8 B | cola circular en PA 0xE0–0xE7, punteros en 0xF0–0xF2 |
| LCD 8×1 | 8 B | memoria de video en PA 0xE8–0xEF |

**Políticas:** paginación por demanda, reemplazo FIFO o LRU (seleccionable), cachés write-through y swap-out solo de páginas con Dirty = 1.

## 2. Registros

| Registro | Ancho | Uso |
|---|---|---|
| AX | 8 bits | Acumulador: resultados de la ALU y E/S |
| BX | 8 bits | Base: segundo operando |
| CX | 8 bits | Contador: lo usa `LOOP` |
| DX | 8 bits | Datos y periféricos de E/S |
| PC | 9 bits | Contador de programa (dirección virtual) |
| IR | 16 bits | Registro de instrucción (IRH:IRL) |
| MAR | 9 bits | Dirección virtual hacia la MMU y el bus de direcciones |
| MDR | 8 bits | Puente entre el bus interno y el bus de datos |
| TMP | 8 bits | Operando A de la ALU |
| Z | 8 bits | Resultado registrado de la ALU |
| Flags | 3 bits | ZF (cero), CF (acarreo/préstamo), SF (signo, bit 7) |

## 3. Ciclo de instrucción

El ciclo canónico tiene cuatro fases: **Fetch** (búsqueda), **Decode** (decodificación), **Execute** (ejecución) y **Store / Writeback** (el resultado se guarda en un registro o en memoria). Como cada instrucción ocupa 2 bytes y el bus de datos es de 8 bits, la búsqueda lee dos bytes en 6 micro-pasos.

```mermaid
flowchart TD
    A["T0 · MAR ← PC<br/>En_PC, Ld_MAR"] --> B["T1 · MDR ← M[MAR] · PC ← PC + 1<br/>Mem_R, Inc_PC"]
    B --> M{"MMU: ¿página presente?"}
    M -- "no (P = 0)" --> PF["Page fault: FIFO / LRU<br/>swap-out si Dirty = 1 · swap-in de 32 B"]
    PF --> M
    M -- "sí" --> C{"¿Hit en L1I?"}
    C -- "miss" --> L["L2 → (miss) RAM → L1I"]
    C -- "hit" --> D["T2 · IR[15:8] ← MDR<br/>En_MDR, Ld_IRH"]
    L --> D
    D --> E["T3 · MAR ← PC · T4 · MDR ← M[MAR], PC ← PC + 1"]
    E --> F["T5 · IR[7:0] ← MDR<br/>En_MDR, Ld_IRL · decodificar"]
    F --> G["Ejecutar: micro-pasos del opcode (ROM de microcódigo)"]
    G --> J{"¿HLT?"}
    J -- "no" --> A
    J -- "sí" --> K["CPU detenida"]
```

Ciclos por instrucción = 6 de búsqueda + pasos de ejecución (columna «Ciclos» de la ISA).

## 4. Buses y buffers tri-estado

- **Bus de direcciones** (unidireccional): la CPU pone la dirección del MAR; la memoria o el periférico la leen. 9 bits de dirección virtual.
- **Bus de datos** (bidireccional): transporta datos e instrucciones entre el MDR y la memoria/E/S.
- **Bus de control**: líneas RD (`Mem_R`), WR (`Mem_W`), IO/M̄ (`IO`), reloj y reset.
- **Dualidad de buses**: el **bus interno** de la CPU une AX..DX, ALU (TMP/Z), PC, IR, MAR y MDR; el **bus externo** une la CPU con las cachés, la RAM y la E/S.
- **Buffer tri-estado**: cada módulo que emite a un bus lo hace a través de un buffer con tres estados: `1`, `0` y **alta impedancia (Z)**. Con Enable = 1 el buffer conduce su valor; con Enable = 0 queda en Z, como desconectado.
- **Regla de oro**: en cada micro-paso **un solo emisor** tiene Enable = 1 en cada bus; los demás quedan en High-Z. La unidad de control detecta el **CONFLICTO DE BUS** si una fila del microcódigo activa dos emisores (por ejemplo `En_PC,En_AX,Ld_MAR`).

## 5. Micro-palabra de control (27 señales + ALU)

La unidad de control es **microprogramada**: lee una ROM de microcódigo (hoja `Microcodigo`, editable en vivo) y en cada micro-paso emite una micro-palabra de **27 bits** más un **campo ALU de 4 bits**.

**Especificación formal**

- CW = (b0, b1, …, b26) ∈ {0,1}²⁷ y ALU ∈ {0, …, 9}.
- Emisores del bus interno: E = {En_PC, En_MDR, En_IR, En_ALU, En_AX, En_BX, En_CX, En_DX}. Restricción: Σ_{e∈E} CW[e] ≤ 1. En el bus de datos emite el MDR (`Mem_W`) o el teclado (`En_KBD`), nunca ambos.
- Valor del bus = salida del único emisor con En = 1; si ninguno, el bus queda en Z.
- `Ld_X` = 1 ⇒ X ← bus en el flanco del reloj. `Inc_PC` = 1 ⇒ PC ← PC + 1.
- Campo ALU: 0 PASS · 1 ADD · 2 SUB · 3 AND · 4 OR · 5 XOR · 6 INC · 7 DEC · 8 SHL · 9 SHR.

| Bit | Señal | Tipo | Función cuando vale 1 |
|---|---|---|---|
| 0 | `En_PC` | Enable (tri-estado) | PC emite su valor al bus interno |
| 1 | `Ld_PC` | Carga | PC carga el valor del bus interno (salto) |
| 2 | `Inc_PC` | Carga | PC ← PC + 1 |
| 3 | `Ld_MAR` | Carga | MAR carga la dirección del bus interno |
| 4 | `Mem_R` | Control | ciclo de lectura (RD = 1): memoria/E/S → bus de datos → MDR |
| 5 | `Mem_W` | Control | ciclo de escritura (WR = 1): MDR → bus de datos → memoria/E/S |
| 6 | `IO` | Control | IO/M̄ = 1: el ciclo va a un periférico, no a memoria |
| 7 | `Ld_MDR` | Carga | MDR carga desde el bus interno |
| 8 | `En_MDR` | Enable (tri-estado) | MDR emite al bus interno |
| 9 | `Ld_IRH` | Carga | IR[15:8] carga desde el bus interno |
| 10 | `Ld_IRL` | Carga | IR[7:0] carga desde el bus interno |
| 11 | `En_IR` | Enable (tri-estado) | IR emite su operando (A8:IR[7:0]) al bus interno |
| 12 | `Ld_TMP` | Carga | TMP (operando A de la ALU) carga desde el bus |
| 13 | `Ld_Z` | Carga | Z ← resultado de la ALU (TMP op bus) |
| 14 | `En_ALU` | Enable (tri-estado) | Z (salida de la ALU) emite al bus interno |
| 15 | `Ld_FLG` | Carga | ZF, CF, SF ← flags de la ALU |
| 16 | `Ld_AX` | Carga | AX carga desde el bus interno |
| 17 | `En_AX` | Enable (tri-estado) | AX emite al bus interno |
| 18 | `Ld_BX` | Carga | BX carga desde el bus interno |
| 19 | `En_BX` | Enable (tri-estado) | BX emite al bus interno |
| 20 | `Ld_CX` | Carga | CX carga desde el bus interno |
| 21 | `En_CX` | Enable (tri-estado) | CX emite al bus interno |
| 22 | `Ld_DX` | Carga | DX carga desde el bus interno |
| 23 | `En_DX` | Enable (tri-estado) | DX emite al bus interno |
| 24 | `En_KBD` | Enable (tri-estado) | el teclado emite la tecla al bus de datos (tri-estado) |
| 25 | `Ld_LCD` | Carga | el LCD carga el dato del bus de datos |
| 26 | `HLT` | Control | detiene la CPU |

**Microprogramas de ejemplo** (vector en el orden b0 = En_PC … b26 = HLT; R1/R2 se sustituyen por el registro decodificado del IR)

**FETCH**

| Paso | Señales activas | ALU | Vector b0…b26 | Micro-operación |
|---|---|---|---|---|
| T0 | `En_PC, Ld_MAR` | — | `100100000000000000000000000` | MAR ← PC |
| T1 | `Mem_R, Inc_PC` | — | `001010000000000000000000000` | MDR ← M[MAR] (L1I) ; PC ← PC + 1 |
| T2 | `En_MDR, Ld_IRH` | — | `000000001100000000000000000` | IR[15:8] ← MDR |
| T3 | `En_PC, Ld_MAR` | — | `100100000000000000000000000` | MAR ← PC |
| T4 | `Mem_R, Inc_PC` | — | `001010000000000000000000000` | MDR ← M[MAR] (L1I) ; PC ← PC + 1 |
| T5 | `En_MDR, Ld_IRL` | — | `000000001010000000000000000` | IR[7:0] ← MDR ; decodificar |

**MOV AX, [0x060]**

| Paso | Señales activas | ALU | Vector b0…b26 | Micro-operación |
|---|---|---|---|---|
| 0 | `En_IR, Ld_MAR` | — | `000100000001000000000000000` | MAR ← IR.dir |
| 1 | `Mem_R` | — | `000010000000000000000000000` | MDR ← M[MAR] (MMU + L1D/L2) |
| 2 | `En_MDR, Ld_AX` | — | `000000001000000010000000000` | AX ← MDR |

**ADD AX, BX**

| Paso | Señales activas | ALU | Vector b0…b26 | Micro-operación |
|---|---|---|---|---|
| 0 | `En_AX, Ld_TMP` | — | `000000000000100001000000000` | TMP ← AX |
| 1 | `En_BX, Ld_Z, Ld_FLG` | ADD | `000000000000010100010000000` | Z ← TMP + BX ; FLAGS |
| 2 | `En_ALU, Ld_AX` | — | `000000000000001010000000000` | AX ← Z |

**LOOP vuelta**

| Paso | Señales activas | ALU | Vector b0…b26 | Micro-operación |
|---|---|---|---|---|
| 0 | `En_CX, Ld_TMP` | — | `000000000000100000000100000` | TMP ← CX |
| 1 | `Ld_Z` | DEC | `000000000000010000000000000` | Z ← TMP − 1 |
| 2 | `En_ALU, Ld_CX` | — | `000000000000001000001000000` | CX ← Z |
| 3 | `En_IR, Ld_PC` | — | `010000000001000000000000000` | Z ≠ 0: PC ← IR.dir |

**IN DX, [KBD]**

| Paso | Señales activas | ALU | Vector b0…b26 | Micro-operación |
|---|---|---|---|---|
| 0 | `IO, Mem_R, En_KBD` | — | `000010100000000000000000100` | MDR ← KBD |
| 1 | `En_MDR, Ld_DX, Ld_FLG` | PASS | `000000001000000100000010000` | DX ← MDR ; ZF ← (MDR = 0) |

**OUT [LCD], AX**

| Paso | Señales activas | ALU | Vector b0…b26 | Micro-operación |
|---|---|---|---|---|
| 0 | `En_AX, Ld_MDR` | — | `000000010000000001000000000` | MDR ← AX |
| 1 | `IO, Mem_W, Ld_LCD` | — | `000001100000000000000000010` | LCD ← MDR |


## 6. Conjunto de instrucciones (ISA)

Formato fijo de **16 bits (2 bytes)**:

| Byte 0 (IR[15:8]) | | | Byte 1 (IR[7:0]) |
|---|---|---|---|
| bits 7–3: **opcode** (0–31) | bits 2–1: **R1** (00 = AX, 01 = BX, 10 = CX, 11 = DX) | bit 0: **A8** (bit 8 de la dirección) | inmediato de 8 bits · dirección[7:0] · R2 en los bits 1–0 |

Dirección virtual de 9 bits = A8 : byte 1. Ejemplo: `MOV AX, [0x123]` → byte 0 = `00011|00|1` = `0x19`, byte 1 = `0x23`.

**Formatos:** N (sin operandos) · R (registro) · RI (registro, inmediato) · RR (registro, registro) · RM (registro ← memoria) · MR (memoria ← registro) · A (dirección de salto) · IN · OUT.

| Opcode | Bin | Sintaxis | Formato | Ejemplo | Código máquina | Flags | Ciclos | Efecto (RTL) |
|---|---|---|---|---|---|---|---|---|
| `00` | `00000` | `NOP` | N | `NOP` | `00 00` | — | 7 | sin operación |
| `01` | `00001` | `MOV r, imm` | RI | `MOV CX, 2` | `0C 02` | — | 7 | r ← imm |
| `02` | `00010` | `MOV r, r2` | RR | `MOV CX, BX` | `14 01` | — | 7 | r ← r2 |
| `03` | `00011` | `MOV r, [dir]` | RM | `MOV AX, [0x060]` | `18 60` | — | 9 | r ← M[dir] (MMU + L1D/L2) |
| `04` | `00100` | `MOV [dir], r` | MR | `MOV [0x120], AX` | `21 20` | — | 9 | M[dir] ← r (write-through, Dirty = 1) |
| `05` | `00101` | `ADD r, r2` | RR | `ADD AX, BX` | `28 01` | Z C S | 9 | r ← r + r2 |
| `06` | `00110` | `ADD r, imm` | RI | `ADD AX, 1` | `30 01` | Z C S | 9 | r ← r + imm |
| `07` | `00111` | `SUB r, r2` | RR | `SUB AX, BX` | `38 01` | Z C S | 9 | r ← r − r2 (CF = préstamo) |
| `08` | `01000` | `SUB r, imm` | RI | `SUB CX, 1` | `44 01` | Z C S | 9 | r ← r − imm |
| `09` | `01001` | `CMP r, r2` | RR | `CMP AX, BX` | `48 01` | Z C S | 8 | flags ← r − r2 (no guarda) |
| `0A` | `01010` | `CMP r, imm` | RI | `CMP DX, 0` | `56 00` | Z C S | 8 | flags ← r − imm (no guarda) |
| `0B` | `01011` | `INC r` | R | `INC BX` | `5A 00` | Z S | 9 | r ← r + 1 |
| `0C` | `01100` | `DEC r` | R | `DEC CX` | `64 00` | Z S | 9 | r ← r − 1 |
| `0D` | `01101` | `AND r, r2` | RR | `AND AX, BX` | `68 01` | Z C S | 9 | r ← r AND r2 |
| `0E` | `01110` | `OR r, r2` | RR | `OR AX, BX` | `70 01` | Z C S | 9 | r ← r OR r2 |
| `0F` | `01111` | `XOR r, r2` | RR | `XOR AX, AX` | `78 00` | Z C S | 9 | r ← r XOR r2 |
| `10` | `10000` | `JMP dir` | A | `JMP 0x000` | `80 00` | — | 7 | PC ← dir |
| `11` | `10001` | `JZ dir` | A | `JZ 0x010` | `88 10` | — | 7 | si ZF = 1: PC ← dir |
| `12` | `10010` | `JNZ dir` | A | `JNZ 0x004` | `90 04` | — | 7 | si ZF = 0: PC ← dir |
| `13` | `10011` | `JC dir` | A | `JC 0x020` | `98 20` | — | 7 | si CF = 1: PC ← dir |
| `14` | `10100` | `JNC dir` | A | `JNC 0x020` | `A0 20` | — | 7 | si CF = 0: PC ← dir |
| `15` | `10101` | `JS dir` | A | `JS 0x020` | `A8 20` | — | 7 | si SF = 1: PC ← dir |
| `16` | `10110` | `LOOP dir` | A | `LOOP 0x002` | `B0 02` | — | 10 | CX ← CX − 1; si CX ≠ 0: PC ← dir |
| `17` | `10111` | `IN r, [KBD]` | IN | `IN DX, [KBD]` | `BE 00` | Z S | 8 | r ← tecla de la cola (0 y ZF = 1 si está vacía) |
| `18` | `11000` | `OUT [LCD], r` | OUT | `OUT [LCD], AX` | `C0 00` | — | 8 | LCD ← r (12 = limpiar pantalla) |
| `19` | `11001` | `SHL r` | R | `SHL AX` | `C8 00` | Z C S | 9 | r ← r << 1 (CF = bit 7) |
| `1A` | `11010` | `SHR r` | R | `SHR AX` | `D0 00` | Z C S | 9 | r ← r >> 1 (CF = bit 0) |
| `1B` | `11011` | `AND r, imm` | RI | `AND AX, 0x0F` | `D8 0F` | Z C S | 9 | r ← r AND imm |
| `1C` | `11100` | `OR r, imm` | RI | `OR AX, 0x20` | `E0 20` | Z C S | 9 | r ← r OR imm |
| `1D` | `11101` | `XOR r, imm` | RI | `XOR AX, 0xFF` | `E8 FF` | Z C S | 9 | r ← r XOR imm |
| `1F` | `11111` | `HLT` | N | `HLT` | `F8 00` | — | 7 | detiene la CPU |

El opcode `0x1E` no se usa.

**Modos de direccionamiento**

| Modo | Ejemplo | Operando |
|---|---|---|
| Inmediato | `MOV CX, 5` | el byte 1 de la instrucción |
| Registro | `ADD AX, BX` | R2 en los bits 1–0 del byte 1 |
| Directo (absoluto) | `MOV AX, [0x060]` | dirección virtual A8:byte 1, traducida por la MMU |
| E/S mapeada | `IN DX, [KBD]` · `OUT [LCD], AX` | página 15 (marco M7) |
| Salto absoluto | `JNZ vuelta` · `LOOP vuelta` | PC ← A8:byte 1 |
| Implícito | `NOP` · `HLT` | sin operandos |

**Sintaxis del ensamblador:** etiquetas `nombre:` (la etiqueta `inicio:` fija el PC inicial), comentarios con `;`, números decimales (`42`), hexadecimales (`0x2A` o `2Ah`), binarios (`0b101010`), caracteres (`'A'`), etiqueta y etiqueta+n. Directivas: `ORG dir` · `DB v1, v2, "texto"` · `NOMBRE EQU valor`.

```asm
inicio:  MOV CX, 3        ; 0C 03
         MOV AX, 0        ; 08 00
         MOV BX, 5        ; 0A 05
vuelta:  ADD AX, BX       ; 28 01
         LOOP vuelta      ; B0 06
         MOV [res], AX    ; 20 60
         HLT              ; F8 00
         ORG 0x060
res:     DB 0             ; AX = 15
```

## 7. Jerarquía de memoria

### 7.1 Cachés L1I, L1D y L2
- **L1I** (8 B, 1 línea): solo instrucciones del flujo del PC. **L1D** (8 B, 1 línea): solo datos.
- **L2** unificada (32 B = 4 líneas × 8 B), totalmente asociativa con reemplazo LRU, entre L1 y la RAM.
- Indicadores **HIT** (verde) y **MISS** (rojo), contadores acumulados y **Hit Rate** = aciertos / accesos × 100 %, para observar la localidad espacial (líneas de 8 B) y temporal (bucles).
- Escritura **write-through**: `MOV [dir], r` escribe en caché y en RAM y marca la página con Dirty = 1. La página 15 (E/S) no se guarda en caché.

### 7.2 Memoria física y virtual

| Espacio | Rango | Contenido |
|---|---|---|
| Virtual (Swap) | VA 0x000–0x1DF | Páginas 0–14: código y datos, paginados por demanda |
| Virtual | VA 0x1E0–0x1FF | Página 15: E/S mapeada, fija en el marco 7, no cacheable · `KBD = 0x1E0`, `LCD = 0x1E8` |
| Física (RAM) | PA 0x00–0xDF | Marcos M0–M6 disponibles para paginación (FIFO / LRU) |
| Física, M7 | PA 0xE0–0xE7 | Cola circular del teclado (8 B) |
| Física, M7 | PA 0xE8–0xEF | Memoria de video del LCD 8×1 (8 B) |
| Física, M7 | PA 0xF0 / 0xF1 / 0xF2 | Head / Tail / Cantidad de la cola del teclado |

**Traducción:** `VPN = VA ÷ 32` · `offset = VA mod 32` · `PA = PFN × 32 + offset`.

**Tabla de marcos** (16 entradas): VPN, bit Presente (P), marco físico (PFN), bit Dirty (D) y bit de Referencia (R).

### 7.3 Fallo de página (page fault)

```mermaid
sequenceDiagram
    participant CPU
    participant MMU
    participant TM as Tabla de marcos
    participant RAM
    participant SW as Swap (disco)
    CPU->>MMU: dirección virtual VA
    MMU->>TM: VPN = VA ÷ 32
    alt P = 1
        TM-->>MMU: marco (PFN)
    else P = 0 · page fault
        TM-->>CPU: se detiene el reloj y se resalta la alerta
        Note over TM,RAM: marco libre o víctima elegida por FIFO / LRU
        RAM->>SW: swap-out solo si la víctima tiene Dirty = 1
        SW->>RAM: swap-in del bloque de 32 B
        TM-->>MMU: P = 1, PFN actualizado · se invalidan las líneas de caché del marco
    end
    MMU->>RAM: PA = PFN × 32 + offset
    RAM-->>CPU: dato por L2 y L1D · se reanuda la instrucción
```

**FIFO** expulsa la página que entró primero; **LRU** expulsa la menos usada recientemente. En el programa 3, LRU conserva la página del código y FIFO la expulsa, por eso FIFO produce más fallos.

## 8. E/S mapeada en memoria

- **Teclado**: cola circular de 8 B en PA 0xE0–0xE7 con punteros Head, Tail y Cantidad en 0xF0–0xF2. `IN r, [KBD]` activa `IO, Mem_R, En_KBD`: la tecla viaja por el bus de datos al MDR y luego al registro. Si la cola está vacía devuelve 0 y ZF = 1 (espera activa con `JZ`).
- **LCD 8×1**: memoria de video de 8 B en PA 0xE8–0xEF. `OUT [LCD], r` hace `MDR ← r` y luego `IO, Mem_W, Ld_LCD`. El valor 12 limpia la pantalla.

## 9. Directorio de programas y editor CRUD

| # | Programa | Qué demuestra |
|---|---|---|
| 1 | Aritmética con bucles | A × B por sumas sucesivas (A y B se eligen en el Panel), suma 1..5, `LOOP`, `CMP`, `JC`; muestra R = resultado en el LCD |
| 2 | Teclado con eco en LCD | lee 8 teclas de la cola con `IN` y espera activa, y las repite en el LCD |
| 3 | Accesos dispersos (Page Faults) | toca 10 páginas con 7 marcos libres: fallos de página, víctimas FIFO/LRU |
| 4 | Saludo en LCD | programa corto: escribe HOLA |
| 5 | Ejercicio CACHÉ (L1I, L1D, L2) | localidad espacial y temporal, hit rate |
| 6 | Ejercicio SWAP | Dirty, swap-out y swap-in |
| 7 | Ejercicio BUSES tri-estado | un tipo de transferencia por instrucción, un solo emisor |
| 8 | Ejercicio ENTRADA / SALIDA | teclado y LCD mapeados en memoria |
| 9 | Cuenta regresiva | bucle decreciente con `DEC CX` y `JNZ` |
| 10 | (libre) | espacio para un programa propio |

El editor de la hoja **Programas** tiene operaciones **CRUD** completas:
1. **Crear**: `+ Nuevo programa` deja el editor vacío para escribir desde cero.
2. **Leer / Editar**: escriba el número y pulse `Abrir en el editor`; modifique las líneas (una instrucción por fila) y pulse `Guardar editor en catálogo` (persistente).
3. **Borrar**: `Borrar del catálogo` pide confirmación.
4. **Ejecutar**: `Verificar sintaxis` marca ✓ o el error en cada línea; `Ensamblar y cargar en memoria` genera el código máquina (columnas Dir. y Hex) y la tabla de símbolos; `Ensamblar y EJECUTAR` lo corre en el Panel.

![Directorio de programas y editor CRUD](docs/img/editor-crud.jpg)

![Programa propio que escribe CHAPALA en el LCD](docs/img/programa-chapala.jpg)

## 10. Manual de instalación

1. Instale **LibreOffice 7.x** o superior (Windows, macOS o Linux).
2. Abra **Herramientas › Opciones › LibreOffice › Seguridad › Seguridad de macros** y elija **Medio**.
3. Descargue [`dist/Simulador_Arquitectura_v1.1.ods`](dist/Simulador_Arquitectura_v1.1.ods) y ábralo.
4. Pulse **Habilitar macros** en el aviso amarillo. Sin macros los botones no responden.

## 11. Manual de operación

1. En el **Panel** elija `Programa #` y pulse **Cargar ▶**: el programa se ensambla y se copia al Swap (la RAM empieza vacía).
2. Para el programa 1 escriba A y B (0–255) en **DATOS DE ENTRADA**.
3. Avance con **Micro-paso** (un ciclo de reloj), **Instrucción** (búsqueda + ejecución) o **Run** (continuo); **Pausa** detiene, **Velocidad (ms)** controla la animación (0 = máximo) y **↺ Reset** reinicia limpio. **Vaciar cachés** invalida L1 y L2.
4. Observe la micro-palabra iluminada, los cables (verde = emite, ámbar = carga, gris = Hi-Z), la MMU, la tabla de marcos (rojo = page fault), las cachés (HIT/MISS) y la bitácora.
5. Para el programa 2, pulse Run; cuando el estado diga **ESPERA TECLADO**, escriba en «Escriba:» y pulse **Enviar ▶**.
6. Las alertas muestran accesos fuera de rango e instrucciones desconocidas; un conflicto de bus detiene la UC.

**Leyenda de colores:** verde = buffer con Enable = 1 · ámbar = Load = 1 · gris = alta impedancia · naranja = bloque en transferencia · violeta = página víctima · amarillo = último byte accedido · azul = página/marco/instrucción en uso.

**Hojas del archivo:** Panel · Programas · Memoria · Guía · ISA · Microcódigo · Catálogo · Estado · Bitácora.

![Panel del simulador](docs/img/panel.jpg)

## 12. Módulo de computación cuántica

### 12.1 Fundamentos
- **Qubit**: |ψ⟩ = α|0⟩ + β|1⟩ con |α|² + |β|² = 1; sus estados son puntos de la **esfera de Bloch**.
- **Superposición**: n qubits describen 2ⁿ amplitudes a la vez (300 qubits ≈ 2 × 10⁹⁰ > ~10⁸⁰ átomos del universo observable).
- **Compuertas unitarias reversibles** (U†U = I): Pauli-X `[[0,1],[1,0]]`, Y, Z `[[1,0],[0,−1]]`, Hadamard H = 1/√2 `[[1,1],[1,−1]]`, S = diag(1, i), T = diag(1, e^{iπ/4}) y CNOT.
- **Entrelazamiento**: estado de Bell |Φ⁺⟩ = (|00⟩ + |11⟩)/√2.
- **Medición destructiva**: colapsa el estado a 0 o 1 con probabilidad |α|² y |β|².

### 12.2 Hardware

| | Transmón (superconductor) | Ion atrapado |
|---|---|---|
| T₁ de referencia | ≈ 157 µs (IBM Torino) | ≈ 100 s (IonQ Aria-1) |
| Compuerta de 2 qubits | ≈ 0,1 µs | ≈ 600 µs |
| Conectividad | vecinos en el chip | todos con todos |
| Entorno | refrigerador de dilución a 10–15 mK | vacío y láseres |

- **Decoherencia**: T₁ = tiempo en que el qubit pierde energía; T₂ ≤ 2·T₁ = tiempo en que pierde la fase.
- **Criogenia por dilución** (helio-3 en helio-4): 300 K → ≈ 50 K → 4 K (−269 °C) → ≈ 0,8 K → ≈ 100 mK → 10–15 mK en la cámara de mezcla. Un fotón de 5 GHz equivale a h·f/k_B ≈ 0,24 K, por eso el chip debe estar mucho más frío.
- **Arquitectura híbrida**: la CPU host clásica (Python + Qiskit) compila el circuito, la electrónica de control envía pulsos de microondas a la QPU criogénica y la lectura devuelve los conteos a la CPU.

```mermaid
flowchart LR
    H["CPU host clásica<br/>Python + Qiskit"] -->|circuito compilado| C["Electrónica de control<br/>pulsos de microondas"]
    C -->|cables coaxiales| Q["QPU · transmones<br/>10–15 mK"]
    Q -->|lectura| R["Amplificación y digitalización"]
    R -->|conteos 00 · 11| H
```

| | Simulador Von Neumann | Computador cuántico |
|---|---|---|
| Unidad | bit: 0 o 1 | qubit: α\|0⟩ + β\|1⟩ |
| Operaciones | micro-palabra sobre buses | pulsos de microondas (compuertas) |
| Lectura | no destruye el dato | medir colapsa el estado |
| Resultado | determinista | probabilístico (muchas ejecuciones) |
| Temperatura | ambiente | 10–15 mK |

### 12.3 Código: estado de Bell en Qiskit

```bash
pip install -r quantum/requirements.txt
python quantum/bell_state.py
```

El script [`quantum/bell_state.py`](quantum/bell_state.py) aplica H a q0, CNOT(0, 1), una barrera y la medición, y simula **1024 shots** en `AerSimulator`.

```
     ┌───┐      ░ ┌─┐
q_0: ┤ H ├──■───░─┤M├───
     └───┘┌─┴─┐ ░ └╥┘┌─┐
q_1: ─────┤ X ├─░──╫─┤M├
          └───┘ ░  ║ └╥┘
c: 2/══════════════╩══╩═
                   0  1
```

Resultado esperado: **P(00) ≈ 50 %, P(11) ≈ 50 %, P(01) = P(10) = 0 %**. Los dos qubits son aleatorios por separado pero siempre coinciden.

### 12.4 Presentación 3D
[`slides/quantum_3d.html`](slides/quantum_3d.html) es un recorrido 3D con scroll (Three.js) por un estudio criogénico: letras 3D animadas, el refrigerador de dilución, el piso de qubits y el chip, y al final la práctica con el código de Qiskit y la simulación de 1024 shots. Ábralo en un navegador con conexión a internet.

## 13. Metodología: Kanban y Gitflow

- **Kanban** en GitHub Projects (*SCZ-Architecture-Kanban*): columnas Backlog → Ready → In progress → Review → Done; cada historia se divide en tareas técnicas con responsable, rama y criterios de aceptación.
- **Gitflow**: `main` (entregas), `develop` (integración) y ramas `feature/<apellido>/<tema>` por integrante; todo entra por Pull Request revisado, con commits semánticos (`feat:`, `fix:`, `docs:`, `test:`).

## 14. Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `dist/` | simulador listo para usar (`.ods`) |
| `src/` | módulos de macros, programas `.asm` y datos |
| `build/` · `tests/` | generación del libro y pruebas de regresión |
| `quantum/` | `bell_state.py` y `requirements.txt` |
| `slides/` | `quantum_3d.html`, presentación 3D de computación cuántica |
| `docs/` | lista de verificación e imágenes del manual |
| `assets/` | logotipos |

## 15. Equipo

| Integrante | Rol |
|---|---|
| **Josue Cartagena** ([@JosueCartagena](https://github.com/JosueCartagena)) | CPU, registros y ALU · ISA y ensamblador · unidad de control y micro-palabra · animación de buses · editor de programas · módulo cuántico (Qiskit y presentación 3D) |
| **Jussel Avila** ([@JusselAvila](https://github.com/JusselAvila)) | Cachés L1/L2 · MMU, fallos de página y swap · teclado y LCD · documentación · pruebas · identidad visual |

Proyecto de código abierto hecho como regalo a la comunidad académica · UCB «San Pablo» Santa Cruz · SIS-131 · II-2026.
