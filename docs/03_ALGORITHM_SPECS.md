# 03 — Algorithm Specifications (source of truth for behaviour)

Everything here is **normative**. Expected numbers were produced by an independent reference implementation and spot-checked by hand; machine-readable copies are in `tests/fixtures/golden.json`.

## 1. Conventions

- **Time** is an integer counted from 0. A segment `[start, end)` occupies time units `start .. end-1`.
- **Process order** = the order of the input list. "Input order" is the final tie-break everywhere.
- **IDLE**: if the CPU has no ready process, the timeline gets a segment with `pid = "IDLE"` from the current time to the next arrival. IDLE is not a process and never appears in per-process metrics.
- **Merging**: adjacent segments with the same `pid` and touching times (`a.end == b.start`) are merged into one. IDLE segments are also merged if adjacent (cannot normally occur).
- **Rounding**: averages, ratios and percentages are computed from exact integers, then rounded **once** with Python `round(x, 4)` (ratios, averages, throughput) or `round(x, 2)` (CPU utilisation percent). UI may display fewer decimals; stored values keep these.
- **Priority**: lower number = higher priority.

## 2. Scheduling metrics

For every process `p` with arrival `AT`, burst `BT`, first time on CPU `FS`, completion `CT`:

| Metric | Formula |
|---|---|
| Turnaround | `TAT = CT − AT` |
| Waiting | `WT = TAT − BT` |
| Response | `RT = FS − AT` |

Aggregates over `n` processes, `total_time = end of last segment` (the finishing time of the last process; IDLE at the start counts because time starts at 0):

| Metric | Formula |
|---|---|
| `avg_waiting`, `avg_turnaround`, `avg_response` | mean of the per-process values |
| `throughput` | `n / total_time` (processes per time unit) |
| `cpu_utilization` | `100 × busy / total_time`, `busy = sum of non-IDLE segment lengths = sum of bursts` |
| `context_switches` | Drop all IDLE segments from the merged timeline, then count adjacent pairs whose `pid` differs |

So `A, IDLE, B` counts **1** switch (A to B), and `A, B, A` counts **2**. A single process always has **0**.

## 3. Scheduling algorithms

All four share one signature: `(processes, quantum) -> list[Segment]` (raw merged timeline); metrics are computed by a shared `_build_result` helper so that every algorithm gets identical metric code.

### 3.1 FCFS — First Come First Served (non-preemptive)

Rule: among processes that have arrived and are unfinished, run the one with the **earliest arrival**; ties by input order. Run it to completion.

```
t = 0
while unfinished:
    ready = arrived (arrival <= t) and unfinished
    if none: emit IDLE until next arrival; t = that arrival; continue
    p = min(ready, key=(arrival, input_index))
    emit [t, t+burst) for p; t += burst
```

### 3.2 SJF — Shortest Job First (non-preemptive)

Same loop; choose `min(ready, key=(burst, arrival, input_index))`.

### 3.3 Priority (non-preemptive)

Same loop; choose `min(ready, key=(priority, arrival, input_index))`. No aging in base scope.

### 3.4 Round Robin (preemptive, time quantum `q`)

Conventions (important, they change the result):
1. Processes are admitted to the ready queue in `(arrival, input_index)` order when `arrival <= t`.
2. After a process runs for `min(q, remaining)`, **first** admit all processes with `arrival <= new_t`, **then** append the preempted process (if it still has work) to the **back** of the queue. So a process arriving exactly when a slice ends is queued **ahead of** the process that was just preempted.
3. If the queue is empty and processes remain, emit IDLE until the next arrival.
4. `FS` is the first time the process is dispatched.

```
queue = []; admit(t)
while unfinished:
    if queue empty: emit IDLE to next arrival; t = next arrival; admit(t); continue
    p = queue.pop(0); run = min(q, remaining[p]); emit [t, t+run) for p
    t += run; remaining[p] -= run
    admit(t)                       # arrivals up to and including t
    if remaining[p] > 0: queue.append(p)
    else: completion[p] = t
```
Merge adjacent same-pid segments afterwards (happens when a process is alone in the queue).

### 3.5 Worked example: the Sample dataset

| PID | AT | BT | Priority |
|---|---|---|---|
| P1 | 0 | 5 | 2 |
| P2 | 1 | 3 | 1 |
| P3 | 2 | 8 | 3 |
| P4 | 3 | 6 | 2 |

**FCFS** timeline: `P1[0,5) P2[5,8) P3[8,16) P4[16,22)`

| PID | CT | TAT | WT | RT |
|---|---|---|---|---|
| P1 | 5 | 5 | 0 | 0 |
| P2 | 8 | 7 | 4 | 4 |
| P3 | 16 | 14 | 6 | 6 |
| P4 | 22 | 19 | 13 | 13 |

Averages: WT **5.75**, TAT **11.25**, RT **5.75**; throughput **0.1818**; CPU **100.0**; context switches **3**; total time 22.

**SJF** timeline: `P1[0,5) P2[5,8) P4[8,14) P3[14,22)` (at t=5 the ready set is P2(3), P3(8), P4(6); P2 then P4 then P3).

| PID | CT | TAT | WT | RT |
|---|---|---|---|---|
| P1 | 5 | 5 | 0 | 0 |
| P2 | 8 | 7 | 4 | 4 |
| P3 | 22 | 20 | 12 | 12 |
| P4 | 14 | 11 | 5 | 5 |

Averages: WT **5.25**, TAT **10.75**, RT **5.25**; context switches **3**.

**Priority** gives the **same timeline and numbers as SJF** on this dataset (P2 has priority 1, P4 priority 2, P3 priority 3). That is a coincidence, not a bug. Do not "fix" it; the `TIE_PRIORITY` and a dedicated test dataset cover divergence.

**Round Robin, q = 2** timeline:
`P1[0,2) P2[2,4) P3[4,6) P1[6,8) P4[8,10) P2[10,11) P3[11,13) P1[13,14) P4[14,16) P3[16,18) P4[18,20) P3[20,22)`

| PID | CT | TAT | WT | RT |
|---|---|---|---|---|
| P1 | 14 | 14 | 9 | 0 |
| P2 | 11 | 10 | 7 | 1 |
| P3 | 22 | 20 | 12 | 2 |
| P4 | 20 | 17 | 11 | 5 |

Averages: WT **9.75**, TAT **15.25**, RT **2.0**; context switches **11**.

**Round Robin, q = 3** timeline:
`P1[0,3) P2[3,6) P3[6,9) P4[9,12) P1[12,14) P3[14,17) P4[17,20) P3[20,22)`
Averages: WT **8.5**, TAT **14.0**, RT **3.0**; context switches **7**.

Reading the results (use in viva): RR has the **best response time** (2.0 vs 5.75) but the **worst waiting and turnaround** (9.75 vs 5.25) and the most context switches (11). SJF has the lowest average waiting time, which is the textbook result.

### 3.6 Edge-case goldens

| Key in golden.json | Input | Expected timeline | Notes |
|---|---|---|---|
| `IDLE_GAP_FCFS` / `IDLE_GAP_RR_q2` | A(0,2), B(5,3) | `A[0,2) IDLE[2,5) B[5,8)` | avg WT 0.0, avg TAT 2.5, CPU util **62.5**, throughput 0.25, context switches **1** (IDLE is dropped, then the pair A,B differs) |
| `SINGLE_FCFS`, `SINGLE_RR_q1` | A(0,4) | `A[0,4)` | context switches 0; RR with q=1 merges to one segment |
| `TIE_SJF`, `TIE_PRIORITY` | A,B,C all (0,3,priority 1) | `A[0,3) B[3,6) C[6,9)` | ties resolved by input order |
| `RR_CONVENTION_q2` | A(0,4), B(2,2), C(3,1) | `A[0,2) B[2,4) A[4,6) C[6,7)` | proves arrival-before-requeue rule: A waits behind B and C is queued behind A |

## 4. Page replacement algorithms

Signature: `(refs, frames) -> list[FrameStep]`.

### 4.1 Common model

- `frames` slots numbered `0..F-1`, all start empty (`None`).
- For each reference `r` at index `i`:
  - **Hit** if `r` is in some slot: nothing is loaded; update algorithm bookkeeping (LRU recency).
  - **Fault** otherwise. If an empty slot exists, use the **lowest-numbered empty slot** (no victim). If all slots are full, pick a **victim** per algorithm and **reuse the victim's slot** for `r`.
- Each step records: `ref`, `frames` (tuple snapshot after the step), `fault`, `slot` (slot written or `None`), `victim` (page evicted or `None`).
- Totals: `faults`, `hits = n − faults`, `hit_ratio = hits/n`, `fault_ratio = faults/n` (both rounded to 4 decimals).

### 4.2 FIFO

Victim = the page that has been **in memory longest** (smallest load time). Hits do **not** change load time.

### 4.3 LRU

Victim = the page whose **most recent use** (hit or load) is oldest. Times are reference indices, so no ties are possible.

### 4.4 Optimal (Belady's OPT)

Victim = the page whose **next use is farthest in the future**. Pages never used again count as infinitely far. **Tie-break** (multiple pages with the same farthest next use, which only happens when several are "never again"): evict the one **loaded earliest** (FIFO order).

### 4.5 Worked examples (goldens)

**Short string** `7 0 1 2 0 3 0 4 2 3`, 3 frames. FIFO trace:

| ref | 7 | 0 | 1 | 2 | 0 | 3 | 0 | 4 | 2 | 3 |
|---|---|---|---|---|---|---|---|---|---|---|
| F0 | 7 | 7 | 7 | 2 | 2 | 2 | 2 | 4 | 4 | 4 |
| F1 | – | 0 | 0 | 0 | 0 | 3 | 3 | 3 | 2 | 2 |
| F2 | – | – | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 3 |
| result | F | F | F | F | H | F | F | F | F | F |

Faults: FIFO **9**, LRU **8**, Optimal **6** (hit ratios 0.1, 0.2, 0.4).
Optimal trace (frames after each step): `[7,-,-] [7,0,-] [7,0,1] [2,0,1](evict 7) [2,0,1](hit) [2,0,3](evict 1) [2,0,3](hit) [2,4,3](evict 0) [2,4,3](hit) [2,4,3](hit)`.

**Classic string** `7 0 1 2 0 3 0 4 2 3 0 3 2 1 2 0 1 7 0 1`, 3 frames: FIFO **15**, LRU **12**, Optimal **9** (hit ratios 0.25, 0.40, 0.55). Full FIFO step list is in `golden.json` (`paging.classic20_f3.FIFO.steps`).

**Boundary:** 1 frame gives **n faults** (10 for the short string, 20 for classic) for all algorithms. With frames at least the number of distinct pages, faults equal the number of distinct pages (6 for both strings above): these are **compulsory misses**.

### 4.6 Frame sweep, thrashing, Belady, effective access time

**Frame sweep**: for `F = 1..max_frames`, run the algorithm and record the fault count. Golden for the classic string:

| Frames | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| FIFO | 20 | 15 | 15 | 10 | 9 | 6 | 6 |
| LRU | 20 | 17 | 12 | 8 | 7 | 6 | 6 |
| Optimal | 20 | 13 | 9 | 8 | 7 | 6 | 6 |

**Thrashing**: a configuration is flagged **thrashing** when `fault_ratio >= THRASH_THRESHOLD = 0.5`. This is a teaching threshold, stated as such in the UI and the report. Constant lives in `analysis.py`.

**Belady's anomaly** string (`BELADY_STRING`): `1 2 3 4 1 2 5 1 2 3 4 5`.

| Frames | FIFO | LRU | Optimal |
|---|---|---|---|
| 3 | **9** | 10 | 7 |
| 4 | **10** | 8 | 6 |

FIFO faults go **up** (9 to 10) when frames go from 3 to 4. LRU and Optimal never do this (stack algorithms). `belady_demo()` returns both runs and a boolean `anomaly_detected`.

**Effective access time (SHOULD)**: `EAT = (1 − p) × ma + p × pft` with `p = fault_ratio`, defaults `ma = 100` ns and `pft = 8_000_000` ns (8 ms). Return nanoseconds as a float rounded to 2 decimals. Parameters are arguments, never hard-coded in the UI.

## 5. Integrated model

### 5.1 Reference issuance (how a schedule becomes a reference stream)

Each process `p` has a burst `BT` and a reference list of length `L`. When `p` executes its `k`-th CPU time unit (`k = 0 .. BT−1`, counted over the process's lifetime, not the segment), it issues the references with indices in `[ floor(k × L / BT), floor((k+1) × L / BT) )`.

Properties: exactly `L` references are issued over the whole burst, in order, spread as evenly as integers allow. If `L = BT` it is one reference per time unit. If `L < BT` some units issue none. If `L > BT` some units issue several.

Example: `BT = 4`, refs `[a b c d e f]` (`L = 6`): unit 0 issues `a`; unit 1 `b c`; unit 2 `d`; unit 3 `e f`.

Walk the **schedule timeline** in order (skip IDLE). For each segment, for each of its time units (oldest first) emit `RefEvent(time, pid, page)` where `time` is the absolute time unit. The result is the **global reference stream**.

All four sample processes have `L = BT`, so the stream is simple. Stream for FCFS: `P1:1 P1:2 P1:3 P1:1 P1:2 P2:4 P2:5 P2:4 P3:1 ...`. Stream for RR q=2 (22 references):
`P1:1 P1:2 P2:4 P2:5 P3:1 P3:2 P1:3 P1:1 P4:3 P4:8 P2:4 P3:6 P3:7 P1:2 P4:3 P4:9 P3:6 P3:1 P4:8 P4:3 P3:2 P3:7`

A process with an empty `refs` list issues nothing. Integrated mode requires every process to have non-empty refs (validation rule).

### 5.2 Global allocation

One pool of `F` frames. A page is identified by the pair `(pid, page)`: page 1 of P1 and page 1 of P3 are **different** pages. Run the chosen page algorithm over the **global stream**. Optimal uses future knowledge of the **global** stream. A victim may belong to a different process than the one faulting.

### 5.3 Local allocation

`share = F // n_processes` (integer division, must be at least 1; leftover frames are unused and the UI says so). Each process runs the page algorithm independently on **its own** reference list with `share` frames. The scheduler therefore **cannot** change the fault count. Total faults = sum over processes. The stream is still produced for display.

### 5.4 Expected integrated results (sample dataset, quantum 2)

**Global, F = 6** (12 distinct (pid,page) pairs, so 12 is the compulsory minimum):

| Scheduler | FIFO | LRU | Optimal |
|---|---|---|---|
| FCFS | 12 | 12 | 12 |
| RR q=2 | **20** | **19** | 13 |

Per-process faults, RR global FIFO: P1 5, P2 3, P3 7, P4 5. Under FCFS every process faults only on first touch: P1 3, P2 2, P3 4, P4 3.

Why (explain in viva): under FCFS each process runs to completion, so its working set (at most 4 pages) fits in 6 frames and nothing useful is evicted. Under RR four working sets (3+2+4+3 = 12 pages) compete for 6 frames, so pages are evicted before their next use. Optimal is almost unaffected because it knows which pages to keep.

**Local, F = 8** (share 2 per process), identical for FCFS and RR q=2:

| | FIFO | LRU | Optimal |
|---|---|---|---|
| Total | 18 | 19 | 16 |

Per process, FIFO: P1 5, P2 2, P3 7, P4 4. This shows the scheduling algorithm has **no effect** on faults with local allocation.

## 6. Insight rules (measurement-driven)

`generate_insights()` evaluates each rule below. A rule that does not apply returns nothing. Every `Insight` has `id`, `severity` (`info`, `warn`), `title`, `message` (a sentence built from the numbers), and `evidence` (dict of the numbers used). Messages must contain at least one measured number. Exact wording is up to the implementer but IDs and triggers are fixed.

| ID | Trigger | Message must state |
|---|---|---|
| `SCHED_BEST_WAIT` | at least 2 schedulers compared | Which algorithm has the lowest avg waiting time, the value, and the gap to the highest |
| `SCHED_RR_RESPONSE` | RR compared and RR has the lowest avg response but not the lowest avg waiting | The trade-off, with both numbers |
| `SCHED_CTX_COST` | RR context switches greater than FCFS context switches | RR switches N times vs M for FCFS |
| `SCHED_IDLE` | any schedule with `cpu_utilization < 100` | The utilisation and total idle time |
| `PAGE_BEST` | at least 2 page algorithms compared | Best algorithm, fault count, and percentage gap from Optimal for the others |
| `PAGE_BELADY` | a FIFO sweep shows faults(F+1) > faults(F) for some F | Which frame counts, and the two fault values |
| `PAGE_THRASH` | `fault_ratio >= THRASH_THRESHOLD` and `frames < distinct pages` | Fault ratio, frames, distinct pages |
| `PAGE_COMPULSORY` | `faults == distinct pages` | Faults equal compulsory misses; more frames cannot help |
| `INTEG_INTERLEAVE` | global allocation and two schedulers differ in total faults | Which scheduler caused how many extra faults, as number and percent |
| `INTEG_LOCAL_NEUTRAL` | local allocation | Scheduler does not change faults; total shown |

Percent formulas: gap from best = `(x − best) / best × 100`, rounded to 1 decimal; if `best == 0` use `n/a`.

## 7. Stretch algorithm specs (build only after the base is green)

Designed so each is a single function plus a registry line.

- **SRTF** (preemptive SJF): at every time unit pick the ready process with the least remaining time; ties by arrival then input order. Merge segments.
- **Preemptive Priority**: at every time unit pick the highest priority (lowest number); ties by arrival then input order.
- **Aging**: every `age_interval` time units a process spends waiting, its effective priority number decreases by 1 (minimum 0). Demonstrates starvation removal.
- **MRU**: victim = most recently used page.
- **LFU**: victim = least frequently used (count of hits plus the load); tie by earliest loaded.
- **Clock (second chance)**: circular pointer over slots with a reference bit; set on load and on hit; evict the first slot with bit 0 clearing bits while scanning.

Golden values for stretch algorithms are not provided. Derive them by hand in the test, with the hand calculation in a comment.
