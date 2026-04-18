Trajectory ID: c39a73ab-e8e5-4ad8-8dd7-d65e499c7ddf
Error: HTTP 503 Service Unavailable
Sherlog: 
TraceID: 0xc34cc61f60fc2e7a
Headers: {"Alt-Svc":["h3=\":443\"; ma=2592000,h3-29=\":443\"; ma=2592000"],"Content-Length":["419"],"Content-Type":["text/event-stream"],"Date":["Wed, 15 Apr 2026 01:32:13 GMT"],"Server":["ESF"],"Server-Timing":["gfet4t7; dur=573"],"Vary":["Origin","X-Origin","Referer"],"X-Cloudaicompanion-Trace-Id":["c34cc61f60fc2e7a"],"X-Content-Type-Options":["nosniff"],"X-Frame-Options":["SAMEORIGIN"],"X-Xss-Protection":["0"]}

{
  "error": {
    "code": 503,
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.ErrorInfo",
        "domain": "cloudcode-pa.googleapis.com",
        "metadata": {
          "model": "gemini-3.1-pro-high"
        },
        "reason": "MODEL_CAPACITY_EXHAUSTED"
      }
    ],
    "message": "No capacity available for model gemini-3.1-pro-high on the server",
    "status": "UNAVAILABLE"
  }
}

Trajectory ID: c39a73ab-e8e5-4ad8-8dd7-d65e499c7ddf
Error: HTTP 503 Service Unavailable
Sherlog: 
TraceID: 0xf30970b953ac2feb
Headers: {"Alt-Svc":["h3=\":443\"; ma=2592000,h3-29=\":443\"; ma=2592000"],"Content-Length":["421"],"Content-Type":["text/event-stream"],"Date":["Wed, 15 Apr 2026 01:33:10 GMT"],"Server":["ESF"],"Server-Timing":["gfet4t7; dur=376"],"Vary":["Origin","X-Origin","Referer"],"X-Cloudaicompanion-Trace-Id":["f30970b953ac2feb"],"X-Content-Type-Options":["nosniff"],"X-Frame-Options":["SAMEORIGIN"],"X-Xss-Protection":["0"]}

{
  "error": {
    "code": 503,
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.ErrorInfo",
        "domain": "cloudcode-pa.googleapis.com",
        "metadata": {
          "model": "gemini-3-flash-agent"
        },
        "reason": "MODEL_CAPACITY_EXHAUSTED"
      }
    ],
    "message": "No capacity available for model gemini-3-flash-agent on the server",
    "status": "UNAVAILABLE"
  }
}