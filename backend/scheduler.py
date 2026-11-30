def schedule(jobs, algorithm, quantum=2):
    """Educational scheduling simulator. Not the Linux kernel scheduler."""
    normalized = []
    for item in jobs:
        pid = str(item["pid"])
        arrival, burst, priority = int(item["arrival"]), int(item["burst"]), int(item["priority"])
        if arrival < 0 or burst < 1:
            raise ValueError("Arrival must be >= 0 and burst must be >= 1.")
        normalized.append({"pid": pid, "arrival": arrival, "burst": burst, "priority": priority})
    jobs = normalized
    if not jobs:
        raise ValueError("Add at least one process.")
    if len(jobs) > 20:
        raise ValueError("Maximum 20 processes.")
    if algorithm not in {"FCFS", "SJF", "Priority", "Round Robin", "Preemptive Priority"}:
        raise ValueError("Unknown scheduling algorithm.")

    remaining = {j["pid"]: j["burst"] for j in jobs}
    first = {}
    completion = {}
    gantt = []
    t = 0
    ready_order = {j["pid"]: i for i, j in enumerate(jobs)}
    by_id = {j["pid"]: j for j in jobs}

    def add_segment(pid, start, end):
        if end <= start: return
        if gantt and gantt[-1]["pid"] == pid and gantt[-1]["end"] == start:
            gantt[-1]["end"] = end
        else:
            gantt.append({"pid": pid, "start": start, "end": end})

    if algorithm in {"FCFS", "SJF", "Priority"}:
        pending = set(remaining)
        while pending:
            available = [by_id[p] for p in pending if by_id[p]["arrival"] <= t]
            if not available:
                t = min(by_id[p]["arrival"] for p in pending)
                available = [by_id[p] for p in pending if by_id[p]["arrival"] <= t]
            if algorithm == "FCFS": chosen = min(available, key=lambda j:(j["arrival"], ready_order[j["pid"]]))
            elif algorithm == "SJF": chosen = min(available, key=lambda j:(j["burst"], j["arrival"], ready_order[j["pid"]]))
            else: chosen = min(available, key=lambda j:(j["priority"], j["arrival"], ready_order[j["pid"]]))
            p = chosen["pid"]; first.setdefault(p, t)
            start=t; t += remaining[p]; add_segment(p,start,t); completion[p]=t; pending.remove(p)
    else:
        q = max(1, min(int(quantum), 100))
        while len(completion) < len(jobs):
            ready = [j for j in jobs if j["arrival"] <= t and remaining[j["pid"]] > 0]
            if not ready:
                t = min(j["arrival"] for j in jobs if remaining[j["pid"]] > 0)
                ready = [j for j in jobs if j["arrival"] <= t and remaining[j["pid"]] > 0]
            if algorithm == "Round Robin":
                chosen = min(ready, key=lambda j:(j["arrival"], ready_order[j["pid"]]))
                run = min(q, remaining[chosen["pid"]])
            else:
                chosen = min(ready, key=lambda j:(j["priority"], j["arrival"], ready_order[j["pid"]]))
                next_arrivals = [j["arrival"] for j in jobs if j["arrival"] > t and remaining[j["pid"]] > 0]
                run = min(remaining[chosen["pid"]], max(1, min(next_arrivals)-t) if next_arrivals else remaining[chosen["pid"]])
            p=chosen["pid"]; first.setdefault(p,t); start=t; t+=run
            remaining[p]-=run; add_segment(p,start,t)
            if remaining[p] == 0: completion[p]=t

    metrics=[]
    for j in jobs:
        p=j["pid"]; ct=completion[p]; tat=ct-j["arrival"]; wt=tat-j["burst"]
        metrics.append({"pid":p,"completion":ct,"turnaround":tat,"waiting":wt,"response":first[p]-j["arrival"]})
    n=len(metrics)
    averages={k:round(sum(m[k] for m in metrics)/n,2) for k in ("turnaround","waiting","response")}
    return {"algorithm":algorithm,"metrics":metrics,"gantt":gantt,"averages":averages}
