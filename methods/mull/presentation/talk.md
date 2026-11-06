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

## Same tool, three codebases

| Project | Suite | Scope | Result |
|---|---|---|---|
| **`tcp_transport`** | Catch2 host tests | `transport_ws.c` | 232 mutants · **55.2%** score |
| **mDNS** | Unity host tests | `mdns_*.c` | Wiring + `test_pcb` · survivors triaged |
| **lwIP** | `check` unit tests | `dhcp.c` | 243 mutants · **~39%** score |

<br>

The loop is always the same:

> **find a meaningful survivor → sharpen one assertion → re-run → confirm it disappears**

<p class="source">Not a leaderboard. Different suites, different maturity, different value.</p>

---

## Case 1 · `tcp_transport`: WebSocket host tests

- ESP-IDF `tcp_transport` host tests: **Catch2 + CMock**, Linux target.
- Focus: WebSocket (`transport_ws.c`) and SOCKS proxy.
- Baseline: all tests pass; `transport_ws.c` line coverage **~78%**, **35/35** functions exercised.
- Mull scoped to `transport_ws.c`: **232 mutants**, **128 killed**, **104 survived** → **55.2%**.
- Build trick: the IDF host test is built with GCC, so the script recompiles **only `transport_ws.c`** with clang-18 + the Mull IR frontend, then relinks.
- Local tool, **not part of CI**.

<p class="source">SQLite detail: 71 mutants failed assertions, 57 timed out — timeouts count as killed but are a separate signal.</p>

---

## The survivor at the 125-byte boundary

```c
/* transport_ws.c — _ws_write() */
if (len <= 125) {          /* 7-bit length */
    ws_header[header_len++] = (uint8_t)(len | mask_flag);
} else if (len < 65536) {  /* 16-bit length, byte 126 */
```

Mull: `cxx_le_to_lt` turns `<=` into `<`. A **125-byte** payload then takes the 16-bit path.

Fix — write exactly 125 bytes and assert the short header:

```c
REQUIRE(hdr.size() == 6);                         // 2-byte header + 4-byte mask
REQUIRE((static_cast<uint8_t>(hdr[1]) & 0x7F) == 125);  // not 126
```

| | Before | After |
|---|---|---|
| `transport_ws.c:422:13` `cxx_le_to_lt` | **survived** | **killed** (gone from report) |
| Surviving mutants | 105 | **104** |
| Mutation score | 54.7% | **55.2%** |

<p class="source">The 200-byte test covered the 16-bit branch; only the boundary assertion killed the mutant.</p>

---

<!-- _class: compact -->

## A survivor that matches a shipped bug

`23572e043e3` (June 2025): **off-by-one buffer corruption when the WS header buffer is full.**

```c
/* the shipped bug: NUL written one past the buffer */
if (ws->response_header_len < header_len)
    header_len = ws->response_header_len;
strncpy(ws->response_header, ws->buffer, header_len);
ws->response_header[header_len] = '\0';
```

Current fix (`cfec8480a31`) separates the copy length:

```c
int copy_len = header_len;
if (ws->response_header_len - 1 < header_len)
    copy_len = ws->response_header_len - 1;
strncpy(ws->response_header, ws->buffer, copy_len);
ws->response_header[copy_len] = '\0';
```

Two mutants still survive at line 279:

- `:279:36` · `cxx_sub_to_add` → `response_header_len + 1 < header_len`
- `:279:40` · `cxx_lt_to_le` → `response_header_len - 1 <= header_len`

<p class="source">The `+` mutant is the shipped bug, shifted by one. Coverage was green; the exact-fit length was not.</p>

---

<!-- _class: compact -->

## Why the existing test lets them live

The “happy flow with smaller response header” test:

- user buffer `response_headers_len = 130`
- `make_response()` is **135** bytes (129-byte HTTP header + 6-byte frame)
- marker checked at index 130

| Predicate | `130` vs `135` | Path |
|---|---|---|
| correct: `len - 1 < header_len` | `129 < 135` | truncate to 129 |
| mutant `+`: `len + 1 < header_len` | `131 < 135` | **same** truncate |
| mutant `<=`: `len - 1 <= header_len` | `129 <= 135` | **same** truncate |

The marker guards a deep truncation. Both mutants still truncate — so the marker and the 129-byte string stay valid.

**Kill them with the lengths around the threshold:**

- buffer **equal** to bytes read (`130 / 130`) → the `+` mutant writes the NUL over the marker.
- buffer **one past** the read (`130 / 129`) → the `<=` mutant drops the last valid byte.

<p class="source">Both cases would also have failed the pre-fix code. That is the point: the test now pins the boundary.</p>

---

<!-- _class: compact -->

## Case 2 · mDNS: wiring Mull into a real component

- ESP-IDF mDNS host unit tests: **Unity + CMock + ASan/UBSan**.
- Suites: `test_receiver`, `test_sender`, `test_browse`, `test_pcb`.
- `mull.yml` scopes mutants to **`mdns_*.c` only**; tests, stubs, mocks, Unity are excluded.
- One command per suite:

```bash
./scripts/run_mull.sh test_pcb
# -> mull_reports/mdns_test_pcb.sqlite
```

- `execution_status = 2` → surviving mutant; `1` → killed, `3` → timed out.
- Commit `3250205` — *“feat(mdns): Use mutation test engine Mull”* — 6 files, **+192 / −31**.

<p class="source">Guide: <a href="../protocols/components/mdns/tests/host_unit_test/USING_MULL.md">USING_MULL.md</a>.</p>

---

## The commit also hardens count-then-fill loops

**Before** — fill the VLA with the same count used to size it:

```c
size_t srv_count = 0;
mdns_srv_item_t *a = s_server->services;
while (a) { srv_count++; a = a->next; }
...
while (a) { services[i++] = a; a = a->next; }
mdns_priv_pcb_send_bye_service(services, srv_count, include_ip);
```

**After** — bound the fill and pass the count actually written:

```c
for (mdns_srv_item_t *s = a; s; s = s->next) srv_count++;
...
while (a && i < srv_count) { services[i++] = a; a = a->next; }
mdns_priv_pcb_send_bye_service(services, i, include_ip);
```

- `test_pcb` exercises the real PCB restart/probe service collection (`mdns_send` mocked), so ASan actually sees this path.
- Older suites mocked `mdns_pcb`; the path never ran under sanitizers.

<p class="source">Count-then-fill VLA loops are exactly where static `ArrayBound` and ASan earn their keep.</p>

---

## mDNS: the tooling is complementary

| Tool | Question it answers |
|---|---|
| **Unity + ASan/UBSan** | “Does this path crash or misbehave on real inputs?” |
| **clang-tidy `ArrayBound`** | “Could this loop write past an array even if we have not hit it yet?” |
| **Mull** | “If this check or operator were wrong, would our tests notice?” |

<br>

- Use Mull to find **weak spots in `test_pcb`** — not to replace sanitizers or static analysis.
- First runs will show survivors. Normal.
- Some survivors are **equivalent**; that is OK.
- Treat the score as a **signal to add assertions or coverage**, not a hard CI gate yet.

<p class="source">mDNS README: “good for ‘would our tests notice if this `<` became `<=`?’, not for inventing race/list-growth scenarios.”</p>

---

## Case 3 · lwIP: DHCP under the microscope

- lwIP unit tests: `test/unit`, unix `check` port, **check 0.15.2**.
- Scope: **DHCP** suite (`test_dhcp.c`, 5 checks) and **`src/core/ipv4/dhcp.c` only**.
- Baseline: **137 checks pass**.
- Toolchain: clang **18.1.3**, Mull **0.34.0**.
- Result: **243 mutants**, **94 killed** (87 failed + 7 timed out), **149 survived** → **~39%**.

<br>

> The DHCP suite validates the happy path end-to-end, but leaves most of the lease lifecycle, error handling, and option parsing unasserted.

<p class="source">Run: <a href="../test/mull/README.md">test/mull/README.md</a>. Report: <code>mull_reports/lwip_dhcp.sqlite</code>.</p>

---

## Where the lwIP suite is blind

| Function | Survived / total | Why it survives |
|---|---|---|
| `dhcp_rebind` | **0 / 12** | RENEW/REBIND path never driven |
| `dhcp_reboot` | **0 / 12** | REBOOT message builder unasserted |
| `dhcp_t2_timeout` | **0 / 10** | Rebind timer never fires |
| `dhcp_supplied_address` | **0 / 5** | Never called at all |
| `dhcp_fine_tmr` | **0 / 4** | Lease math never asserted |
| `dhcp_conflict_callback` | **0 / 3** | ACD decline path untested |
| `dhcp_inform` | **0 / 2** | Stateless config untested |
| `dhcp_parse_reply` | **20 / 48** | Best-covered — still pbuf chains, malformed options |
| `dhcp_recv` | **14 / 26** | State dispatch only partially checked |

<p class="source">A whole feature can be at 0% mutation score while line coverage looks respectable.</p>

---

<!-- _class: compact -->

## The timeout finding: a survivor can be a hang

**7 mutants hang the suite** — all are loop bounds mutated from `i < N` to `i <= N`.

| File / line | Loop |
|---|---|
| `dhcp.c:740` | DNS-server loop |
| `dhcp.c:1053` | Parameter-request-list loop |
| `dhcp.c:1179` | Parameter-request-list loop |
| `dhcp.c:518` | Timer condition |

<br>

- Under plain `make check`, these would **hang forever** — or leak an orphaned 100%-CPU child.
- The harness uses `CK_FORK=no` plus `--minimum-timeout 10000`, so Mull can kill a hung mutant.
- But **timeout ≠ assertion failure**. Mull counts it as killed; treat it as a separate **liveness** signal.
- **Loop-bound style matters:** prefer `i + 1 <= N` or a `size_t` bound.

<p class="source">The “point with the test timeout” from <a href="../test/mull/README.md">test/mull/README.md</a>.</p>

---

<!-- _class: compact -->

## lwIP: recommendations that raise the score

1. **Lease-lifecycle test** — start → ACK → advance `dhcp_fine_tmr` past t1/t2 → assert DHCPREQUEST and re-entry to BOUND. Covers `dhcp_renew`, `dhcp_rebind`, both timeouts (**~55 mutants**).
2. **Assert lease values** after ACK: `offered_t0_lease`, `t1_renew_time`, `t2_rebind_time`, `lease_used`.
3. **Feed chained (fragmented) pbufs** into `send_pkt` to reach the `q->next` walk in `dhcp_parse_reply`.
4. **Add DHCPINFORM + infinite lease** (`0xffffffff`) and a forced `dhcp_supplied_address` mismatch.
5. **Check exact bytes** of one DISCOVER and one REQUEST — TLVs, offsets, lengths.
6. **Rewrite risky loop bounds** so `i <= N` cannot walk off the array.

<p class="source">Full 243-mutant DHCP run: ~5 min on 4 workers. Run one focused suite at a time.</p>

---

<span class="kicker">Part 5 · Takeaways</span>

## Complement, not replacement

| Tool | Answers | Does **not** answer |
|---|---|---|
| **Coverage** | Did the line run? | Did we assert the result? |
| **Sanitizers** | Did it crash or hit UB? | Is the behavior correct? |
| **Static analysis** | Could this be wrong? | Would a test notice? |
| **Mutation testing** | Would a test catch this change? | Is the original code correct? |

<br>

> Mutation testing is **fault injection for your test suite**.

- It finds weak assertions, missing boundary cases, and dead-in-test branches.
- It does not find races, leaks, or memory corruption on its own.
- The strongest signal comes from using all four together.

---

## Adoption playbook

1. **Pick one suite that matters** — not the whole repository.
2. **Get the baseline green** and scope `mull.yml` to one module.
3. **Start with boundary + comparison + increment + arithmetic.**
4. **Triage survivors** into three buckets:
   - missing test or assertion,
   - equivalent mutant (document and ignore),
   - hang / timeout (investigate as a liveness bug).
5. **Fix one meaningful survivor**; re-run; confirm it disappears.
6. **Keep it local first.** Add incremental Git-diff mode for PRs; gate CI only after the suite is broad.

<br>

Do not chase 100%. Chase **the survivor that maps to a bug you care about**.

<p class="source">Mull supports incremental mutation testing with <code>gitDiffRef</code> and <code>gitProjectRoot</code>.</p>

---

## Takeaways

- **Coverage says code ran. Mutation says tests would notice.**
- A survivor is a **lead**, not a verdict.
- Equivalent mutants are noise; **hangs are bugs**.
- Mutation testing **complements** coverage, sanitizers and static analysis — it does not replace them.
- AI writes more code; the tests need testing too.
- The loop is small: **survivor → sharper assertion → re-run → gone**.

<blockquote class="big">If I introduce a small error, will a test fail?</blockquote>

<p class="source">If the answer is “not sure”, run Mull on one focused suite this week.</p>

---

<!-- _class: lead -->
<!-- _paginate: false -->

<span class="kicker">References & questions</span>

# Thank you

## Questions?

<br>

**Sources**

- [SoK: A Beginner-Friendly Introduction to Fault Injection Attacks](../test/mull/fi-sok.md)
- [Mull documentation](../mull/docs/) — Getting Started, How Mull Works, Config, Supported Mutations
- [tcp_transport host tests](../idf/components/tcp_transport/host_test/README.md) · [Mull slides](../idf/components/tcp_transport/host_test/mull_reports/slides.md)
- [mDNS: Using Mull](../protocols/components/mdns/tests/host_unit_test/USING_MULL.md) · commit `3250205`
- [lwIP: mutation testing the DHCP suite](../test/mull/README.md) · [Mull config](../test/mull/mull.yml)

<br>

**David Cermak** · `cermak@espressif.com`
