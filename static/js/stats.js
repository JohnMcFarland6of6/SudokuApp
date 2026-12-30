// Draws "where does this day fall among all my days" on the Stats page.
(function () {
  const canvas = document.getElementById("distChart");
  if (!canvas) return;   // not on this page

  const note = document.getElementById("chartNote");
  const box = canvas.parentElement;

  function showNote(message) {
    box.hidden = true;
    note.textContent = message;
    note.hidden = false;
  }

  if (typeof Chart === "undefined") {
    showNote("The chart couldn't load. Check your internet connection and refresh.");
    return;
  }

  fetch("/api/distribution/" + canvas.dataset.day)
    .then(function (res) {
      if (!res.ok) {
        // Use the server's message if it sent JSON, otherwise the status code
        return res.json()
          .catch(function () { return {}; })
          .then(function (body) {
            throw new Error(body.error || "Server returned " + res.status);
          });
      }
      return res.json();
    })
    .then(function (data) {
      // Part of the curve left of this day's dot = days you beat
      const beaten = data.curve.filter(function (p) { return p.x <= data.today.x; });
      beaten.push({ x: data.today.x, y: data.today.y });

      new Chart(canvas, {
        type: "line",
        data: {
          datasets: [
            {
              label: "All days",
              data: data.curve,
              borderColor: "#979797",
              backgroundColor: "rgba(151, 151, 151, 0.25)",
              fill: true,
              pointRadius: 0,
              tension: 0.3
            },
            {
              label: "Days you beat",
              data: beaten,
              borderColor: "transparent",
              backgroundColor: "rgba(249, 156, 48, 0.6)",
              fill: true,
              pointRadius: 0,
              tension: 0.3
            },
            {
              label: "This day",
              data: [data.today],
              type: "scatter",
              backgroundColor: "#111",
              borderColor: "#ffffff",
              borderWidth: 2,
              pointRadius: 8
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            x: {
              type: "linear",
              title: { display: true, text: "Performance (higher is better)" },
              ticks: { display: false },
              grid: { display: false }
            },
            y: { display: false }
          },
          plugins: {
            legend: { display: false },
            tooltip: { enabled: false }
          }
        }
      });
    })
    .catch(function (err) {
      console.error(err);
      showNote(err.message);
    });
})();
