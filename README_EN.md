<p align="center"><img src="assets/logo-chapala.png" alt="Chapala Butchery logo" width="160"></p>
<p align="center"><b>Team Chapala Butchery</b> · Josue Cartagena · Jussel Avila</p>

# Advanced Computer Architecture Simulator (8-bit CPU) and Quantum Computing

**SIS-131 Computer Architecture · Final Exam II-2026 · Universidad Católica Boliviana "San Pablo" (Santa Cruz campus) · Professor: Ing. Paulo César Loayza Carrasco**

[🇪🇸 Versión en español](README.md) · 🌐 **Portal:** https://jusselavila.github.io/SCZ-Architecture/ · 📥 **Simulator:** [`dist/Simulador_Arquitectura_v1.1.ods`](dist/Simulador_Arquitectura_v1.1.ods) · ⚛️ **Qiskit:** [`quantum/bell_state.py`](quantum/bell_state.py) · 🎞️ **3D quantum slides:** [`slides/quantum_3d.html`](slides/quantum_3d.html)

A LibreOffice Calc workbook with macros that simulates a complete **single-core, single-process, single-thread** computer with a **microprogrammed** 8-bit CPU under a **pure Von Neumann** architecture. Every clock micro-step turns on control-word signals, opens tri-state buffers, moves data across the buses and goes through the MMU, paged virtual memory, the L1/L2 caches and memory-mapped I/O (keyboard and 8×1 LCD). The project is completed by a quantum computing module in Qiskit.

## Contents
1. [Architecture overview](#1-architecture-overview)
2. [Registers](#2-registers)
3. [Instruction cycle](#3-instruction-cycle)
4. [Buses and tri-state buffers](#4-buses-and-tri-state-buffers)
5. [Control word (27 signals + ALU)](#5-control-word-27-signals--alu)
6. [Instruction set (ISA)](#6-instruction-set-isa)
7. [Memory hierarchy](#7-memory-hierarchy)
8. [Memory-mapped I/O](#8-memory-mapped-io)
9. [Program directory and CRUD editor](#9-program-directory-and-crud-editor)
10. [Installation manual](#10-installation-manual)
11. [Operation manual](#11-operation-manual)
12. [Quantum computing module](#12-quantum-computing-module)
13. [Methodology: Kanban and Gitflow](#13-methodology-kanban-and-gitflow)
14. [Repository layout](#14-repository-layout)
15. [Team](#15-team)

## 1. Architecture overview

```mermaid
flowchart TB
    subgraph CPU["8-bit CPU · single core · Von Neumann"]
        REG["AX · BX · CX · DX"]
        CTL["PC · IR · MAR · MDR · TMP · Z"]
        ALU["ALU + flags ZF CF SF"]
        UC["Microprogrammed control unit<br/>27 signals + ALU field"]
        MMU["MMU"]
    end
    L1I["L1I · 8 B"]
    L1D["L1D · 8 B"]
    L2["Unified L2 · 32 B<br/>4 lines × 8 B"]
    RAM["Physical RAM · 256 B<br/>8 frames × 32 B"]
    SWAP["Virtual memory (swap) · 512 B<br/>16 pages × 32 B"]
    IO["Frame M7 · memory-mapped I/O<br/>keyboard 8 B · LCD 8 B"]
    CPU ---|"address, data and control buses"| L1I
    CPU --- L1D
    L1I --- L2
    L1D --- L2
    L2 --- RAM
    RAM ---|"page fault · swap-in / swap-out"| SWAP
    RAM --- IO
```

| Component | Size | Details |
|---|---|---|
| Data registers | 4 × 8 bits | AX, BX, CX, DX |
| Control registers | — | 9-bit PC, 16-bit IR, 9-bit MAR, 8-bit MDR, ALU TMP and Z, flags ZF CF SF |
| L1I / L1D | 8 B each | one 8 B line; L1I holds only PC-stream code, L1D only data |
| L2 | 32 B | unified, 4 lines × 8 B, fully associative, LRU replacement |
| RAM | 256 B | 8 frames × 32 B; M0–M6 paged, M7 fixed for I/O |
| Virtual memory | 512 B | 16 pages × 32 B in the swap area (disk) |
| Keyboard | 8 B | ring buffer at PA 0xE0–0xE7, pointers at 0xF0–0xF2 |
| 8×1 LCD | 8 B | video memory at PA 0xE8–0xEF |

**Policies:** demand paging, FIFO or LRU replacement (selectable), write-through caches and swap-out only for pages with Dirty = 1.

## 2. Registers

| Register | Width | Use |
|---|---|---|
| AX | 8 bits | Accumulator: ALU results and I/O |
| BX | 8 bits | Base: second operand |
| CX | 8 bits | Counter: used by `LOOP` |
| DX | 8 bits | Data and I/O peripherals |
| PC | 9 bits | Program counter (virtual address) |
| IR | 16 bits | Instruction register (IRH:IRL) |
| MAR | 9 bits | Virtual address to the MMU and the address bus |
| MDR | 8 bits | Bridge between the internal bus and the data bus |
| TMP | 8 bits | ALU operand A |
| Z | 8 bits | Latched ALU result |
| Flags | 3 bits | ZF (zero), CF (carry/borrow), SF (sign, bit 7) |

## 3. Instruction cycle

The canonical cycle has four phases: **Fetch**, **Decode**, **Execute** and **Store / Writeback** (the result is written to a register or to memory). Each instruction is 2 bytes and the data bus is 8 bits wide, so fetch reads two bytes in 6 micro-steps.

```mermaid
flowchart TD
    A["T0 · MAR ← PC<br/>En_PC, Ld_MAR"] --> B["T1 · MDR ← M[MAR] · PC ← PC + 1<br/>Mem_R, Inc_PC"]
    B --> M{"MMU: page present?"}
    M -- "no (P = 0)" --> PF["Page fault: FIFO / LRU<br/>swap-out if Dirty = 1 · 32 B swap-in"]
    PF --> M
    M -- "yes" --> C{"L1I hit?"}
    C -- "miss" --> L["L2 → (miss) RAM → L1I"]
    C -- "hit" --> D["T2 · IR[15:8] ← MDR<br/>En_MDR, Ld_IRH"]
    L --> D
    D --> E["T3 · MAR ← PC · T4 · MDR ← M[MAR], PC ← PC + 1"]
    E --> F["T5 · IR[7:0] ← MDR<br/>En_MDR, Ld_IRL · decode"]
    F --> G["Execute: opcode micro-steps (microcode ROM)"]
    G --> J{"HLT?"}
    J -- "no" --> A
    J -- "yes" --> K["CPU halted"]
```

Cycles per instruction = 6 fetch steps + execute steps ("Cycles" column of the ISA).

## 4. Buses and tri-state buffers

- **Address bus** (one-way): the CPU drives the MAR address; memory or the peripheral reads it. 9-bit virtual address.
- **Data bus** (two-way): carries data and instructions between the MDR and memory/I/O.
- **Control bus**: RD (`Mem_R`), WR (`Mem_W`), IO/M̄ (`IO`), clock and reset lines.
- **Bus duality**: the CPU **internal bus** links AX..DX, the ALU (TMP/Z), PC, IR, MAR and MDR; the **external bus** links the CPU to the caches, RAM and I/O.
- **Tri-state buffer**: every module that drives a bus does it through a buffer with three states: `1`, `0` and **high impedance (Z)**. With Enable = 1 the buffer drives its value; with Enable = 0 it stays in Z, as if disconnected.
- **Golden rule**: on every micro-step **exactly one emitter** has Enable = 1 on each bus; all others stay in High-Z. The control unit flags a **BUS CONFLICT** if a microcode row enables two emitters (for example `En_PC,En_AX,Ld_MAR`).

## 5. Control word (27 signals + ALU)

The control unit is **microprogrammed**: it reads a microcode ROM (sheet `Microcodigo`, editable live) and on every micro-step emits a **27-bit** control word plus a **4-bit ALU field**.

**Formal specification**

- CW = (b0, b1, …, b26) ∈ {0,1}²⁷ and ALU ∈ {0, …, 9}.
- Internal-bus emitters: E = {En_PC, En_MDR, En_IR, En_ALU, En_AX, En_BX, En_CX, En_DX}. Constraint: Σ_{e∈E} CW[e] ≤ 1. On the data bus either the MDR (`Mem_W`) or the keyboard (`En_KBD`) drives, never both.
- Bus value = output of the single emitter with En = 1; if none, the bus is Z.
- `Ld_X` = 1 ⇒ X ← bus on the clock edge. `Inc_PC` = 1 ⇒ PC ← PC + 1.
- ALU field: 0 PASS · 1 ADD · 2 SUB · 3 AND · 4 OR · 5 XOR · 6 INC · 7 DEC · 8 SHL · 9 SHR.

| Bit | Signal | Type | Function when 1 |
|---|---|---|---|
| 0 | `En_PC` | Enable (tri-state) | PC drives its value onto the internal bus |
| 1 | `Ld_PC` | Load | PC loads the internal bus value (jump) |
| 2 | `Inc_PC` | Load | PC ← PC + 1 |
| 3 | `Ld_MAR` | Load | MAR loads the address from the internal bus |
| 4 | `Mem_R` | Control | read cycle (RD = 1): memory/I/O → data bus → MDR |
| 5 | `Mem_W` | Control | write cycle (WR = 1): MDR → data bus → memory/I/O |
| 6 | `IO` | Control | IO/M̄ = 1: the cycle goes to a peripheral, not memory |
| 7 | `Ld_MDR` | Load | MDR loads from the internal bus |
| 8 | `En_MDR` | Enable (tri-state) | MDR drives the internal bus |
| 9 | `Ld_IRH` | Load | IR[15:8] loads from the internal bus |
| 10 | `Ld_IRL` | Load | IR[7:0] loads from the internal bus |
| 11 | `En_IR` | Enable (tri-state) | IR drives its operand (A8:IR[7:0]) onto the internal bus |
| 12 | `Ld_TMP` | Load | TMP (ALU operand A) loads from the bus |
| 13 | `Ld_Z` | Load | Z ← ALU result (TMP op bus) |
| 14 | `En_ALU` | Enable (tri-state) | Z (ALU output) drives the internal bus |
| 15 | `Ld_FLG` | Load | ZF, CF, SF ← ALU flags |
| 16 | `Ld_AX` | Load | AX loads from the internal bus |
| 17 | `En_AX` | Enable (tri-state) | AX drives the internal bus |
| 18 | `Ld_BX` | Load | BX loads from the internal bus |
| 19 | `En_BX` | Enable (tri-state) | BX drives the internal bus |
| 20 | `Ld_CX` | Load | CX loads from the internal bus |
| 21 | `En_CX` | Enable (tri-state) | CX drives the internal bus |
| 22 | `Ld_DX` | Load | DX loads from the internal bus |
| 23 | `En_DX` | Enable (tri-state) | DX drives the internal bus |
| 24 | `En_KBD` | Enable (tri-state) | the keyboard drives the key onto the data bus (tri-state) |
| 25 | `Ld_LCD` | Load | the LCD loads the data-bus value |
| 26 | `HLT` | Control | halts the CPU |

**Example microprograms** (vector in the order b0 = En_PC … b26 = HLT; R1/R2 are replaced by the register decoded from the IR)

**FETCH**

| Step | Active signals | ALU | Vector b0…b26 | Micro-operation |
|---|---|---|---|---|
| T0 | `En_PC, Ld_MAR` | — | `100100000000000000000000000` | MAR ← PC |
| T1 | `Mem_R, Inc_PC` | — | `001010000000000000000000000` | MDR ← M[MAR] (L1I) ; PC ← PC + 1 |
| T2 | `En_MDR, Ld_IRH` | — | `000000001100000000000000000` | IR[15:8] ← MDR |
| T3 | `En_PC, Ld_MAR` | — | `100100000000000000000000000` | MAR ← PC |
| T4 | `Mem_R, Inc_PC` | — | `001010000000000000000000000` | MDR ← M[MAR] (L1I) ; PC ← PC + 1 |
| T5 | `En_MDR, Ld_IRL` | — | `000000001010000000000000000` | IR[7:0] ← MDR ; decode |

**MOV AX, [0x060]**

| Step | Active signals | ALU | Vector b0…b26 | Micro-operation |
|---|---|---|---|---|
| 0 | `En_IR, Ld_MAR` | — | `000100000001000000000000000` | MAR ← IR.addr |
| 1 | `Mem_R` | — | `000010000000000000000000000` | MDR ← M[MAR] (MMU + L1D/L2) |
| 2 | `En_MDR, Ld_AX` | — | `000000001000000010000000000` | AX ← MDR |

**ADD AX, BX**

| Step | Active signals | ALU | Vector b0…b26 | Micro-operation |
|---|---|---|---|---|
| 0 | `En_AX, Ld_TMP` | — | `000000000000100001000000000` | TMP ← AX |
| 1 | `En_BX, Ld_Z, Ld_FLG` | ADD | `000000000000010100010000000` | Z ← TMP + BX ; FLAGS |
| 2 | `En_ALU, Ld_AX` | — | `000000000000001010000000000` | AX ← Z |

**LOOP vuelta**

| Step | Active signals | ALU | Vector b0…b26 | Micro-operation |
|---|---|---|---|---|
| 0 | `En_CX, Ld_TMP` | — | `000000000000100000000100000` | TMP ← CX |
| 1 | `Ld_Z` | DEC | `000000000000010000000000000` | Z ← TMP − 1 |
| 2 | `En_ALU, Ld_CX` | — | `000000000000001000001000000` | CX ← Z |
| 3 | `En_IR, Ld_PC` | — | `010000000001000000000000000` | Z ≠ 0: PC ← IR.addr |

**IN DX, [KBD]**

| Step | Active signals | ALU | Vector b0…b26 | Micro-operation |
|---|---|---|---|---|
| 0 | `IO, Mem_R, En_KBD` | — | `000010100000000000000000100` | MDR ← KBD |
| 1 | `En_MDR, Ld_DX, Ld_FLG` | PASS | `000000001000000100000010000` | DX ← MDR ; ZF ← (MDR = 0) |

**OUT [LCD], AX**

| Step | Active signals | ALU | Vector b0…b26 | Micro-operation |
|---|---|---|---|---|
| 0 | `En_AX, Ld_MDR` | — | `000000010000000001000000000` | MDR ← AX |
| 1 | `IO, Mem_W, Ld_LCD` | — | `000001100000000000000000010` | LCD ← MDR |


## 6. Instruction set (ISA)

Fixed **16-bit (2-byte)** format:

| Byte 0 (IR[15:8]) | | | Byte 1 (IR[7:0]) |
|---|---|---|---|
| bits 7–3: **opcode** (0–31) | bits 2–1: **R1** (00 = AX, 01 = BX, 10 = CX, 11 = DX) | bit 0: **A8** (address bit 8) | 8-bit immediate · address[7:0] · R2 in bits 1–0 |

9-bit virtual address = A8 : byte 1. Example: `MOV AX, [0x123]` → byte 0 = `00011|00|1` = `0x19`, byte 1 = `0x23`.

**Formats:** N (no operands) · R (register) · RI (register, immediate) · RR (register, register) · RM (register ← memory) · MR (memory ← register) · A (jump address) · IN · OUT.

| Opcode | Bin | Syntax | Format | Example | Machine code | Flags | Cycles | Effect (RTL) |
|---|---|---|---|---|---|---|---|---|
| `00` | `00000` | `NOP` | N | `NOP` | `00 00` | — | 7 | no operation |
| `01` | `00001` | `MOV r, imm` | RI | `MOV CX, 2` | `0C 02` | — | 7 | r ← imm |
| `02` | `00010` | `MOV r, r2` | RR | `MOV CX, BX` | `14 01` | — | 7 | r ← r2 |
| `03` | `00011` | `MOV r, [dir]` | RM | `MOV AX, [0x060]` | `18 60` | — | 9 | r ← M[addr] (MMU + L1D/L2) |
| `04` | `00100` | `MOV [dir], r` | MR | `MOV [0x120], AX` | `21 20` | — | 9 | M[addr] ← r (write-through, Dirty = 1) |
| `05` | `00101` | `ADD r, r2` | RR | `ADD AX, BX` | `28 01` | Z C S | 9 | r ← r + r2 |
| `06` | `00110` | `ADD r, imm` | RI | `ADD AX, 1` | `30 01` | Z C S | 9 | r ← r + imm |
| `07` | `00111` | `SUB r, r2` | RR | `SUB AX, BX` | `38 01` | Z C S | 9 | r ← r − r2 (CF = borrow) |
| `08` | `01000` | `SUB r, imm` | RI | `SUB CX, 1` | `44 01` | Z C S | 9 | r ← r − imm |
| `09` | `01001` | `CMP r, r2` | RR | `CMP AX, BX` | `48 01` | Z C S | 8 | flags ← r − r2 (not stored) |
| `0A` | `01010` | `CMP r, imm` | RI | `CMP DX, 0` | `56 00` | Z C S | 8 | flags ← r − imm (not stored) |
| `0B` | `01011` | `INC r` | R | `INC BX` | `5A 00` | Z S | 9 | r ← r + 1 |
| `0C` | `01100` | `DEC r` | R | `DEC CX` | `64 00` | Z S | 9 | r ← r − 1 |
| `0D` | `01101` | `AND r, r2` | RR | `AND AX, BX` | `68 01` | Z C S | 9 | r ← r AND r2 |
| `0E` | `01110` | `OR r, r2` | RR | `OR AX, BX` | `70 01` | Z C S | 9 | r ← r OR r2 |
| `0F` | `01111` | `XOR r, r2` | RR | `XOR AX, AX` | `78 00` | Z C S | 9 | r ← r XOR r2 |
| `10` | `10000` | `JMP dir` | A | `JMP 0x000` | `80 00` | — | 7 | PC ← addr |
| `11` | `10001` | `JZ dir` | A | `JZ 0x010` | `88 10` | — | 7 | if ZF = 1: PC ← addr |
| `12` | `10010` | `JNZ dir` | A | `JNZ 0x004` | `90 04` | — | 7 | if ZF = 0: PC ← addr |
| `13` | `10011` | `JC dir` | A | `JC 0x020` | `98 20` | — | 7 | if CF = 1: PC ← addr |
| `14` | `10100` | `JNC dir` | A | `JNC 0x020` | `A0 20` | — | 7 | if CF = 0: PC ← addr |
| `15` | `10101` | `JS dir` | A | `JS 0x020` | `A8 20` | — | 7 | if SF = 1: PC ← addr |
| `16` | `10110` | `LOOP dir` | A | `LOOP 0x002` | `B0 02` | — | 10 | CX ← CX − 1; if CX ≠ 0: PC ← addr |
| `17` | `10111` | `IN r, [KBD]` | IN | `IN DX, [KBD]` | `BE 00` | Z S | 8 | r ← key from the queue (0 and ZF = 1 if empty) |
| `18` | `11000` | `OUT [LCD], r` | OUT | `OUT [LCD], AX` | `C0 00` | — | 8 | LCD ← r (12 = clear screen) |
| `19` | `11001` | `SHL r` | R | `SHL AX` | `C8 00` | Z C S | 9 | r ← r << 1 (CF = bit 7) |
| `1A` | `11010` | `SHR r` | R | `SHR AX` | `D0 00` | Z C S | 9 | r ← r >> 1 (CF = bit 0) |
| `1B` | `11011` | `AND r, imm` | RI | `AND AX, 0x0F` | `D8 0F` | Z C S | 9 | r ← r AND imm |
| `1C` | `11100` | `OR r, imm` | RI | `OR AX, 0x20` | `E0 20` | Z C S | 9 | r ← r OR imm |
| `1D` | `11101` | `XOR r, imm` | RI | `XOR AX, 0xFF` | `E8 FF` | Z C S | 9 | r ← r XOR imm |
| `1F` | `11111` | `HLT` | N | `HLT` | `F8 00` | — | 7 | halts the CPU |

Opcode `0x1E` is unused.

**Addressing modes**

| Mode | Example | Operand |
|---|---|---|
| Immediate | `MOV CX, 5` | byte 1 of the instruction |
| Register | `ADD AX, BX` | R2 in bits 1–0 of byte 1 |
| Direct (absolute) | `MOV AX, [0x060]` | virtual address A8:byte 1, translated by the MMU |
| Memory-mapped I/O | `IN DX, [KBD]` · `OUT [LCD], AX` | page 15 (frame M7) |
| Absolute jump | `JNZ vuelta` · `LOOP vuelta` | PC ← A8:byte 1 |
| Implied | `NOP` · `HLT` | no operands |

**Assembler syntax:** labels `name:` (the `inicio:` label sets the initial PC), `;` comments, decimal (`42`), hexadecimal (`0x2A` or `2Ah`), binary (`0b101010`), character (`'A'`), label and label+n operands. Directives: `ORG addr` · `DB v1, v2, "text"` · `NAME EQU value`.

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

## 7. Memory hierarchy

### 7.1 L1I, L1D and L2 caches
- **L1I** (8 B, one line): only instructions of the PC stream. **L1D** (8 B, one line): only data.
- Unified **L2** (32 B = 4 lines × 8 B), fully associative with LRU replacement, between L1 and RAM.
- **HIT** (green) and **MISS** (red) indicators, running counters and **hit rate** = hits / accesses × 100 %, to observe spatial (8 B lines) and temporal (loops) locality.
- **Write-through**: `MOV [addr], r` writes to the cache and to RAM and marks the page Dirty = 1. Page 15 (I/O) is not cached.

### 7.2 Physical and virtual memory

| Space | Range | Content |
|---|---|---|
| Virtual (swap) | VA 0x000–0x1DF | Pages 0–14: program code and data, demand-paged |
| Virtual | VA 0x1E0–0x1FF | Page 15: memory-mapped I/O, fixed in frame 7, non-cacheable · `KBD = 0x1E0`, `LCD = 0x1E8` |
| Physical (RAM) | PA 0x00–0xDF | Frames M0–M6 available for paging (FIFO / LRU) |
| Physical, M7 | PA 0xE0–0xE7 | Keyboard ring buffer (8 B) |
| Physical, M7 | PA 0xE8–0xEF | 8×1 LCD video memory (8 B) |
| Physical, M7 | PA 0xF0 / 0xF1 / 0xF2 | Head / Tail / Count of the keyboard queue |

**Translation:** `VPN = VA ÷ 32` · `offset = VA mod 32` · `PA = PFN × 32 + offset`.

**Page table** (16 entries): VPN, Present bit (P), physical frame (PFN), Dirty bit (D) and Reference bit (R).

### 7.3 Page fault

```mermaid
sequenceDiagram
    participant CPU
    participant MMU
    participant PT as Page table
    participant RAM
    participant SW as Swap (disk)
    CPU->>MMU: virtual address VA
    MMU->>PT: VPN = VA ÷ 32
    alt P = 1
        PT-->>MMU: frame (PFN)
    else P = 0 · page fault
        PT-->>CPU: the clock halts and the alert is highlighted
        Note over PT,RAM: free frame or victim chosen by FIFO / LRU
        RAM->>SW: swap-out only if the victim has Dirty = 1
        SW->>RAM: swap-in of the 32 B block
        PT-->>MMU: P = 1, PFN updated · the frame cache lines are invalidated
    end
    MMU->>RAM: PA = PFN × 32 + offset
    RAM-->>CPU: data through L2 and L1D · the instruction resumes
```

**FIFO** evicts the page that came in first; **LRU** evicts the least recently used one. In program 3, LRU keeps the code page and FIFO evicts it, so FIFO produces more faults.

## 8. Memory-mapped I/O

- **Keyboard**: 8 B ring buffer at PA 0xE0–0xE7 with Head, Tail and Count pointers at 0xF0–0xF2. `IN r, [KBD]` enables `IO, Mem_R, En_KBD`: the key travels on the data bus to the MDR and then to the register. If the queue is empty it returns 0 and ZF = 1 (busy wait with `JZ`).
- **8×1 LCD**: 8 B video memory at PA 0xE8–0xEF. `OUT [LCD], r` does `MDR ← r` and then `IO, Mem_W, Ld_LCD`. The value 12 clears the screen.

## 9. Program directory and CRUD editor

| # | Program | What it shows |
|---|---|---|
| 1 | Arithmetic with loops | A × B by repeated addition (A and B chosen on the Panel), sum 1..5, `LOOP`, `CMP`, `JC`; shows R = result on the LCD |
| 2 | Keyboard echo on LCD | reads 8 keys from the queue with `IN` and busy waiting, and echoes them on the LCD |
| 3 | Scattered accesses (page faults) | touches 10 pages with 7 free frames: page faults, FIFO/LRU victims |
| 4 | LCD greeting | short program: writes HOLA |
| 5 | CACHE exercise (L1I, L1D, L2) | spatial and temporal locality, hit rate |
| 6 | SWAP exercise | Dirty, swap-out and swap-in |
| 7 | Tri-state BUSES exercise | one kind of transfer per instruction, a single emitter |
| 8 | INPUT / OUTPUT exercise | memory-mapped keyboard and LCD |
| 9 | Countdown | decreasing loop with `DEC CX` and `JNZ` |
| 10 | (free) | slot for your own program |

The editor in the **Programas** sheet supports full **CRUD** operations:
1. **Create**: `+ Nuevo programa` clears the editor to write from scratch.
2. **Read / Edit**: type the number and click `Abrir en el editor`; change the lines (one instruction per row) and click `Guardar editor en catálogo` (persistent).
3. **Delete**: `Borrar del catálogo` asks for confirmation.
4. **Run**: `Verificar sintaxis` marks ✓ or the error on every line; `Ensamblar y cargar en memoria` generates the machine code (Dir. and Hex columns) and the symbol table; `Ensamblar y EJECUTAR` runs it on the Panel.

![Program directory and CRUD editor](docs/img/editor-crud.jpg)

![Custom program that writes CHAPALA on the LCD](docs/img/programa-chapala.jpg)

## 10. Installation manual

1. Install **LibreOffice 7.x** or newer (Windows, macOS or Linux).
2. Open **Tools › Options › LibreOffice › Security › Macro Security** and choose **Medium**.
3. Download [`dist/Simulador_Arquitectura_v1.1.ods`](dist/Simulador_Arquitectura_v1.1.ods) and open it.
4. Click **Enable macros** in the yellow banner. Without macros the buttons do nothing.

## 11. Operation manual

1. On the **Panel** choose `Programa #` and click **Cargar ▶**: the program is assembled and copied into the swap area (RAM starts empty).
2. For program 1 type A and B (0–255) in **DATOS DE ENTRADA**.
3. Step with **Micro-paso** (one clock cycle), **Instrucción** (fetch + execute) or **Run** (continuous); **Pausa** stops, **Velocidad (ms)** sets the animation speed (0 = fastest) and **↺ Reset** restarts cleanly. **Vaciar cachés** invalidates L1 and L2.
4. Watch the lit control word, the wires (green = drives, amber = loads, grey = Hi-Z), the MMU, the page table (red = page fault), the caches (HIT/MISS) and the log.
5. For program 2, click Run; when the status reads **ESPERA TECLADO**, type in "Escriba:" and click **Enviar ▶**.
6. Alerts show out-of-range accesses and unknown instructions; a bus conflict stops the control unit.

**Colour legend:** green = buffer with Enable = 1 · amber = Load = 1 · grey = high impedance · orange = block in transfer · violet = victim page · yellow = last byte accessed · blue = page/frame/instruction in use.

**Workbook sheets:** Panel · Programas · Memoria · Guia · ISA · Microcodigo · Catalogo · Estado · Bitacora.

![Simulator panel](docs/img/panel.jpg)

## 12. Quantum computing module

### 12.1 Fundamentals
- **Qubit**: |ψ⟩ = α|0⟩ + β|1⟩ with |α|² + |β|² = 1; its states are points on the **Bloch sphere**.
- **Superposition**: n qubits describe 2ⁿ amplitudes at once (300 qubits ≈ 2 × 10⁹⁰ > ~10⁸⁰ atoms in the observable universe).
- **Reversible unitary gates** (U†U = I): Pauli-X `[[0,1],[1,0]]`, Y, Z `[[1,0],[0,−1]]`, Hadamard H = 1/√2 `[[1,1],[1,−1]]`, S = diag(1, i), T = diag(1, e^{iπ/4}) and CNOT.
- **Entanglement**: Bell state |Φ⁺⟩ = (|00⟩ + |11⟩)/√2.
- **Destructive measurement**: collapses the state to 0 or 1 with probability |α|² and |β|².

### 12.2 Hardware

| | Transmon (superconducting) | Trapped ion |
|---|---|---|
| Reference T₁ | ≈ 157 µs (IBM Torino) | ≈ 100 s (IonQ Aria-1) |
| 2-qubit gate | ≈ 0.1 µs | ≈ 600 µs |
| Connectivity | chip neighbours | all-to-all |
| Environment | dilution refrigerator at 10–15 mK | vacuum and lasers |

- **Decoherence**: T₁ = time for the qubit to lose energy; T₂ ≤ 2·T₁ = time to lose phase.
- **Dilution cryogenics** (helium-3 in helium-4): 300 K → ≈ 50 K → 4 K (−269 °C) → ≈ 0.8 K → ≈ 100 mK → 10–15 mK at the mixing chamber. A 5 GHz photon equals h·f/k_B ≈ 0.24 K, so the chip must be far colder.
- **Hybrid architecture**: the classical host CPU (Python + Qiskit) compiles the circuit, control electronics send microwave pulses to the cryogenic QPU and the readout returns the counts to the CPU.

```mermaid
flowchart LR
    H["Classical host CPU<br/>Python + Qiskit"] -->|compiled circuit| C["Control electronics<br/>microwave pulses"]
    C -->|coaxial lines| Q["QPU · transmons<br/>10–15 mK"]
    Q -->|readout| R["Amplification and digitization"]
    R -->|counts 00 · 11| H
```

| | Von Neumann simulator | Quantum computer |
|---|---|---|
| Unit | bit: 0 or 1 | qubit: α\|0⟩ + β\|1⟩ |
| Operations | control word over buses | microwave pulses (gates) |
| Reading | does not destroy the data | measuring collapses the state |
| Result | deterministic | probabilistic (many shots) |
| Temperature | room | 10–15 mK |

### 12.3 Code: Bell state in Qiskit

```bash
pip install -r quantum/requirements.txt
python quantum/bell_state.py
```

The script [`quantum/bell_state.py`](quantum/bell_state.py) applies H to q0, CNOT(0, 1), a barrier and measurement, and simulates **1024 shots** on `AerSimulator`.

```
     ┌───┐      ░ ┌─┐
q_0: ┤ H ├──■───░─┤M├───
     └───┘┌─┴─┐ ░ └╥┘┌─┐
q_1: ─────┤ X ├─░──╫─┤M├
          └───┘ ░  ║ └╥┘
c: 2/══════════════╩══╩═
                   0  1
```

Expected result: **P(00) ≈ 50 %, P(11) ≈ 50 %, P(01) = P(10) = 0 %**. Each qubit is random on its own, but the two always agree.

### 12.4 3D presentation
[`slides/quantum_3d.html`](slides/quantum_3d.html) is a scroll-driven 3D tour (Three.js) of a cryogenic studio: animated 3D letters, the dilution refrigerator, the qubit floor and the chip, ending with the hands-on part showing the Qiskit code and the 1024-shot simulation. Open it in a browser with an internet connection.

## 13. Methodology: Kanban and Gitflow

- **Kanban** on GitHub Projects (*SCZ-Architecture-Kanban*): Backlog → Ready → In progress → Review → Done columns; every story is split into technical tasks with an owner, a branch and acceptance criteria.
- **Gitflow**: `main` (releases), `develop` (integration) and `feature/<surname>/<topic>` branches per member; everything goes in through a reviewed Pull Request with semantic commits (`feat:`, `fix:`, `docs:`, `test:`).

## 14. Repository layout

| Path | Content |
|---|---|
| `dist/` | ready-to-use simulator (`.ods`) |
| `src/` | macro modules, `.asm` programs and data |
| `build/` · `tests/` | workbook build and regression tests |
| `quantum/` | `bell_state.py` and `requirements.txt` |
| `slides/` | `quantum_3d.html`, 3D quantum computing presentation |
| `docs/` | checklist and manual images |
| `assets/` | logos |

## 15. Team

| Member | Role |
|---|---|
| **Josue Cartagena** ([@JosueCartagena](https://github.com/JosueCartagena)) | CPU, registers and ALU · ISA and assembler · control unit and control word · bus animation · program editor · quantum module (Qiskit and 3D presentation) |
| **Jussel Avila** ([@JusselAvila](https://github.com/JusselAvila)) | L1/L2 caches · MMU, page faults and swap · keyboard and LCD · documentation · testing · visual identity |

Open-source project made as a gift to the academic community · UCB "San Pablo" Santa Cruz · SIS-131 · II-2026.
