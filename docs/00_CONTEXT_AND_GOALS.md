# 00 — Context and Goals

## 1. Where this project comes from

This is the capstone for the **Operating Systems** course (B.Tech CSE). The university supplied a list of 60+ capstone ideas. This project is **#19: CPU Scheduling + Virtual Memory Simulator**, chosen because it is the most visual option (Gantt charts, frame tables, comparison graphs) and because it integrates two lab areas (CPU scheduling, virtual memory) into one system.

The course manual expects every capstone to show real OS concepts, not a single textbook algorithm. Submission and viva expectations, taken from the capstone brief:

- Objective, tools used, algorithm description
- Normal, boundary and invalid test data
- Output evidence (screenshots, charts, tables)
- Observations and limitations
- GitHub repository with commit history
- A **live demonstration** and a **live modification during the viva**

## 2. Goal (one sentence)

Build an interactive, well-tested simulator that **runs CPU scheduling and page replacement on the same set of processes, visualises both, and measures how the scheduling order affects page faults**, so a student can explain *why* each algorithm behaves the way it does.

## 3. The central idea ("integration thesis")

Most student projects implement scheduling and paging separately. OS SimLab connects them:

> A process issues page references **only while it is on the CPU**. The scheduler therefore decides how the processes' reference strings are **interleaved** in time. With a **shared (global) frame pool**, interleaving changes which pages get evicted, so **the same processes with the same memory can fault more or less depending on the scheduling algorithm**.

Expected, verified result on the bundled sample (6 shared frames, quantum 2): FCFS keeps each process's pages together and causes **12** faults under FIFO, while Round Robin interleaves four working sets and causes **20** faults. With **local** (per-process) frames the scheduler has no effect on faults. This contrast is the headline demo and the best viva talking point. Exact numbers are in `tests/fixtures/golden.json` and `03_ALGORITHM_SPECS.md`.

## 4. Success criteria

The project is successful when all of these are true:

1. All four scheduling algorithms and all three page-replacement algorithms produce exactly the golden values in `tests/fixtures/golden.json`.
2. The integrated mode reproduces the golden fault counts for global and local allocation.
3. The UI shows Gantt charts, frame tables, comparison charts and an insights panel for the sample data in under 1 second.
4. Invalid input never crashes the app; the user sees a clear message next to the offending field.
5. Core test coverage is at least 90 percent and the whole suite runs in under 10 seconds.
6. A developer who has never seen the code can add a new algorithm (for example SRTF or MRU) in under 5 minutes by following `08_VIVA_AND_SUBMISSION.md`.
7. The student can run a 5-minute demo and answer the viva questions in `08_VIVA_AND_SUBMISSION.md`.

## 4b. Capstone rubric mapping

| Brief requirement | How OS SimLab satisfies it |
|---|---|
| 1. A real OS concept | CPU scheduling, context switching, demand paging, page replacement, thrashing, Belady's anomaly, global vs local frame allocation |
| 2. Two or more algorithms/techniques | 4 schedulers, 3 page replacers, plus the integrated model |
| 3. Input validation | Central validator (`ossim/validation.py`), field-level messages, limits in PRD section 6 |
| 4. Performance metrics | Waiting, turnaround, response, throughput, CPU utilisation, context switches, page faults, hit and fault ratio, effective access time |
| 5. Visualisation or meaningful output | Plotly Gantt, frame table, comparison bars, frame-sweep curve, fault-marked timeline |
| 6. Test cases | `07_TEST_PLAN.md`: golden, edge, invalid, property-based invariants, UI smoke |
| 7. Error handling | `ValidationError` with field names, UI error banners, CLI exit codes |
| 8. GitHub repository | Task-per-commit history, README, CI-ready `make check` |
| 9. Documentation and screenshots | This `docs/` folder, report skeleton, screenshot checklist in doc 08 |
| 10. Live demonstration | 5-minute demo script in doc 08 |

## 5. Non-goals

- Not a real kernel or a real process manager; everything is a **simulation** on user-supplied data.
- No user accounts, database, network calls or cloud deployment.
- No preemptive priority, SRTF, multilevel queues, aging, Clock, LFU in the base scope (they are **stretch** items, designed so they can be added live in the viva; see PRD section 5).
- No real memory hardware modelling (no TLB, multi-level page tables). Mentioned as limitations in the report.

## 6. Constraints

- Language: Python 3.10 or newer.
- Runs offline on Windows, macOS and Linux.
- Core library: standard library only.
- UI: Streamlit + Plotly (single command to run).
- All behaviour deterministic: same input gives the same output, always.
- Time and sizes are **integers** (abstract time units), never floats, to avoid rounding disputes.

## 7. Glossary

| Term | Meaning here |
|---|---|
| Arrival time (AT) | Time unit at which the process enters the ready queue |
| Burst time (BT) | Total CPU time units the process needs |
| Priority | Integer; **lower number means higher priority** |
| Completion time (CT) | Time unit at which the process finishes |
| Turnaround time (TAT) | CT − AT |
| Waiting time (WT) | TAT − BT |
| Response time (RT) | First time on CPU − AT |
| Quantum (q) | Time slice for Round Robin |
| Context switch | CPU moves from one process to a different process |
| Reference string | Ordered list of page numbers a process accesses |
| Frame | A slot in physical memory that holds one page |
| Page fault | Referenced page is not in any frame |
| Hit ratio | hits ÷ references |
| Global allocation | All processes share one frame pool; a victim may belong to any process |
| Local allocation | Frames are divided equally; a process only evicts its own pages |
| Thrashing | Fault ratio so high (threshold 50 percent in this tool) that most time goes to paging |
| Belady's anomaly | FIFO can fault **more** with **more** frames |
