# Real-Time Process Priority Management System — Kali Linux

A local web application that reads **real Linux processes** through `psutil`, launches bounded demonstration workers through Python `subprocess`, and manages process nice values with the permissions enforced by the Linux kernel.

> The live process table is not simulated. The scheduling simulator is intentionally separate and is educational only.

## 1. Architecture

```text
process-priority-management/
├── backend/
│   ├── app.py                 # Flask REST API
│   ├── process_manager.py     # psutil + safe subprocess process control
│   ├── scheduler.py           # FCFS, SJF, Priority, RR, preemptive priority
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── api.js
│       └── style.css
├── run-kali.sh
├── .gitignore
└── README.md
```

### Technology

- Frontend: React, Vite, JavaScript, CSS, Recharts, Lucide icons
- Backend: Python 3, Flask, Flask-CORS, psutil, subprocess
- OS: Kali Linux
- API: REST on loopback (`127.0.0.1`)
- Refresh: live processes about every 1.5 seconds; dashboard and activity about every 2 seconds

## 2. Requirements

On Kali Linux, install Python, venv support, Node.js and npm:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip nodejs npm
```

Check:

```bash
python3 --version
node --version
npm --version
```

## 3. Run the application

Extract the ZIP, open a terminal in the `process-priority-management` folder, then:

```bash
chmod +x run-kali.sh
./run-kali.sh
```

Open **http://127.0.0.1:5173** in your browser. The script creates a Python virtual environment, installs backend and frontend dependencies, and starts both servers. Press `Ctrl+C` in that terminal to stop them.

### Run servers separately

Terminal 1 — backend:

```bash
cd process-priority-management/backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Terminal 2 — frontend:

```bash
cd process-priority-management/frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173.

## 4. Features

- **Dashboard:** real process counts, app-owned process count, CPU and memory, highest-preference processes, recent application activity, live utilization chart.
- **Live Running Processes:** actual PID, name, user, CPU, RSS memory, status, nice value, priority interpretation and creation time. Search, status filter, sorting and periodic refresh.
- **Create Process:** safe allowlist of sleep, CPU worker, background worker and memory worker. Uses Python `subprocess.Popen` with an argument list and `shell=False`. After creation, the page shows the actual PID, requested and applied nice values, priority interpretation, live status, CPU and memory usage. The process monitor refreshes every 1.5 seconds and provides Monitor now, Apply Renice and Kill process controls. Kill is confirmed and restricted to the process created by this app.
- **Renice:** reads and requests the real Linux nice value. Kernel permissions decide whether a request is allowed. The API returns the actual value or an error.
- **Process actions:** stop (SIGSTOP) and terminate only processes tracked as created by this application. Confirmation is required in the UI.
- **Priority Monitor:** groups processes by negative, zero and positive nice values.
- **Scheduling Simulator:** FCFS, non-preemptive SJF, non-preemptive Priority, Round Robin and preemptive Priority, with Gantt segments and completion, turnaround, waiting and response metrics.
- **Activity Log:** records application process creation, priority changes, stop/terminate requests and completion observations.

## 5. Linux nice value and priority

Nice values range from **-20 to +19**:
- `-20`: highest scheduling preference (lowest nice value)
- `0`: default
- `+19`: lowest scheduling preference

Nice is a scheduling input/hint, not a direct CPU percentage, a fixed execution order, or a guarantee of CPU time. Linux scheduler policy and system load also matter. Linux commonly permits an unprivileged process to make its own nice value less favorable (increase the numeric nice value). Lowering the numeric value (for example 0 to -5) normally requires `CAP_SYS_NICE` or suitable privilege. This app deliberately does not run Flask as root. Permission errors are shown instead of claiming success.

## 6. Important formulas used in the project

This project contains two different ideas that should not be confused:

1. **Real Linux process priority:** the application reads and changes the process `nice` value through `psutil`. The Linux kernel decides how that value affects scheduling.
2. **Scheduling Simulator:** the simulator uses the formulas below to calculate classroom scheduling metrics. It is an educational calculation and does not change the Linux kernel scheduler.

### 6.1 Linux nice value and priority

Linux nice value range:

\[
-20 \leq nice \leq +19
\]

- A smaller nice value means a higher scheduling preference.
- `nice = -20` means the highest preference in the nice-value range.
- `nice = 0` is the normal/default value.
- `nice = +19` means the lowest scheduling preference in the nice-value range.

**Important:** There is no simple project formula that converts nice value into a guaranteed CPU percentage or a fixed execution priority. Do not calculate `priority = 20 - nice` and treat it as the actual Linux priority. Linux scheduling policy, kernel version, permissions and system load also affect scheduling. This application displays the actual nice value returned by the operating system.

### 6.2 CPU and memory measurements

The live process list uses measurements collected by `psutil`:

- **CPU usage (%)** is the CPU percentage reported by `psutil` between samples. It is a measured value, not a value calculated from nice.
- **Resident memory (bytes)** is the process RSS (resident set size), meaning physical memory currently resident for that process.
- **Memory (MiB)**, when converting RSS bytes for display:

\[
Memory\ (MiB) = \frac{RSS\ (bytes)}{1024 \times 1024}
\]

### 6.3 Scheduling simulator formulas

For each process/job, the simulator uses:

| Symbol | Meaning |
|---|---|
| AT | Arrival Time — time when the process enters the ready queue |
| BT | Burst Time — CPU time required by the process |
| CT | Completion Time — time when the process finishes |
| TAT | Turnaround Time |
| WT | Waiting Time |
| RT | Response Time — time from arrival until its first CPU execution |

**Turnaround Time**

\[
TAT = CT - AT
\]

**Waiting Time** (for the simulator's single CPU-burst model)

\[
WT = TAT - BT
\]

**Response Time**

\[
RT = First\ CPU\ Start\ Time - AT
\]

**Average Turnaround Time** for `n` processes

\[
Average\ TAT = \frac{\sum_{i=1}^{n} TAT_i}{n}
\]

**Average Waiting Time**

\[
Average\ WT = \frac{\sum_{i=1}^{n} WT_i}{n}
\]

**Average Response Time**

\[
Average\ RT = \frac{\sum_{i=1}^{n} RT_i}{n}
\]

### 6.4 How each scheduling algorithm selects a process

- **FCFS (First Come First Served):** select the arrived process with the earliest arrival time. If arrival times tie, retain input order. Run it until completion.
- **SJF (Shortest Job First):** among arrived processes, select the one with the smallest burst time. This implementation is non-preemptive.
- **Priority (non-preemptive):** among arrived processes, select the smallest numeric simulator priority first. A smaller simulator priority number means higher priority. Run it until completion.
- **Round Robin (RR):** execute each ready process for at most the time quantum `q`, then place unfinished work at the back of the ready queue. The simulator enforces `1 <= q <= 100`.
- **Preemptive Priority:** choose the ready process with the smallest numeric simulator priority. When a higher-priority process arrives, the current process can be interrupted and the higher-priority process is selected.

**Do not mix the two priority scales:** Linux nice values and the simulator's priority input are different. For Linux nice, `-20` is the highest preference. For the simulator, the smallest numeric priority entered is selected first. The simulator's priority field does not set a real process nice value.

### 6.5 Small scheduling example

Suppose a single process has:

- Arrival Time (AT) = 2
- Burst Time (BT) = 5
- First CPU Start Time = 2
- Completion Time (CT) = 7

Then:

\[
TAT = 7 - 2 = 5
\]

\[
WT = 5 - 5 = 0
\]

\[
RT = 2 - 2 = 0
\]

So the process has turnaround time 5, waiting time 0 and response time 0 time units.

## 7. API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | API health |
| GET | `/api/processes` | Actual OS process list; supports `q` and `status` |
| GET | `/api/processes/<pid>` | Process details |
| GET | `/api/processes/<pid>/history` | One process usage sample |
| POST | `/api/processes/create` | Start allowlisted demonstration worker |
| POST | `/api/processes/<pid>/renice` | Request nice value |
| POST | `/api/processes/<pid>/stop` | Stop app-owned process; JSON `{"terminate":true}` terminates |
| GET | `/api/dashboard` | Dashboard statistics |
| GET | `/api/activity` | Activity log |
| GET | `/api/system` | Basic system information |
| POST | `/api/schedule` | Educational scheduling calculation |

Example create request:

```bash
curl -X POST http://127.0.0.1:5000/api/processes/create \
  -H 'Content-Type: application/json' \
  -d '{"name":"My Sleep Demo","program":"sleep","duration":90,"nice":0}'
```

## 8. Safety model and limitations

- Flask binds to `127.0.0.1`, not all network interfaces.
- Run as your normal desktop user, **not root**.
- Process creation uses a fixed allowlist and `shell=False`; arbitrary shell commands are not accepted.
- Stop/terminate is restricted to PIDs launched and tracked by this backend. The backend also checks process start time to reduce PID-reuse risk.
- Other processes may be reniced only if the Linux kernel permits it.
- Negative nice values can be denied to an ordinary user. This is expected and surfaced as an API error.
- App ownership is held in backend memory. Restarting Flask clears the ownership registry; already launched child processes may continue until their duration ends, but this backend will no longer offer destructive actions on them.
- This project is intended for a local development/demo machine. Do not expose the Flask development server to a LAN or the public internet.
- CPU percentages are sampled by psutil and may initially show 0.0 until a subsequent sample.
- The process history endpoint returns a point sample; the UI charts dashboard-wide CPU and memory. Detailed per-process historical charting can be extended with persistent sampling storage.

## 9. Troubleshooting

### `externally-managed-environment`
Do not install Python packages globally. Use the included venv:

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### `ensurepip` / venv creation failure

```bash
sudo apt install python3-venv
```

### `npm: command not found`

```bash
sudo apt install nodejs npm
```

### Frontend says API unavailable
Confirm the Flask terminal is running and visit http://127.0.0.1:5000/api/health. It should return `{"status":"ok"}`.

### `Permission denied` during Renice
This is Linux permission enforcement, not a frontend issue. Try a process owned by your user and a non-negative nice value. Do not run the application as root just to bypass the restriction.

### Port already in use
Stop the older app instance or change the port consistently in `backend/app.py`, `frontend/src/api.js` and the Vite configuration if required.

## 10. Test checklist on Kali Linux

After starting both servers:

1. Open Dashboard and confirm process counts are populated from `psutil`.
2. Open Live Running Processes and verify PIDs against `ps -eo pid,comm,ni`.
3. Create a Sleep process for 60 seconds. Confirm the Create Process page displays its actual PID, requested/applied nice value, priority, status, CPU and memory. Use Monitor now, Apply Renice and Kill process to test the controls. Confirm the returned PID also appears in the live table and is marked `APP OWNED`.
4. Create the CPU worker and observe CPU usage change.
5. Renice an app-owned process to `+5`; verify the table reflects the actual value. A request to a negative value may correctly fail without the required Linux capability.
6. Stop an app-owned process and confirm its status changes; terminate a second demo and confirm it disappears.
7. Run each scheduling algorithm with sample jobs and compare the calculated metrics.
8. Stop the servers with Ctrl+C.

This source package is prepared for Kali Linux, but it has not been executed on your physical laptop from this chat. Complete the checklist on your machine to verify local kernel permissions and package compatibility.
