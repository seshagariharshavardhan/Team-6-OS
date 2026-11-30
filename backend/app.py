from flask import Flask, jsonify, request
from flask_cors import CORS
import psutil
from process_manager import (list_processes, create_process, stop_owned,
                             renice_owned_or_permitted, process_detail,
                             process_history, activities, log, owned_processes)
from scheduler import schedule

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": ["http://127.0.0.1:5173", "http://localhost:5173"]}})

@app.errorhandler(Exception)
def handle_error(exc):
    from werkzeug.exceptions import HTTPException
    if isinstance(exc, HTTPException):
        return jsonify(error=exc.description), exc.code
    if isinstance(exc, PermissionError):
        return jsonify(error=f"Permission denied: {exc}. Run as your normal user; Linux may require elevated privileges for negative nice values or other users' processes."), 403
    if isinstance(exc, ValueError):
        return jsonify(error=str(exc)), 400
    if isinstance(exc, psutil.NoSuchProcess):
        return jsonify(error="The process has already exited."), 404
    if isinstance(exc, psutil.AccessDenied):
        return jsonify(error="Linux denied access to this process. Try a process owned by your account."), 403
    app.logger.exception("API error")
    return jsonify(error="Unexpected backend error. Check the terminal running Flask."), 500

@app.get("/api/health")
def health():
    return jsonify(status="ok")

@app.get("/api/processes")
def processes():
    rows = list_processes()
    status = request.args.get("status")
    if status and status != "all":
        rows = [p for p in rows if p["status"] == status]
    q = request.args.get("q", "").lower()
    if q:
        rows = [p for p in rows if q in p["name"].lower() or q in str(p["pid"])]
    return jsonify(processes=rows, count=len(rows))

@app.get("/api/processes/<int:pid>")
def detail(pid):
    return jsonify(process=process_detail(pid))

@app.get("/api/processes/<int:pid>/history")
def history(pid):
    return jsonify(sample=process_history(pid))

@app.post("/api/processes/create")
def create():
    data = request.get_json(force=True)
    result = create_process(data.get("name", ""), data.get("program", "sleep"),
                            data.get("duration", 60), data.get("nice", 0))
    return jsonify(result), 201

@app.post("/api/processes/<int:pid>/renice")
def renice(pid):
    data = request.get_json(force=True)
    if "nice" not in data: raise ValueError("Provide a nice value.")
    return jsonify(renice_owned_or_permitted(pid, data["nice"]))

@app.post("/api/processes/<int:pid>/stop")
def stop(pid):
    data = request.get_json(silent=True) or {}
    return jsonify(stop_owned(pid, bool(data.get("terminate", False))))

@app.get("/api/dashboard")
def dashboard():
    rows = list_processes()
    running = sum(1 for p in rows if p["status"] == psutil.STATUS_RUNNING)
    stopped = sum(1 for p in rows if p["status"] in (psutil.STATUS_STOPPED, psutil.STATUS_TRACING_STOP))
    cpu = psutil.cpu_percent(interval=None)
    vm = psutil.virtual_memory()
    owned = sum(1 for p in rows if p["owned"])
    high = sorted(rows, key=lambda p:p["nice"])[:5]
    return jsonify(total=len(rows), running=running, stopped=stopped,
                   app_owned=owned, average_cpu=cpu, memory_percent=vm.percent,
                   memory_used_mb=round(vm.used/1048576,1), highest_preference=high,
                   recent_activity=activities()[:8])

@app.get("/api/activity")
def activity():
    return jsonify(activities=activities())

@app.get("/api/system")
def system():
    vm=psutil.virtual_memory()
    return jsonify(host=__import__("platform").node(), platform=__import__("platform").platform(),
                   cpu_count=psutil.cpu_count(), memory_total_mb=round(vm.total/1048576),
                   memory_percent=vm.percent, boot_time=psutil.boot_time())

@app.post("/api/schedule")
def run_schedule():
    data=request.get_json(force=True)
    return jsonify(schedule(data.get("jobs", []), data.get("algorithm", "FCFS"), data.get("quantum", 2)))

if __name__ == "__main__":
    # Bind to loopback only; do not run this service as root.
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
