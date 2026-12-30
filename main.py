import threading
import webbrowser

from server import app, getPayload

HOST = "127.0.0.1"
PORT = 8000  # not 5000: macOS uses that for AirPlay


def main():
    url = f"http://{HOST}:{PORT}"
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    # Fetch, solve and save today's puzzles right away, so the analysis has them
    # even on days you never open the Solver page.
    threading.Thread(target=getPayload, daemon=True).start()
    print(f"Sudoku running at {url}  (Ctrl+C to stop)")
    app.run(host=HOST, port=PORT)


if __name__ == "__main__":
    main()
