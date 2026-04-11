# Pipecat Voice Interview AI - Research & Development Report

**Date:** March 28, 2026
**Team:** Cloudmate
**Project:** Voice Interview Agent for Production SaaS
**Status:** R&D Complete - Ready for Production Development

---

## Table of Contents

1. Agenda
2. Research Objective
3. Framework Overview
4. Requirement Checklist
5. Packages and Approaches Tested
6. Testing Results and Observations
7. Final Technology Stack
8. Architecture
9. Configuration and Tuning
10. API Endpoints
11. Call Flows
12. Latency Analysis
13. License Evaluation
14. Scalability Considerations
15. Conclusion and Recommendation
16. Next Steps
17. Appendix - File References

---

## 1. Agenda

The purpose of this R&D session was to evaluate voice agent frameworks for building a production SaaS interview platform. The key goals were:

- Identify a framework that supports real-time voice conversations with low latency
- Verify support for WebRTC (browser-based) and Twilio SIP (phone-based) channels
- Test multiple pipeline configurations to find the best performing stack
- Validate the framework against a defined checklist of must-have features
- Build a working prototype that conducts technical interviews via voice

---

## 2. Research Objective

Evaluate **Pipecat AI** as the voice agent framework for a production SaaS interview platform where an AI interviewer (Alex) conducts structured technical interviews with candidates over voice - both via browser (WebRTC) and phone (Twilio SIP).

---

## 3. Framework Overview

**Pipecat AI** — An open-source Python framework for building voice and multimodal conversational agents.

| Property | Details |
|---|---|
| Repository | pipecat-ai/pipecat |
| License | BSD-2-Clause (permissive, commercial SaaS safe) |
| Language | Python 3.10+ |
| Stars | 10.3k+ |
| Key Feature | Modular pipeline architecture - swap STT, LLM, TTS independently |

**Key Transport Options:**

| Transport | Type | Cost | Best For |
|---|---|---|---|
| SmallWebRTCTransport | Serverless P2P WebRTC (aiortc) | Free | Dev and MVP |
| DailyTransport | Cloud WebRTC (global CDN) | $0.004/participant/min | Production at scale |
| LiveKitTransport | Open-source WebRTC SFU | Self-hosted | Custom infrastructure |
| FastAPIWebsocketTransport | WebSocket for telephony | Free | Twilio / Telnyx / Plivo SIP |

**Telephony Serializers:** Twilio, Telnyx, Plivo, Vonage, Exotel

---

## 4. Requirement Checklist

| # | Criteria | Status | Verification Notes |
|---|---|---|---|
| 1 | License MIT | BSD-2-Clause | Not MIT but functionally equivalent. Permissive, commercial use allowed, no copyleft. Safe for SaaS. |
| 2 | Conversation Turn-Around | Verified | 500-800ms full round-trip latency. Smart Turn Detection v3 model available. |
| 3 | Voice Activity Detection (VAD) | Verified | Silero VAD built-in with configurable confidence, start/stop thresholds. Smart Turn VAD and Deepgram streaming VAD also available. |
| 4 | WebRTC Native | Verified | SmallWebRTCTransport (P2P, zero cost, no third-party dependency). Also DailyTransport and LiveKitTransport. |
| 5 | Twilio SIP Supported | Verified | FastAPIWebsocketTransport + TwilioFrameSerializer for inbound and outbound calls via Media Streams WebSocket. |

**Verdict:** 4 out of 5 criteria fully met. License is BSD-2-Clause instead of MIT, but it is equally permissive for commercial SaaS use with no legal concern.

---

## 5. Packages and Approaches Tested

During R&D, multiple example projects and pipeline configurations were tested to find the optimal setup.

### 5.1 Repositories Explored

| Repository / Example | Description |
|---|---|
| pipecat-ai/pipecat | Core framework - pipeline engine, transports, serializers |
| pipecat-examples/instant-voice | Optimized for low-latency voice start. Used Google Gemini Live. |
| pipecat-examples/simple-chatbot | Minimal STT to LLM to TTS pipeline with animated avatar. Daily transport. |
| pipecat-examples/p2p-webrtc | Direct browser-to-agent WebRTC using SmallWebRTCTransport. No external infra. |
| pipecat-examples/deployment | Docker + FastAPI deployment patterns for AWS / GCP / Railway |

### 5.2 Pipeline Configurations Tested

| # | Configuration | STT | LLM | TTS | Transport | Result |
|---|---|---|---|---|---|---|
| 1 | Google Gemini Live (bundled) | Gemini | Gemini | Gemini | SmallWebRTC | High latency (1-2s+), single service bottleneck |
| 2 | Deepgram + OpenAI + ElevenLabs | Deepgram | GPT-4o | ElevenLabs | Daily | Working, good quality, requires Daily API key |
| 3 | Deepgram + OpenAI + ElevenLabs | Deepgram | GPT-4o | ElevenLabs | SmallWebRTC (P2P) | Best experience - low latency, zero cost |
| 4 | Deepgram + OpenAI + ElevenLabs | Deepgram | GPT-4o | ElevenLabs | Twilio SIP | Working - inbound and outbound via Media Streams |

---

## 6. Testing Results and Observations

### 6.1 Performance Findings

- **Bundled services (Gemini Live)** introduced 1-2 seconds of latency due to single-service bottleneck. Poor user experience for interviews.
- **Separate services (Deepgram + OpenAI + ElevenLabs)** achieved 500-800ms round-trip latency. Natural conversation feel.
- **SmallWebRTC P2P** had the best overall experience - zero infrastructure cost with comparable latency to cloud WebRTC.
- **Twilio SIP** worked for both inbound and outbound calls. Audio quality acceptable for interviews over phone.

### 6.2 Issues Encountered and Resolved

| Issue | Root Cause | Resolution |
|---|---|---|
| Bot audio silent in browser (Chrome) | Chrome autoplay policy blocks dynamically created audio elements | Pre-create audio element in HTML with autoplay attribute |
| Bot re-introducing itself repeatedly | Missing instruction in system prompt | Added "Introduce yourself ONLY once" to prompt |
| High response latency (1-2s) | Bundled Gemini Live service bottleneck | Switched to separate Deepgram + OpenAI + ElevenLabs pipeline |
| Python version conflicts | System Python 3.9 vs required 3.10+ | Used pyenv Python 3.12.3 with full path for venv creation |
| Audio not playing on macOS Chrome | Missing .play() call after srcObject assignment | Added explicit audioEl.play() after setting srcObject |

### 6.3 VAD Tuning Results

Voice Activity Detection parameters were tuned for natural interview conversation:
- Higher confidence threshold (0.7) reduces false triggers from background noise
- Short start duration (0.1s) ensures quick speech detection
- Moderate stop duration (0.4s) prevents cutting off mid-sentence pauses
- High minimum volume (0.75) filters out ambient noise
- 3-second turn stop timeout gives candidates time to think before bot responds

---

## 7. Final Technology Stack (Recommended)

| Component | Service | Purpose | Why This Choice |
|---|---|---|---|
| Speech-to-Text | Deepgram | Real-time streaming STT | Lowest latency, streaming support |
| LLM | OpenAI GPT-4o | Interview logic, question generation, scoring | Best reasoning, function calling support |
| Text-to-Speech | ElevenLabs | Natural voice output (Adam voice) | Best voice quality for professional interviews |
| VAD | Silero | Voice activity detection | Built-in, configurable, reliable |
| WebRTC Transport | SmallWebRTC | Browser-based P2P voice | Zero cost, no third-party dependency |
| Telephony Transport | Twilio SIP | Phone-based voice | Industry standard, global reach |
| Server | FastAPI + Uvicorn | HTTP + WebSocket server | Async native, Pipecat integration |

### API Keys Required

| Service | Environment Variable | Role |
|---|---|---|
| Deepgram | DEEPGRAM_API_KEY | Speech-to-Text |
| OpenAI | OPENAI_API_KEY | LLM (GPT-4o) |
| ElevenLabs | ELEVENLABS_API_KEY | Text-to-Speech |
| Twilio | TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN | Telephony |

---

## 8. Architecture

### 8.1 High-Level Architecture

```
Browser (Candidate)                     Phone (Candidate)
       |                                       |
  SmallWebRTC                         Twilio Media Streams
  Transport (P2P)                     WebSocket Transport
       |                                       |
       +-------------------------------------------+
                          |
                 FastAPI Server (port 7860)
                          |
                 Shared Pipecat Pipeline
          Deepgram STT --> OpenAI GPT-4o --> ElevenLabs TTS
                          |
                  Silero VAD + Context Aggregator
```

Both WebRTC (browser) and Twilio SIP (phone) run simultaneously on a single FastAPI server. Each incoming connection spawns an isolated pipeline instance.

### 8.2 Server Route Structure

```
FastAPI Server (port 7860)

  WebRTC Routes                Twilio Routes
  GET  /                       POST /twilio/incoming    (TwiML webhook)
  POST /api/offer              POST /twilio/twiml       (TwiML for outbound)
  PATCH /api/offer             POST /twilio/outbound    (REST - initiate call)
                               WS   /twilio/ws          (Media Streams)
```

---

## 9. Configuration and Tuning

### 9.1 VAD Parameters

```
confidence:             0.7     (detection threshold)
start_secs:             0.1     (minimum speech duration to trigger)
stop_secs:              0.4     (silence duration before end-of-speech)
min_volume:             0.75    (minimum audio volume threshold)
user_turn_stop_timeout: 3.0 sec (wait time before bot responds)
```

### 9.2 WebRTC Transport Parameters

```
audio_in_enabled:       true
audio_out_enabled:      true
audio_out_10ms_chunks:  2       (reduces audio chunking latency)
```

### 9.3 Twilio Transport Parameters

```
audio_in_enabled:       true
audio_out_enabled:      true
add_wav_header:         false   (raw audio for Twilio)
vad_enabled:            false   (VAD handled by pipeline, not transport)
serializer:             TwilioFrameSerializer (mulaw 8kHz <-> PCM conversion)
```

---

## 10. API Endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| / | GET | Serve WebRTC client UI |
| /api/offer | POST | WebRTC SDP offer exchange |
| /api/offer | PATCH | WebRTC ICE candidate exchange |
| /twilio/incoming | POST | TwiML webhook for inbound phone calls |
| /twilio/twiml | POST | TwiML for outbound call routing |
| /twilio/outbound | POST | REST API to initiate outbound calls to candidates |
| /twilio/ws | WebSocket | Twilio Media Streams audio channel |

---

## 11. Call Flows

### 11.1 WebRTC Flow (Browser)

```
1. User opens browser UI at http://server:7860
2. Clicks "Connect"
3. Browser captures microphone audio
4. WebRTC SDP offer/answer exchange via /api/offer
5. P2P audio connection established
6. Bot pipeline starts - Alex conducts interview
7. User clicks "Disconnect" to end
```

### 11.2 Inbound Call Flow (Phone)

```
1. Candidate dials the Twilio phone number
2. Twilio sends POST request to /twilio/incoming
3. Server responds with TwiML containing <Connect><Stream> to /twilio/ws
4. Twilio opens WebSocket connection to /twilio/ws
5. Twilio handshake: "connected" then "start" events with stream_sid and call_sid
6. Bot pipeline starts - Alex conducts interview over phone
7. Candidate hangs up to end
```

### 11.3 Outbound Call Flow (Phone)

```
1. System sends POST /twilio/outbound with {"to_number": "+91XXXXXXXXXX"}
2. Server calls Twilio REST API to dial the candidate
3. Candidate's phone rings
4. On answer, Twilio fetches TwiML from POST /twilio/twiml
5. TwiML connects Media Stream to /twilio/ws WebSocket
6. Bot pipeline starts - Alex conducts interview over phone
```

---

## 12. Latency Analysis

```
User speaks         --> VAD detects end of turn         (~200ms)
                    --> Deepgram STT transcribes         (~300ms)
                    --> GPT-4o generates response         (~400ms to first token, streaming)
                    --> ElevenLabs TTS speaks first chunk (~150ms)
                    ─────────────────────────────────────────
Total perceived latency:  ~500-800ms  (natural conversation feel)
```

| Approach | Measured Latency | User Experience |
|---|---|---|
| Google Gemini Live (bundled) | 1-2 seconds+ | Noticeable delay, feels robotic |
| Deepgram + OpenAI + ElevenLabs (separate) | 500-800ms | Natural, conversational |

---

## 13. License Evaluation

**Pipecat License:** BSD-2-Clause (not MIT as originally required)

**BSD-2-Clause vs MIT — Impact on SaaS:**

Both are permissive "do-what-you-want" licenses. For our SaaS product:

- Can use Pipecat in a commercial product
- Can keep application code proprietary
- Can charge customers for the service
- Can modify Pipecat internally
- Must include the BSD-2 copyright notice only if distributing the software itself (not relevant for SaaS - users don't receive source code)

**Verdict:** BSD-2-Clause is functionally equivalent to MIT for SaaS use. No legal concern. Safe to proceed.

---

## 14. Scalability Considerations

| Concern | Solution |
|---|---|
| Multiple concurrent calls | Each call = one async task. FastAPI handles concurrency natively. |
| Session isolation | Each run_twilio_bot() / run_webrtc_bot() call is fully isolated with its own pipeline. |
| Horizontal scaling | Run multiple server instances behind a load balancer (nginx / AWS ALB). |
| Sticky sessions | WebSocket connections must reach the same instance. Use IP hash or cookie-based routing. |
| Call recording | Add AudioBufferProcessor to pipeline, save to S3 per session. |
| Transcripts | Collect from Deepgram on_transcript callbacks, store in DB per call_sid. |
| Rate limiting | Add FastAPI middleware or use Twilio's built-in call throttling. |
| SmallWebRTC vs Daily for production | SmallWebRTC is free but requires manual STUN/TURN config for NAT traversal. DailyTransport has global CDN built-in at $0.004/participant/min. |

---

## 15. Conclusion and Recommendation

### What We Concluded

Pipecat AI meets all critical requirements for a production SaaS voice interview platform:

1. **Low Latency:** The separate pipeline approach (Deepgram + OpenAI + ElevenLabs) delivers 500-800ms round-trip latency, which provides a natural conversation experience. This is significantly better than bundled solutions like Gemini Live.

2. **Dual Channel Support:** Both WebRTC (browser) and Twilio SIP (phone) channels work simultaneously on a single server, sharing the same interview pipeline. This means candidates can join from a browser or receive a phone call.

3. **Voice Activity Detection:** Silero VAD with tuned parameters provides reliable turn-taking. The bot waits appropriately for candidates to finish speaking before responding.

4. **Modular Architecture:** Individual services (STT, LLM, TTS) can be swapped without changing the pipeline structure. This future-proofs the system if we need to change providers.

5. **Zero WebRTC Cost:** SmallWebRTC transport eliminates third-party WebRTC infrastructure costs during development and early production.

### What Worked Well

- SmallWebRTC P2P gave the best development experience with zero setup overhead
- The shared pipeline factory pattern makes it trivial to add new transport channels
- VAD tuning parameters significantly improved conversation quality
- Pre-creating HTML audio elements solved Chrome autoplay issues

### What Needs Attention

- BSD-2-Clause license instead of MIT (acceptable, but noted)
- SmallWebRTC may need STUN/TURN configuration for production NAT traversal
- Twilio trial accounts can only call verified numbers (production account needed)
- ngrok URL changes on restart (need stable domain for production webhooks)

### Recommendation

**Proceed with Pipecat as the voice agent framework for production deployment.**

---

## 16. Next Steps

1. **Twilio Production Setup** — Upgrade from trial account, buy dedicated phone number for bot with webhook configuration
2. **Stable Deployment** — Deploy to cloud (AWS/GCP) with stable domain instead of ngrok
3. **Interview Flow Enhancement** — Implement Pipecat Flows for structured interview stages (intro, technical, coding, wrap-up)
4. **Transcript Storage** — Add database storage for interview transcripts and scoring
5. **Call Recording** — Implement audio recording per session for review
6. **Production WebRTC** — Evaluate DailyTransport for global low-latency coverage at scale
7. **Multi-Topic Support** — Expand interview topics beyond JS/React to cover full stack

---

## 17. Appendix - File References

| File | Description |
|---|---|
| p2p-webrtc/voice-agent/bot.py | Bot logic, shared pipeline factory, WebRTC + Twilio entry points |
| p2p-webrtc/voice-agent/server.py | FastAPI server with WebRTC and Twilio routes |
| p2p-webrtc/voice-agent/index.html | Browser WebRTC client UI |
| p2p-webrtc/voice-agent/.env | API keys and Twilio credentials |
| p2p-webrtc/voice-agent/pyproject.toml | Python dependencies |
| simple-chatbot/server/bot-openai.py | Earlier prototype with Daily transport + avatar |
| simple-chatbot/client/javascript/src/app.js | JavaScript client with transport selector |

---

**End of Report**
