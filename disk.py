from flask import Flask, request, jsonify
import matplotlib
matplotlib.use("Agg")  # for servers / no-GUI environments
import matplotlib.pyplot as plt
import os

app = Flask(__name__)

# =========================
# Frontend (HTML + JS)
# =========================
HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Advanced Disk Scheduling Simulator</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            background-color: #0b1622;
            color: #f4f4f4;
            text-align: center;
            padding: 20px;
        }
        .container {
            background: #101c2b;
            padding: 20px;
            max-width: 520px;
            margin: auto;
            box-shadow: 0px 0px 15px rgba(0, 0, 0, 0.6);
            border-radius: 12px;
            border: 1px solid #1f3047;
        }
        h1 {
            color: #ffffff;
            margin-bottom: 10px;
        }
        label {
            font-weight: bold;
            display: block;
            text-align: left;
            margin-top: 10px;
        }
        input, select {
            width: 100%;
            padding: 8px;
            margin: 6px 0 10px 0;
            border-radius: 5px;
            border: 1px solid #2c3e50;
            box-sizing: border-box;
        }
        button {
            background: #007bff;
            color: white;
            padding: 10px;
            border: none;
            width: 100%;
            cursor: pointer;
            border-radius: 5px;
            font-size: 16px;
            margin-top: 10px;
        }
        button:hover {
            background: #0056b3;
        }
        .result {
            margin-top: 20px;
            padding: 12px;
            background: #12253a;
            border-radius: 5px;
            text-align: left;
            font-size: 14px;
            line-height: 1.5;
        }
        img {
            margin-top: 20px;
            width: 100%;
            max-width: 500px;
            border-radius: 5px;
            border: 1px solid #1f3047;
        }
    </style>
    <script>
        function runScheduler() {
            const requests = document.getElementById("requests").value;
            const head = document.getElementById("head").value;
            const algo = document.getElementById("algorithm").value;

            if (!requests.trim()) {
                alert("Please enter disk requests.");
                return;
            }
            if (head === "") {
                alert("Please enter initial head position.");
                return;
            }

            fetch("/schedule", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    requests: requests,
                    head: head,
                    algorithm: algo
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.error) {
                    alert(data.error);
                    return;
                }
                document.getElementById("result").innerHTML =
                    "<strong>Selected Algorithm:</strong> " + algo +
                    "<br><strong>Seek Sequence:</strong> " + data.seek_sequence.join(" → ") +
                    "<br><strong>Total Seek Time:</strong> " + data.seek_time +
                    "<br><strong>Average Seek Time:</strong> " + data.avg_seek_time.toFixed(2) +
                    "<br><strong>System Throughput:</strong> " + data.throughput.toFixed(4) +
                    " requests/unit time";

                document.getElementById("result").style.display = "block";
                document.getElementById("seekGraph").src = "/static/seek_sequence.png?ts=" + new Date().getTime();
                document.getElementById("seekGraph").style.display = "block";
            })
            .catch(err => {
                console.error(err);
                alert("Error running scheduler. Check console for details.");
            });
        }
    </script>
</head>
<body>
    <div class="container">
        <h1>Advanced Disk Scheduling Simulator</h1>

        <label>Enter Disk Requests (comma-separated):</label>
        <input type="text" id="requests" value="98,183,37,122">

        <label>Enter Initial Head Position:</label>
        <input type="number" id="head" value="53">

        <label>Select Algorithm:</label>
        <select id="algorithm">
            <option value="FCFS">FCFS</option>
            <option value="SSTF">SSTF</option>
            <option value="SCAN">SCAN</option>
            <option value="C-SCAN">C-SCAN</option>
        </select>

        <button onclick="runScheduler()">Run Scheduler</button>

        <div id="result" class="result" style="display: none;"></div>
        <img id="seekGraph" style="display: none;" />
    </div>
</body>
</html>
"""

# =========================
# Helper Functions
# =========================

def calculate_metrics(seek_sequence, seek_time):
    """Calculate average seek time and throughput."""
    num_requests = len(seek_sequence) - 1  # excluding initial head
    avg_seek_time = seek_time / num_requests if num_requests > 0 else 0
    throughput = num_requests / seek_time if seek_time > 0 else 0
    return avg_seek_time, throughput


def generate_graph(seek_sequence):
    """Plot and save the seek sequence graph."""
    plt.figure(figsize=(8, 5))
    plt.plot(seek_sequence, range(len(seek_sequence)),
             marker='o', linestyle='-')
    plt.xlabel("Cylinder Number")
    plt.ylabel("Step")
    plt.title("Disk Seek Sequence Visualization")
    plt.grid(True)

    if not os.path.exists("static"):
        os.makedirs("static")

    plt.savefig("static/seek_sequence.png", bbox_inches="tight")
    plt.close()


# =========================
# Disk Scheduling Algorithms
# =========================

def fcfs(requests, head):
    """First Come First Serve."""
    seek_sequence = [head] + requests
    seek_time = sum(abs(seek_sequence[i] - seek_sequence[i + 1])
                    for i in range(len(seek_sequence) - 1))
    return seek_sequence, seek_time


def sstf(requests, head):
    """Shortest Seek Time First."""
    pending = requests[:]
    seek_sequence = [head]
    current = head
    total_seek_time = 0

    while pending:
        # choose request with min distance from current
        next_req = min(pending, key=lambda x: abs(x - current))
        total_seek_time += abs(current - next_req)
        current = next_req
        seek_sequence.append(current)
        pending.remove(next_req)

    return seek_sequence, total_seek_time


def scan(requests, head, max_cylinder=199):
    """
    SCAN (Elevator) algorithm.
    Assumes movement towards higher cylinders first, then reverses.
    """
    left = [r for r in requests if r < head]
    right = [r for r in requests if r >= head]

    left.sort(reverse=True)   # will go down later
    right.sort()              # go up first

    # Head, then move right, then move left
    seek_sequence = [head] + right + left
    seek_time = sum(abs(seek_sequence[i] - seek_sequence[i + 1])
                    for i in range(len(seek_sequence) - 1))
    return seek_sequence, seek_time


def c_scan(requests, head, max_cylinder=199):
    """
    Circular SCAN.
    Goes in one direction (up), then jumps to start and continues.
    """
    left = [r for r in requests if r < head]
    right = [r for r in requests if r >= head]

    left.sort()
    right.sort()

    # Head, move right, jump to lowest, then move right again
    seek_sequence = [head] + right + left
    seek_time = sum(abs(seek_sequence[i] - seek_sequence[i + 1])
                    for i in range(len(seek_sequence) - 1))
    return seek_sequence, seek_time


# =========================
# Routes
# =========================

@app.route("/")
def index():
    return HTML_PAGE


@app.route("/schedule", methods=["POST"])
def schedule():
    data = request.get_json(force=True)

    try:
        requests_str = data.get("requests", "")
        head_str = data.get("head", "0")
        algorithm = data.get("algorithm", "FCFS")

        # parse requests
        requests_list = [int(x.strip()) for x in requests_str.split(",") if x.strip() != ""]
        head = int(head_str)
    except Exception:
        return jsonify({"error": "Invalid input format. Please check your values."}), 400

    if not requests_list:
        return jsonify({"error": "No disk requests provided."}), 400

    # choose algorithm
    if algorithm == "FCFS":
        seek_sequence, seek_time = fcfs(requests_list, head)
    elif algorithm == "SSTF":
        seek_sequence, seek_time = sstf(requests_list, head)
    elif algorithm == "SCAN":
        seek_sequence, seek_time = scan(requests_list, head)
    elif algorithm == "C-SCAN":
        seek_sequence, seek_time = c_scan(requests_list, head)
    else:
        return jsonify({"error": "Invalid algorithm selected!"}), 400

    avg_seek_time, throughput = calculate_metrics(seek_sequence, seek_time)

    # generate graph
    generate_graph(seek_sequence)

    return jsonify({
        "seek_sequence": seek_sequence,
        "seek_time": seek_time,
        "avg_seek_time": avg_seek_time,
        "throughput": throughput
    })


if __name__ == "__main__":
    # debug=True for development; change to False in production
    app.run(debug=True)
