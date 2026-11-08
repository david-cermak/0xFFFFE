---
marp: true
theme: default
paginate: true
size: 16:9
header: 'Mutation Testing'
footer: 'Are we actually testing our tests? · David Cermak'
style: |
  section {
    font-size: 28px;
  }
  .kicker {
    display: inline-block;
    font-size: 0.58em;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #e8590c;
    border: 1px solid #e8590c;
    border-radius: 999px;
    padding: 0.18em 0.7em;
    margin-bottom: 0.7em;
  }
  h1 {
    font-size: 1.55em;
  }
  h2 {
    font-size: 1.15em;
  }
  pre {
    font-size: 0.72em;
  }
  table {
    font-size: 0.75em;
  }
  a {
    color: #0a66c2;
  }
---

<!-- _class: lead -->
<!-- _paginate: false -->
<!--
Opening hook. Do not start with definitions. Start with the question every developer should ask about a green test run.
-->

<span class="kicker">C/C++ · Mull · real projects</span>

# Mutation Testing

## Are we actually testing our tests?

### If I introduce a small error into the code, would my tests catch it?

**David Cermak** · Embedded developer · 2026

---

## Agenda

* Why code coverage isn't enough
* From fault injection to mutation testing
* Mull: how it works and how to wire it up
* Three real projects, three different test libraries: Catch2, Unity, and check

<p class="source">your test is a code too ...and it can be wrong</p>

---


![bg left width:650px](mutation-tests.jpg)

# Kill mutants
# Fear survivors
# Rinse, repeat

---

![width:720px](mario.png)

https://www.thegamer.com/how-ionizing-particle-outer-space-helped-super-mario-64-speedrunner-save-time/

---

![bg left width:620px](off-by-one.png)

# Only 2 hard problems in CS

## 1. Cache invalidation,
## 2. Naming things,
## 3. and off-by-1 errors.

-- Leon Bambrick


---


![width:1024px](cw-light.png)

---

<span class="kicker">Part 1 · The problem</span>

<br>

<blockquote class="big">“If I were to introduce a small error into the code, would my tests catch it?”</blockquote>

### AI-assisted programming produces a lot more code
- Review: *is this code correct?*
- Tests: *does this code still work?*
- Mutation testing: asks: *would a test notice if this code were wrong?*


**Many tests, weak suite** → Tests exercise code, happy paths, but not the boundaries

---


# Coverage measures execution, not detection

 **Line coverage** → Was this line executed?
 **Branch coverage** → Was this branch taken?
 **Mutation score** → Would a test fail if this changed?
<br>

> 100% coverage is not 100% confidence.

**High coverage, production bug** → The line ran, but nothing asserted the result

---

# A real protocol bug

```c
/* WebSocket frame length: choose the RFC length form */
if (len <= 125) {          /* 7-bit length  */
    ws_header[header_len++] = (uint8_t)(len | mask_flag);
} else if (len < 65536) {  /* 16-bit, length byte 126 */
    /* ... */
}
```

Mull mutates `cxx_le_to_lt`: `<=` becomes `<`.

- A **125-byte** payload now takes the 16-bit path.
- A 200-byte test already covered the 16-bit branch.
- Nothing asserted the 125-byte boundary → the **mutant survived**.

<p class="source">Coverage was green. The wire format was wrong.</p>

---

<span class="kicker">Part 2 · From fault injection to mutation testing</span>

# Fault injection: break it to understand it

**Fault injection (FI)** is the study of how systems behave under unusual stress.

- Induce faults in hardware: voltage drops, clock glitches, laser pulses, EM bursts, DRAM row hammering.
- Observe unintended values, unintended execution, crashes or leaked secrets.
- Used offensively: bypass secure boot, escalate privileges, extract keys.
- Used defensively: measure resilience before an attacker does.

<blockquote>“Torturing chips until they submit or reveal secrets.”</blockquote>

---

# The FI toolbox

| Technique | Mechanism | Cost (est.) | Character |
|---|---|---|---|
| **Clock / voltage glitch** | Violate timing constraints | $50 – $600 | Easy, affects the whole chip |
| **EMFI** | EM pulse near the die | $4k – $10k+ | Local, no board modification |
| **Laser FI** | Ionizing radiation on a spot | $500 – $50k+ | Extremely precise, needs decapsulation |
| **RowHammer** | Repeated DRAM row activation | Software-only | No physical access required |

<br>

Reported success rates vary wildly: **~1.4%** for clock/voltage glitching, **~2%** for EMFI, **~100%** for laser with careful tuning (better measured as average time-to-success).

---

# Fault models and abstraction levels

**Fault models** describe what the fault does:

`bit flip` · `bit set/reset` · `random byte`
`instruction skip` · `execution fault` · `stuck-at`

**Abstraction levels** describe where it lands:

```text
physics  →  gates/registers  →  ISA/bit/byte  →  assembly  →  source code
```

- **bit flip** (circuit designer)
- **instruction skip** (ISA engineer)
- **control-flow hijack** (application developer)

---

# Fault injection vs. Mutation testing

| | **Fault injection** | **Mutation testing** |
|---|---|---|
| **Target** | Hardware / system security | Test-suite quality |
| **Fault** | Voltage, clock, laser, EMFI | One operator changed in code |
| **Observable** | Crash, wrong result, leaked key | A test fails. Or not |
| **Goal** | Assess resilience | Assess detection |


---

<span class="kicker">Part 3 · Mutation testing and Mull</span>

# Mutation testing: the flow

1. Take the compiled program.
2. Apply **one** small semantic change: `<=` → `<`, `+` → `-`, `==` → `!=`.
3. Run the test suite once.
4. Repeat for every mutant.

<br>

| Result | Meaning |
|---|---|
| **Killed** | At least one test failed → the suite noticed the change |
| **Survived** | Every test passed → the suite did not notice |

---

# Mutation testing

- Mutators are **deterministic**: the same code and rules produce the same mutants.
- No random inputs, no fuzzing, no production traffic.

<br>

<p class="source">This is fault injection aimed at the test suite instead of the hardware.</p>

---

# Mutation score **= killed / (killed + survived)**

Example: 7 killed out of 10 mutants → **70%**.

* Your suite detects 70% of the injected semantic changes.

## It tells you

* your suite detects 70% of the injected semantic changes.

## It does not tell you

- **Equivalent mutants** (cannot be killed): change not is observable.
- **Timed-out mutants** (counted as killed): timeout is a hang

---

# Mull: Practical mutation testing for C/C++

- Open-source, LLVM-based mutation testing for **C and C++**.
- Works at the **LLVM IR** level; uses Clang’s AST to keep mutations tied to real source locations.
- A **Clang pass plugin** instruments the program at compile time.
- All mutants live in **one binary**, each hidden behind a conditional flag.
- `mull-runner` activates one mutant per run, in a child process.
- Supports LLVM **13 → 22**; reporters for IDE warnings, SQLite, JSON/HTML, and patches.

---

# Mull: How the run works

```text
 C/C++ sources
      │
      │  clang -fpass-plugin=/usr/lib/mull-ir-frontend-18
      ▼
 one instrumented binary: contains N dormant mutants
      │
      ▼
 mull-runner
      ├── warm-up run
      ├── baseline run            (suite must pass: exit 0)
      └── mutant #1 … mutant #N   (one child process per mutant)
                │
                ▼
      killed  /  survived  /  timed out
```

- A **failing** test exits non-zero → mutant killed.
- A **passing** test exits zero → mutant survived.

---

# Mull: Mutators

| Group | Examples |
|---|---|
| `cxx_boundary` | `<=` → `<`, `<` → `<=`, `>=` → `>`, `>` → `>=` |
| `cxx_comparison` | `==` → `!=`, `<` → `>=`, `>=` → `<`, `>` → `<=` |
| `cxx_increment` | `x++` → `x--`, `--x` → `++x` |
| `cxx_arithmetic` | `+` → `-`, `-` → `+`, `*` → `/`, `/` → `*`, `%` → `/` |
| `cxx_bitwise` | `&` → `\|`, `\|` → `&`, `<<` → `>>`, `^` → `\|` |
| `cxx_calls` | remove a `void` call, replace a scalar call with `42` |

<br>

Start narrow: **boundary + comparison + increment + arithmetic**.
These map directly to the bugs that hurt in embedded C.

---

# Mull: Configuration

```yaml
# mull.yml
mutators:
  - cxx_boundary
  - cxx_comparison
  - cxx_increment
  - cxx_arithmetic

includePaths:
  - .*/src/core/ipv4/dhcp\.c$

excludePaths:
  - .*/test/.*
  - .*/contrib/.*
  - .*/src/apps/.*
```

---

# Mull: Running it

```bash
# lwIP: rebuild the check port with the Mull plugin, run one suite
cd test/unit
./scripts/run_mull.sh dhcp

# -> mull_reports/lwip_dhcp.sqlite
sqlite3 mull_reports/lwip_dhcp.sqlite \
  "SELECT line_number, mutator, execution_status
     FROM mutant WHERE execution_status = 2 LIMIT 20;"
```

| `execution_status` | Meaning |
|---|---|
| `1` | **Killed**: test failed |
| `2` | **Survived**: all tests passed |
| `3` | **Timed out**: killed by the runner’s timeout |


---

<span class="kicker">Part 4 · Three projects, one loop</span>

# 3 test frameworks

| Project | Suite | Scope | Result |
|---|---|---|---|
| **`tcp_transport`** | Catch2 host tests | `transport_ws.c` | 232 mutants · **55.2%** score |
| **mDNS** | Unity host tests | `mdns_*.c` | Wiring + `test_pcb` · survivors triaged |
| **lwIP** | `check` unit tests | `dhcp.c` | 243 mutants · **~39%** score |

> See the links in the last slide

---

# Demo

```
[info] Using config /home/david/repos/0xFFFFE/methods/mull/esp-idf/components/tcp_transport/host_test/mull.yml
[info] Warm up run (threads: 1)
       [################################] 1/1. Finished in 1ms
[info] Applying file path filter (threads: 32)
       [################################] 232/232. Finished in 4ms
[info] Baseline run (threads: 1)
       [################################] 1/1. Finished in 1ms
[info] Running mutants (threads: 32)
       [################################] 232/232. Finished in 80ms
[info] Results can be found at '/home/david/repos/0xFFFFE/methods/mull/esp-idf/components/tcp_transport/host_test/mull_reports/tcp_transport_ws.sqlite'
[info] Surviving mutants: 116
[info] Total execution time: 127ms
Wrote /home/david/repos/0xFFFFE/methods/mull/esp-idf/components/tcp_transport/host_test/mull_reports/tcp_transport_ws_survivors.txt (116 survivors, score 50.0%)

Report: /home/david/repos/0xFFFFE/methods/mull/esp-idf/components/tcp_transport/host_test/mull_reports/tcp_transport_ws.sqlite
Survivors (clickable): /home/david/repos/0xFFFFE/methods/mull/esp-idf/components/tcp_transport/host_test/mull_reports/tcp_transport_ws_survivors.txt
```
---

# Demo (cont'ed)

```
/transport_ws.c:628:85: warning: Survived: Replaced != with == [cxx_ne_to_eq]
        if (data_ptr[0] != 0 || data_ptr[1] != 0 || data_ptr[2] != 0 || data_ptr[3] != 0 ||
                                                                                    ^
/transport_ws.c:639:75: warning: Survived: Replaced > with >= [cxx_gt_to_ge]
    if ((ws->frame_state.opcode & WS_OPCODE_CONTROL_FRAME) && payload_len > 125) {
                                                                          ^
/transport_ws.c:644:26: warning: Survived: Replaced > with >= [cxx_gt_to_ge]
        while (remaining > 0 && len > 0) {
                         ^
/transport_ws.c:644:26: warning: Survived: Replaced > with <= [cxx_gt_to_le]

```

---
<span class="kicker">Part 5 · Takeaways</span>

# Tool overview

| Tool | Answers | Does **not** answer |
|---|---|---|
| **Coverage** | Did the line run? | Did we assert the result? |
| **Sanitizers** | Did it crash or hit UB? | Is the behavior correct? |
| **Static analysis** | Could this be wrong? | Would a test notice? |
| **Mutation testing** | Would a test catch this change? | Is the original code correct? |

---

# Tool overview (cont'ed)

| Tool | Answers | Does **not** answer |
|---|---|---|
| Fuzzing	| Can unexpected inputs trigger failures?	| Is the behavior correct for all inputs? |
| Property-based testing | Does the behavior satisfy specified properties across generated inputs? | Are the properties themselves correct and complete? |
| Cyclomatic complexity	| How many independent paths does the control flow have? | Are those paths tested or correct? |
| MISRA compliance | Does the code comply with the selected coding rules?	| Is the code defect-free? |
| Formal verification | Does the implementation satisfy specified properties under stated assumptions? | Are the specification and assumptions correct? |

---

# Takeway

<blockquote class="big">If I introduce a small error, will a test fail?</blockquote>

- Mutation testing **complements** coverage, sanitizers and static analysis.
- A survivor is a **lead**, not a verdict.
- Timeout are bugs -> unit tests should be fast
- Mutation score -> focused on corner cases
