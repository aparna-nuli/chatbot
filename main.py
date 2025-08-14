# main.py
# Single-file FastAPI chatbot with simple NLP router + tiny web UI.

import re
import random
from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI(title="Simple API Router Chatbot (single-file)")

# -----------------------
# Service functions
# -----------------------
def getWeather(location: str) -> str:
    """Simulated deterministic weather per location/day."""
    # make deterministic: seed by location + date
    today = datetime.utcnow().strftime("%Y-%m-%d")
    seed = sum(ord(c) for c in (location or "unknown").lower() + today)
    rnd = random.Random(seed)
    temp = rnd.randint(15, 38)
    cond = rnd.choice(["Sunny", "Partly cloudy", "Overcast",
                       "Light rain", "Thunderstorms", "Haze", "Windy"])
    feels = temp + rnd.choice([-2, -1, 0, 1, 2])
    loc_title = (location or "your location").title()
    return f"Weather for {loc_title}: {cond}, {temp}°C (feels like {feels}°C). [Simulated]"

def getJoke() -> str:
    jokes = [
        "Why do programmers prefer dark mode? Because light attracts bugs!",
        "I told my computer I needed a break — it went to sleep.",
        "What's a programmer's favorite hangout? Foo bar.",
        "There are 10 kinds of people: those who understand binary and those who don't."
    ]
    return random.choice(jokes)

def addNumbers(num1: float, num2: float) -> float:
    return num1 + num2

# -----------------------
# NLP routing helpers
# -----------------------
WEATHER_KEYWORDS = {"weather", "temperature", "forecast", "climate"}
JOKE_KEYWORDS = {"joke", "funny", "laugh"}
ADD_KEYWORDS = {"add", "sum", "plus", "total", "addition", "compute", "calculate"}

def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())

def _classify_intent(text: str) -> str:
    t = _normalize(text)
    if any(k in t for k in WEATHER_KEYWORDS):
        return "get_weather"
    if any(k in t for k in JOKE_KEYWORDS):
        return "get_joke"
    if any(k in t for k in ADD_KEYWORDS) or "+" in t:
        return "add_numbers"
    return "unknown"

def _extract_city(text: str) -> str:
    # patterns like "in <city>", "for <city>", "weather <city>"
    patterns = [
        r"(?:in|for)\s+([a-zA-Z .-]{2,})",
        r"weather\s+(?:in\s+)?([a-zA-Z .-]{2,})",
        r"(?:temperature|forecast)\s+(?:in\s+)?([a-zA-Z .-]{2,})",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            return m.group(1).strip(" .-")
    # fallback: last word that looks like a name
    tokens = [t for t in re.split(r"[^a-zA-Z.-]+", text) if t]
    return tokens[-1] if tokens else "your location"

def _extract_numbers(text: str) -> List[float]:
    nums = re.findall(r"[-+]?\d*\.?\d+", text)
    return [float(n) for n in nums]

# -----------------------
# API models
# -----------------------
class ChatRequest(BaseModel):
    query: str

class ChatResponse(BaseModel):
    query: str
    intent: str
    parameters: Dict[str, Any]
    called_function: str
    result: str
    timestamp: str

# -----------------------
# API route: /chat
# -----------------------
@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(req: ChatRequest):
    q = req.query or ""
    intent = _classify_intent(q)
    params: Dict[str, Any] = {}
    called_function = "none"
    result = ""

    if intent == "get_weather":
        city = _extract_city(q)
        params["location"] = city
        called_function = "getWeather(location)"
        result = getWeather(city)

    elif intent == "get_joke":
        called_function = "getJoke()"
        result = getJoke()

    elif intent == "add_numbers":
        nums = _extract_numbers(q)
        if len(nums) >= 2:
            params["num1"] = nums[0]
            params["num2"] = nums[1]
            called_function = "addNumbers(num1, num2)"
            s = addNumbers(nums[0], nums[1])
            extras = nums[2:]
            result = f"Sum of first two numbers: {s}. (Ignored extras: {extras})" if extras else f"Sum: {s}"
        else:
            called_function = "addNumbers(num1, num2)"
            result = "I couldn't find two numbers to add. Example: 'add 12 and 30'"

    else:
        result = "Sorry — I didn't understand. Try: 'weather in Delhi', 'tell me a joke', or 'add 5 and 7'."

    return ChatResponse(
        query=q,
        intent=intent,
        parameters=params,
        called_function=called_function,
        result=result,
        timestamp=datetime.now(timezone.utc).isoformat()
    )

# -----------------------
# Web UI (single-file)
# -----------------------
HTML = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <title>Simple API Router Chatbot</title>
  <style>
    body{font-family:Arial,Helvetica,sans-serif; background:#0b0d10; color:#e6e6e6; margin:0; padding:20px;}
    .box{max-width:900px;margin:0 auto}
    input{width:78%; padding:10px; border-radius:8px; border:1px solid #333; background:#0f1318; color:#e6e6e6}
    button{padding:10px 14px;border-radius:8px;border:none;background:#3b82f6;color:white;cursor:pointer}
    .msg{background:#12161c;border:1px solid #1f2430;padding:12px;border-radius:10px;margin-top:10px}
    .meta{opacity:0.7;font-size:13px;margin-bottom:6px}
    pre{white-space:pre-wrap}
  </style>
</head>
<body>
  <div class="box">
    <h2>Simple API Router Chatbot</h2>
    <p>Try: <i>weather in Hyderabad</i>, <i>tell me a joke</i>, <i>add 12 and 30</i></p>
    <div>
      <input id="q" placeholder="Type your query..." />
      <button onclick="send()">Send</button>
    </div>
    <div id="out"></div>
  </div>

<script>
async function send(){
  const q = document.getElementById('q').value.trim();
  if(!q) return;
  const out = document.getElementById('out');
  out.insertAdjacentHTML('beforeend', `<div class="msg"><div class="meta">You</div><div>${q}</div></div>`);
  document.getElementById('q').value = '';
  try {
    const res = await fetch('/chat', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({query:q})
    });
    const data = await res.json();
    const params = Object.keys(data.parameters).length ? `<pre>Parameters: ${JSON.stringify(data.parameters,null,2)}</pre>` : '';
    out.insertAdjacentHTML('beforeend', `<div class="msg"><div class="meta">Intent: <b>${data.intent}</b> · Function: <b>${data.called_function}</b></div><div>${data.result}${params}</div></div>`);
    window.scrollTo(0,document.body.scrollHeight);
  } catch(e){
    out.insertAdjacentHTML('beforeend', `<div class="msg">Error: ${e.message}</div>`);
  }
}
</script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
def root():
    return HTML
