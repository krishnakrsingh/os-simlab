# 08 — Viva, Demo and Submission Guide

The code will be written by coding agents, but **you** defend it. The examiners test understanding, and the brief requires a **live modification**. This guide makes sure you can explain everything and change the code on the spot.

Check your university's policy on AI-assisted development and disclose tool use if it is required. Whatever the policy, you must be able to explain every module.

## 1. Submission checklist (maps to the brief)

- [ ] GitHub repository with one commit per task (T00 to T16), clear messages, README with quick start
- [ ] `make check` green on a clean clone (tests, lint)
- [ ] Core coverage at least 90 percent (screenshot of `make cov`)
- [ ] Report (`docs/REPORT.md` exported to PDF) following section 2
- [ ] Screenshots in `docs/screenshots/` (names in doc 05 section 10)
- [ ] `docs/QA_LOG.md` with the manual QA run (doc 07 section 9)
- [ ] `docs/LIMITATIONS.md`
- [ ] Demo rehearsed twice with the script in section 3
- [ ] Laptop ready: virtualenv built, app starts offline, sample preset loaded, browser zoom 100 percent

## 2. Report skeleton (`docs/REPORT.md`)

1. **Title and abstract** (150 words): what OS SimLab is, the integration idea, headline result (FCFS 12 vs RR 20 faults).
2. **Objective and scope**: goals from doc 00 section 2; non-goals.
3. **Background**: one short paragraph each on scheduling, demand paging, page replacement, thrashing, Belady, global vs local allocation. Use the glossary in doc 00.
4. **Tools and environment**: Python version, Streamlit, Plotly, pytest, ruff, OS used.
5. **Design**: architecture diagram (doc 02 section 2), module table, data flow, why the core is a pure library.
6. **Algorithms**: for each algorithm, rule, tie-break, pseudo-code, a small worked example (doc 03). Include the integrated reference-issuance rule.
7. **Implementation notes**: registries, validation, determinism, how algorithms are added.
8. **Testing**: test strategy table (doc 07 section 1), three golden examples, one property test, coverage number, normal/boundary/invalid sample data tables (doc 07 sections 4 and 5).
9. **Results and output evidence**: screenshots with captions and the comparison tables (scheduling table, paging table, sweep, Belady, integrated global vs local).
10. **Observations and analysis**: the five findings in section 5 below, each tied to a number.
11. **Limitations and future work**: from `docs/LIMITATIONS.md` (section 6).
12. **Conclusion**.
13. **References**: course manual, Silberschatz *Operating System Concepts* chapters on CPU scheduling, virtual memory, and deadlock/memory management as applicable, Belady (1969) for the anomaly.
14. **Appendix**: repository layout, how to run, JSON input format.

## 3. Five-minute demo script

| Time | Action | Say (one sentence) |
|---|---|---|
| 0:00 | Open app, preset **Sample** | "Four processes with arrival, burst, priority and page references." |
| 0:30 | Tab 1, Round Robin, q=2, tick Compare all | "SJF gives the lowest waiting time, 5.25; RR gives the best response time, 2.0, but 11 context switches." |
| 1:30 | Tab 2, preset Classic, 3 frames, Compare all | "Same string: FIFO 15 faults, LRU 12, Optimal 9, the theoretical minimum." |
| 2:15 | Slide frames to 1, then back | "With one frame every reference faults. That is thrashing; the badge turns on at 50 percent." |
| 2:45 | Belady panel | "FIFO faults 9 times with 3 frames and 10 with 4. More memory made it worse." |
| 3:15 | Tab 3, Sample, FIFO, 6 frames, global, Compare | "Same processes, same memory. FCFS 12 faults, Round Robin 20. Scheduling changed paging." |
| 4:00 | Switch to local, 8 frames | "With per-process frames the scheduler cannot change the faults; the bars are identical." |
| 4:30 | Tab 4 Insights | "Every finding quotes the numbers it was computed from." |
| 5:00 | Invite a live change | "Pick an algorithm and I will add it live." |

Fallback if the app fails to start: run the CLI (`python -m ossim.cli integrated ...`) and show the doc 03 tables.

## 4. Viva questions with short answers

**Scheduling**
1. *Why does SJF minimise average waiting time?* Running short jobs first reduces the number of processes that wait behind long ones. It is optimal for simultaneous arrivals.
2. *Downside of SJF?* Needs burst times in advance and can starve long processes.
3. *Why does RR give better response time but worse waiting time here?* Each process gets the CPU within one round (RT 2.0), but long jobs are repeatedly interrupted so completion is later (WT 9.75). Also more context switches (11).
4. *What happens to RR when the quantum is very large? Very small?* Large: behaves like FCFS (golden test q=50). Small: many context switches and overhead.
5. *Define waiting, turnaround, response.* TAT = CT − AT, WT = TAT − BT, RT = first CPU − AT.
6. *Why does Priority equal SJF on the sample?* The priorities happen to order the ready jobs the same way. It is a coincidence of the data.
7. *Convoy effect?* A long first job delays short ones in FCFS (P3's 8 units delay P4 until t=16).
8. *How did you break ties?* Earliest arrival, then input order. Written in doc 03.
9. *RR rule when a process arrives exactly as a slice ends?* Admitted before the preempted process is re-queued. Test `RR_CONVENTION_q2`.

**Memory**
10. *Page fault steps?* Trap to OS, find the page on disk, pick a victim frame if full, load page, update page table, restart the instruction.
11. *Why is Optimal not implementable in real systems?* It needs future knowledge. It is a benchmark: 9 faults on the classic string.
12. *Why LRU approximates Optimal?* Past recency predicts near-future use (temporal locality).
13. *What is Belady's anomaly and which algorithms are immune?* FIFO can fault more with more frames. Stack algorithms (LRU, Optimal) cannot.
14. *Define thrashing.* Process spends more time paging than executing. In this tool: fault ratio at or above 0.5 (a teaching threshold).
15. *What are compulsory misses?* First reference to a page; cannot be avoided. Faults at least the number of distinct pages.
16. *Effective access time?* `EAT = (1 − p) × memory access + p × fault service time`. Even tiny p dominates because service time is milliseconds.

**Integration**
17. *How do scheduling and paging interact in your project?* A process issues page references only while running. The schedule fixes the interleaving of reference strings. With a shared frame pool, interleaving changes evictions.
18. *Why did RR cause 20 FIFO faults but FCFS only 12?* Under FCFS each working set (at most 4 pages) fits in 6 frames, so only compulsory misses (12) occur. Under RR, 12 pages from four processes compete for 6 frames and get evicted before reuse.
19. *Why no difference with local allocation?* Each process only touches its own frames and its own reference order, which the scheduler does not change.
20. *Why is Optimal barely affected?* It evicts the page used farthest away, so it keeps what will be needed regardless of interleaving (13 vs 12).
21. *How are references generated per time unit?* `floor(k·L/BT)` to `floor((k+1)·L/BT)` for the k-th unit; spreads L references over BT units.
22. *Limitations?* No TLB, no multi-level page table, no disk latency feeding back into scheduling, references are user-provided not real traces.

**Engineering**
23. *Why is the core separate from the UI?* Testable, deterministic, reusable by CLI and UI; the same functions power every view.
24. *How do you know it is correct?* Golden tests verified by hand, property tests (for example Optimal never faults more than LRU), fuzz test for invalid input.
25. *How would you add a new algorithm?* One function plus one registry line (section 7).

## 5. Five findings to quote (all measured, reproducible)

1. SJF has the lowest average waiting time (5.25) vs FCFS 5.75 and RR(q=2) 9.75 on the sample.
2. RR(q=2) has the best average response time (2.0) but costs 11 context switches vs 3.
3. On the classic string with 3 frames, Optimal has 9 faults, LRU 12, FIFO 15; FIFO shows no improvement from 2 to 3 frames (15 and 15).
4. FIFO suffers Belady's anomaly on the 12-reference string (9 faults at 3 frames, 10 at 4).
5. With 6 shared frames, switching the scheduler from FCFS to RR raises FIFO faults from 12 to 20 (+66.7 percent); with local frames the scheduler has no effect.

## 6. Limitations (put in `docs/LIMITATIONS.md`)

- Simulation on user-supplied data, not a real kernel or real traces.
- Non-preemptive SJF and Priority (no SRTF, no aging) in base scope.
- Page references are issued at a fixed rate per CPU time unit; page-fault delay does not block the process or change the schedule.
- No TLB, no multi-level page tables, no dirty-bit write-back cost, no working-set or page-fault-frequency allocation, no shared pages.
- Local allocation splits frames equally; proportional allocation is not implemented.
- Thrashing flag is a fixed 50 percent teaching threshold.
- Limits: at most 12 processes, 200 references each.

## 7. Live-modification playbook

Likely requests and exactly where to change code. Practise each once with the agent output you receive.

| Request | Where | Time |
|---|---|---|
| Change the default quantum or limits | `presets.py` default; limits in `validation.py` constants | 1 min |
| Change the thrashing threshold | `THRASH_THRESHOLD` in `analysis.py` | 1 min |
| Reverse priority meaning (higher number first) | `_priority` key function in `scheduling.py` | 2 min |
| Break ties differently in SJF | key tuple in `_sjf` | 2 min |
| Add SRTF | New function + registry line (code below) | 5 min |
| Add MRU page replacement | New function + registry line (code below) | 5 min |
| Add a metric (for example max waiting time) | `_build_result` in `scheduling.py`, dataclass field in `models.py`, one UI card | 8 min |
| Change Optimal's tie-break | `_optimal` victim selection | 2 min |
| Add a preset | `presets.py` dict entry | 2 min |

**Add SRTF** (preemptive SJF), in `scheduling.py`:

```python
def _srtf(processes, quantum):
    remaining = {p.pid: p.burst for p in processes}
    order = {p.pid: i for i, p in enumerate(processes)}
    t, segs = 0, []
    while any(remaining.values()):
        ready = [p for p in processes if p.arrival <= t and remaining[p.pid] > 0]
        if not ready:
            nxt = min(p.arrival for p in processes if remaining[p.pid] > 0)
            segs.append(Segment(IDLE, t, nxt))
            t = nxt
            continue
        p = min(ready, key=lambda p: (remaining[p.pid], p.arrival, order[p.pid]))
        segs.append(Segment(p.pid, t, t + 1))
        remaining[p.pid] -= 1
        t += 1
    return _merge_segments(segs)


SCHEDULERS["SRTF"] = _srtf
SCHED_LABELS["SRTF"] = "SRTF"
```
Expected on the sample: timeline `P1[0,1) P2[1,4) P1[4,8) P4[8,14) P3[14,22)`; avg WT **5.0**, TAT **10.5**, RT **4.25**. SRTF beats SJF (5.25) because it preempts P1 when the shorter P2 arrives.

**Add MRU**, in `paging.py` (victim = most recently used page):

```python
def _mru(refs, frames):
    slots, last_used, steps = [None] * frames, {}, []
    for i, page in enumerate(refs):
        fault, slot, victim = False, None, None
        if page in slots:
            last_used[page] = i
        else:
            fault = True
            if None in slots:
                slot = slots.index(None)
            else:
                victim = max(slots, key=lambda p: last_used[p])
                slot = slots.index(victim)
            slots[slot] = page
            last_used[page] = i
        steps.append(FrameStep(i, page, tuple(slots), fault, slot, victim))
    return steps


PAGE_REPLACERS["MRU"] = _mru
PAGE_LABELS["MRU"] = "MRU"
```
Expected: short string at 3 frames gives **8** faults; classic string at 3 frames gives **16** (worse than FIFO 15 and LRU 12, because recent pages are likely to be reused: explain temporal locality).

After adding either, run `make test` (registry-driven UI and CLI pick it up automatically) and show the new row in the comparison table.

## 8. "Know your code" study plan (before the viva)

1. Read doc 03 end to end; redo RR q=2 on paper and match the timeline.
2. Redo the FIFO trace for `7 0 1 2 0 3 0 4 2 3` by hand (9 faults).
3. Open `scheduling.py`: find `_round_robin`; explain the admit-before-requeue line.
4. Open `paging.py`: find `_optimal`; explain the tie-break.
5. Open `integrated.py`: explain `build_reference_events` using the BT=4, 6 refs example.
6. Run the tests; break one line on purpose (swap `<=` to `<` in RR admit) and watch the golden test fail; revert.
7. Practise both live modifications from section 7 without looking at the code.
8. Run the demo script twice with a timer.
