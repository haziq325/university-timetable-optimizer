# Greedy and CP-SAT benchmark

Measured on Windows with Python 3.13.12 and OR-Tools 9.15.6755. Runtimes are
the median of three runs and include model construction and search. The
CP-SAT search used one worker and a five-second time limit. Smaller runtime
differences will vary with the machine and its workload.

| Meetings | Algorithm | Status | Median runtime (ms) | Unassigned | Hard conflicts | Early starts |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 10 | Greedy first-fit | Valid | 0.077 | 0 | 0 | 6 |
| 10 | CP-SAT | Optimal | 38.953 | 0 | 0 | 0 |
| 30 | Greedy first-fit | Valid | 0.341 | 0 | 0 | 9 |
| 30 | CP-SAT | Optimal | 170.981 | 0 | 0 | 0 |
| 60 | Greedy first-fit | Valid | 0.373 | 0 | 0 | 16 |
| 60 | CP-SAT | Optimal | 431.167 | 0 | 0 | 0 |

Both methods assigned every meeting. CP-SAT used more time and eliminated
all starts before 10:00 on these three datasets.

Reproduce the inputs and measurements from the repository root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m tester.benchmark --repeats 3
```
