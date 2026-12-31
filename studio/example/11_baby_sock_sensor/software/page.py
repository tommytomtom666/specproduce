"""Texts and the phone page.

The HTML itself never contains a reading: it says "No connection" until the script has received fresh data.
So a page without working script, or one from a cache, cannot reassure anyone.
"""
from html import escape

import settings

LIMITS = ("Comfort indicator, only for use while an adult is nearby. Not a medical device and not a baby monitor. "
          "It does not prevent SIDS (sudden infant death). Always check the chest or the back of the neck. "
          "False alarms, missed events and false reassurance are possible.")

FEEL = "Please feel the chest or the back of the neck."

STATES = {   # name: (title, message, look)
    "no_connection": ("No connection", "There is no current reading. Check on the baby directly, then look at "
                      "the pod, its battery and the station.", "alert"),
    "charging": ("Charging / not measuring", "Charge the pod only outside the sock. "
                 "There are no foot readings now.", "grey"),
    "sensor_fault": ("Sensor fault", "", "alert"),
    "not_confirmed": ("Fitting not confirmed", "Put the pod into the pocket, look at the fit and press "
                      "\"Pod is fitted\". Until then there are no notices.", "alert"),
    "off_foot": ("Off foot", "The session has ended. There are no notices. After fitting press "
                 "\"Pod is fitted\".", "grey"),
    "contact_uncertain": ("Contact uncertain", "The temperature jumped, fell or was unsteady. The pod may have come "
                          "off. Check on the baby and the fit of the pod, then press \"Pod is fitted\". Until then there are no notices.", "alert"),
    "warming_up": ("Warming up", "The pod is still adapting to the foot. There are no notices yet.", "grey"),
    "on_foot": ("Measuring on the foot", "This reading only describes the foot. " + FEEL, "plain"),
    "cool": ("Cool foot: please check", "The foot has been reading cool for some time. " + FEEL +
             " A cool foot is common and does not show how warm the baby is.", "cool"),
    "warm": ("Warm foot: please check", "The foot has been reading warm for some time. Please check on the baby "
             "for overheating now. " + FEEL + " Look at clothing, bedding and room temperature. "
             "The reading alone does not show how warm the baby is.", "warm"),
}

FAULTS = {
    "communication": "A temperature sensor does not answer.",
    "range": "A temperature sensor delivers impossible values.",
    "uncalibrated": "The pod has no valid calibration.",
    "usb_unknown": "The pod cannot tell whether it is charging.",
}

PUSHED = ("cool", "warm", "no_connection", "sensor_fault", "contact_uncertain", "not_confirmed")
TREND_SPAN_S = 3 * 3600


def kind_of(state):
    return state["notice"] or state["name"]


def text_of(state):
    kind = kind_of(state)
    if kind == "sensor_fault":
        return FAULTS[state["fault"]] + " There are no notices until it works again. Check on the baby directly."
    return STATES[kind][1]


def push_message(state):
    """(kind, text) or (None, None). Only state and temperature, no name."""
    kind = kind_of(state)
    waiting = state["session"] in ("active", "contact_uncertain")
    if kind not in PUSHED or (kind in ("no_connection", "sensor_fault") and not waiting):
        return None, None
    text = STATES[kind][0] + ". "
    if kind in ("cool", "warm"):
        text += "Foot estimate {:.1f} °C. ".format(state["temperature"])
    return kind, text + text_of(state)


def trend(history, now):
    """(SVG path in a field of 300 x 100, lowest label, highest label, text)"""
    points = [p for p in history if p is None or now - p[0] <= TREND_SPAN_S]
    values = [p[1] for p in points if p]
    if not values:
        return "", "", "", "Trend: no readings yet"
    middle, half = (max(values) + min(values)) / 2, max(1.0, (max(values) - min(values)) / 2)
    path, pen = [], "M"
    for p in points:
        if p is None:
            pen = "M"
            continue
        x = 300 - 300 * (now - p[0]) / TREND_SPAN_S
        y = 50 - 45 * (p[1] - middle) / half
        path.append("{}{:.1f} {:.1f}".format(pen, x, y))
        if pen == "M":
            path.append("h0.1")     # makes a single point visible
        pen = "L"
    text = "Trend: still collecting"
    run = []
    for p in reversed(points):
        if p is None:
            break
        run.append(p)
    for p in run:
        if run[0][0] - p[0] >= 600:
            change = run[0][1] - p[1]
            word = "steady" if abs(change) < 0.3 else "rising" if change > 0 else "falling"
            text = "Trend: {}, {:+.1f} °C in {:.0f} min".format(word, change, (run[0][0] - p[0]) / 60)
            break
    return "".join(path), "{:.1f} °C".format(middle - half), "{:.1f} °C".format(middle + half), text


def view(state, history, now, update, notes):
    """The data for the phone. fresh_ms: after that the phone itself says no connection."""
    kind = kind_of(state)
    shown = state["name"] in ("on_foot", "warming_up")
    reading = "" if state["temperature"] is None else "{:.1f} °C".format(state["temperature"])
    details = []
    if state["name"] == "on_foot":
        if state["band"] and not state["notice"]:
            details.append("Outside the set range for {:.0f} min.".format(state["in_band_s"] // 60))
        details.append("Largest calibration error {:.2f} °C.".format(state["error_c"]))
    if reading and not shown:
        details.append("Last reading {}, no longer valid.".format(reading))
    if shown and state["age_s"] >= 30:
        details.append("Attention: this reading is old.")
    path, low, high, text = trend(history, now)
    raw = ["{} {:.2f} °C".format(name, state[name]) for name in ("inner", "outer") if state[name] is not None]
    return {"update": update, "title": STATES[kind][0], "look": STATES[kind][2], "message": text_of(state),
            "value": reading if shown else "–", "detail": " ".join(details), "trend_text": text,
            "trend_path": path, "trend_low": low, "trend_high": high,
            "age_s": None if state["age_s"] is None else int(state["age_s"]),
            "fresh_ms": None if state["fresh_s"] is None else int(state["fresh_s"] * 1000),
            "notes": " ".join(notes), "raw": ", ".join(raw),
            "pod": "" if state["pod_id"] is None else "{:04x}".format(state["pod_id"])}


SCRIPT = """
"use strict";
var LIMIT = 30000;
var state = null;
var last = 0;
var asked = 0;
var accepted = 0;

function el(id) { return document.getElementById(id); }
function put(id, text) { el(id).textContent = text; }
function age(seconds) {
  return seconds < 60 ? seconds + " s" : Math.floor(seconds / 60) + " min " + seconds % 60 + " s";
}
function dead(gone) {
  document.body.className = "alert";
  put("title", "No connection");
  put("value", "–");
  put("message", "There is no current reading. Check on the baby directly, then look at the station and the Wi-Fi.");
  put("detail", "");
  put("age", state === null || gone < 0 ? "Age of the data unknown"
    : "Last answer of the station " + age(Math.floor(gone / 1000)) + " ago");
  put("trend_text", "");
  put("notes", "");
  el("trend").setAttribute("d", "");
}
function check() {
  var gone = Date.now() - last;
  if (state === null || gone < 0 || gone >= LIMIT || (state.fresh_ms !== null && gone >= state.fresh_ms)) {
    dead(gone);
    return;
  }
  document.body.className = state.look;
  put("title", state.title);
  put("value", state.value);
  put("message", state.message);
  put("detail", state.detail);
  put("age", state.age_s === null ? "No reading yet" : "Last reading " + age(state.age_s + Math.floor(gone / 1000)) + " ago");
  put("trend_text", state.trend_text);
  put("trend_low", state.trend_low);
  put("trend_high", state.trend_high);
  put("notes", state.notes);
  put("raw", state.raw);
  put("pod", state.pod);
  el("trend").setAttribute("d", state.trend_path);
}
function poll() {
  asked = asked + 1;
  var mine = asked;
  var sent = Date.now();
  var x = new XMLHttpRequest();
  x.open("GET", "/state");
  x.timeout = 8000;
  x.onload = function () {
    if (x.status === 401) { location.href = "/"; return; }
    if (x.status !== 200 || mine < accepted) { return; }
    var answer = JSON.parse(x.responseText);
    if (state !== null && answer.update === state.update) { return; }
    accepted = mine;
    state = answer;
    last = sent;
    check();
  };
  x.send();
}
function wake() { check(); poll(); }
setInterval(check, 1000);
setInterval(poll, 5000);
document.addEventListener("visibilitychange", wake);
window.addEventListener("pageshow", wake);
wake();
"""

STYLE = """
body{font:17px -apple-system,sans-serif;margin:0;padding:16px;max-width:560px;color:#1c2529;background:#f4f6f7}
#card{background:#fff;border-radius:14px;padding:16px;border-left:10px solid #7b8a91}
.alert #card{border-color:#b3261e}.cool #card{border-color:#1b6fae}.warm #card{border-color:#c25e00}
h1{font-size:24px;margin:0 0 4px}#value{font-size:52px;font-weight:600}
svg{width:100%;height:110px;margin-top:10px}#trend{fill:none;stroke:#356d75;stroke-width:3;stroke-linecap:round}
.small{font-size:14px;color:#4a565c}.limits{border:1px solid #7b8a91;border-radius:10px;padding:10px;margin:14px 0}
button{font-size:17px;padding:12px 16px;margin:4px 0;border:0;border-radius:10px;background:#315b50;color:#fff}
form{margin:0;display:inline}label{display:block;margin:10px 0}input{font-size:17px;padding:8px;width:7em}
input[type=password]{width:90%}
"""

HEAD = ("<!doctype html><html lang=en><head><meta charset=utf-8><title>Sock pod</title>"
        "<meta name=viewport content='width=device-width,initial-scale=1'><style>" + STYLE + "</style></head>")

LABELS = {
    "warmup_min": "Warm-up", "contact_step_c": "Temperature jump that makes contact uncertain",
    "cool_threshold_c": "Cool foot below", "warm_threshold_c": "Warm foot above",
    "message_delay_min": "Notice after", "stale_after_s": "No connection after",
    "push_enabled": "Push messages (0 off, 1 on)",
}


def main_page(values):
    fields = []
    for name in settings.STATION_SETTINGS:
        _, low, high, unit = settings.spec.SETTINGS[name]
        fields.append("<label>{} <input name={} type=number step={} min={:g} max={:g} value='{:g}'> {}</label>".format(
            escape(LABELS[name]), name, 1 if name == "push_enabled" else 0.1, low, high, values[name], escape(unit)))
    return (HEAD + "<body class=alert><div id=card><h1 id=title>No connection</h1><div id=value>–</div>"
            "<p id=message>There is no current reading. Waiting for the station.</p>"
            "<p id=age>Age of the data unknown</p><p id=detail class=small></p>"
            "<svg viewBox='0 0 300 100' preserveAspectRatio=none role=img aria-label='Temperature, last 3 hours'>"
            "<path id=trend d='' vector-effect=non-scaling-stroke /></svg>"
            "<p class=small>Last 3 hours, <span id=trend_low></span> to <span id=trend_high></span><br>"
            "<b id=trend_text></b></p><p id=notes class=small></p></div>"
            "<p class=limits id=limits>" + escape(LIMITS) + "</p>"
            "<form method=post action=/session><button name=action value=start>Pod is fitted</button> "
            "<button name=action value=end>Pod taken off</button></form>"
            "<details><summary>Settings</summary><p class=small>Comfort values, not medical limits.</p>"
            "<form method=post action=/settings>" + "".join(fields) + "<button>Save</button></form></details>"
            "<details><summary>Technical data</summary><p class=small>Pod <span id=pod></span><br>"
            "Raw values: <span id=raw></span></p></details>"
            "<noscript><p>This page needs JavaScript. Without it there are no readings.</p></noscript>"
            "<script src=/app.js></script></body></html>")


def login_page(text=""):
    return (HEAD + "<body><h1>Sock pod</h1><p>" + escape(text) + "</p><form method=post action=/login>"
            "<label>Password <input type=password name=password autocomplete=current-password></label>"
            "<button>Log in</button></form><p class=limits>" + escape(LIMITS) + "</p></body></html>")


def message_page(text):
    return (HEAD + "<body><h1>Not done</h1><p>" + escape(text) + "</p><p><a href=/>Back</a></p>"
            "<p class=limits>" + escape(LIMITS) + "</p></body></html>")
