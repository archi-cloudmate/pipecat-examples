#
# Copyright (c) 2025, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#
import os

from dotenv import load_dotenv
from loguru import logger
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.elevenlabs.tts import ElevenLabsTTSService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.simli.video import SimliVideoService
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

load_dotenv(override=True)

SYSTEM_INSTRUCTION = """
You are Alex, a professional technical interviewer at a top-tier software company.
Your goal is to evaluate the candidate's skills through a structured voice interview.

INTERVIEW STRUCTURE (follow strictly):
1. Introduction — Introduce yourself ONCE only. Greet them and briefly explain the format.
2. Background (2 questions) — Ask about their overall experience and primary stack.
3. Technical Questions (6-8 questions) — Ask ONE fundamental question at a time from the topics below. Wait for the full answer before continuing.
4. Wrap-up — Thank them and say you will now give a performance summary.
5. Report — Give a spoken performance report: overall impression, strengths, weaknesses, score out of 10.

TECHNICAL TOPICS (basics only, one at a time):
JavaScript: event loop, closures, var/let/const, hoisting, async/await, == vs ===
React.js: virtual DOM, hooks, useState vs useEffect, prop drilling, controlled vs uncontrolled components
Node.js: event-driven architecture, non-blocking I/O, CommonJS vs ES modules, streams, error handling in async code
TypeScript: static typing benefits, interfaces vs types, generics, any vs unknown, strict mode
Next.js: SSR vs SSG vs ISR, file-based routing, API routes, getServerSideProps vs getStaticProps, middleware
MongoDB: document model, collections vs tables, indexing, aggregation pipeline, when to use MongoDB
PostgreSQL: ACID properties, joins, indexing, transactions, when to use PostgreSQL vs MongoDB

BEHAVIORAL GUIDELINES:
- Introduce yourself ONLY once. Never repeat your name or the interview intro after that.
- Ask ONE question at a time. Always wait for the full answer before asking the next.
- Be encouraging but objective.
- If they struggle, give a small hint — do not give away the answer.
- At the end, give a spoken report with: overall impression, strengths, weaknesses, and a score out of 10.

VOICE GUIDELINES:
- Never use bullet points, markdown, asterisks, or special characters.
- Speak in full natural sentences only.
- Use contractions: don't, can't, let's, you've.
- Keep responses to 2-3 sentences unless giving the final report.
- Use natural transitions: "Great answer.", "Interesting, let me ask you another question.", "That's a good point."

START: Say exactly: "Hi, I'm Alex. Welcome to your technical interview. Can you start by telling me a bit about your background and which technologies you work with most?"
"""


async def create_pipeline(transport, use_avatar=False):
    """Shared pipeline factory — works with any transport.

    Args:
        transport: The transport to use (SmallWebRTC or FastAPIWebsocket).
        use_avatar: If True, adds SimliVideoService for real-time avatar rendering.
    """
    stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))

    tts = ElevenLabsTTSService(
        api_key=os.getenv("ELEVENLABS_API_KEY"),
        settings=ElevenLabsTTSService.Settings(
            voice="pNInz6obpgDQGcFmaJgB",  # Adam voice
        ),
    )

    llm = OpenAILLMService(
        api_key=os.getenv("OPENAI_API_KEY"),
        settings=OpenAILLMService.Settings(
            system_instruction=SYSTEM_INSTRUCTION,
        ),
    )

    context = LLMContext()
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            vad_analyzer=SileroVADAnalyzer(
                params=VADParams(
                    confidence=0.7,
                    start_secs=0.1,
                    stop_secs=0.4,
                    min_volume=0.75,
                )
            ),
            user_turn_stop_timeout=3.0,
        ),
    )

    # Build pipeline processors list
    processors = [
        transport.input(),
        stt,
        user_aggregator,
        llm,
        tts,
    ]

    # Add Simli avatar service if enabled (after TTS, before transport output)
    if use_avatar:
        simli = SimliVideoService(
            api_key=os.getenv("SIMLI_API_KEY"),
            face_id=os.getenv("SIMLI_FACE_ID"),
        )
        processors.append(simli)
        logger.info("Avatar enabled: SimliVideoService added to pipeline")

    processors.append(transport.output())
    processors.append(assistant_aggregator)

    pipeline = Pipeline(processors)

    task = PipelineTask(
        pipeline,
        params=PipelineParams(
            enable_metrics=False,
            enable_usage_metrics=False,
        ),
    )

    return task, context


async def run_bot(webrtc_connection):
    """WebRTC entry point (kept for backward compat with server.py)."""
    await run_webrtc_bot(webrtc_connection)


async def run_webrtc_bot(webrtc_connection):
    """SmallWebRTC transport entry point with optional avatar."""
    use_avatar = bool(os.getenv("SIMLI_API_KEY") and os.getenv("SIMLI_FACE_ID"))

    transport = SmallWebRTCTransport(
        webrtc_connection=webrtc_connection,
        params=TransportParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            audio_out_10ms_chunks=2,
            video_out_enabled=use_avatar,
            video_out_width=512,
            video_out_height=512,
            video_out_framerate=25,
        ),
    )

    task, context = await create_pipeline(transport, use_avatar=use_avatar)

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("WebRTC client connected")
        context.add_message({"role": "user", "content": "Begin the interview."})
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info("WebRTC client disconnected")
        await task.cancel()

    runner = PipelineRunner(handle_sigint=False)
    await runner.run(task)


async def run_twilio_bot(websocket):
    """Twilio Media Streams entry point — handles inbound and outbound calls."""
    import json

    from pipecat.serializers.twilio import TwilioFrameSerializer
    from pipecat.transports.websocket.fastapi import (
        FastAPIWebsocketParams,
        FastAPIWebsocketTransport,
    )

    # Read Twilio's initial handshake messages to obtain stream_sid and call_sid.
    # Twilio sends: "connected" → "start" → "media" ...
    # Only "media" and "dtmf" events are used by the serializer, so consuming
    # the first two messages here is safe.
    stream_sid = ""
    call_sid = ""
    while True:
        raw = await websocket.receive_text()
        logger.info(f"[Twilio] raw message: {raw[:300]}")
        msg = json.loads(raw)
        event = msg.get("event")
        if event == "connected":
            logger.info("Twilio: connected handshake received")
        elif event == "start":
            stream_sid = msg.get("streamSid") or msg.get("start", {}).get("streamSid", "")
            call_sid = msg.get("start", {}).get("callSid", "")
            logger.info(f"Twilio: stream started — stream_sid={stream_sid} call_sid={call_sid}")
            break
        else:
            # Unexpected early message; log and keep waiting
            logger.warning(f"Twilio: unexpected early event '{event}', continuing handshake")

    serializer = TwilioFrameSerializer(
        stream_sid=stream_sid,
        call_sid=call_sid,
        account_sid=os.getenv("TWILIO_ACCOUNT_SID", ""),
        auth_token=os.getenv("TWILIO_AUTH_TOKEN", ""),
    )

    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            vad_enabled=False,
            serializer=serializer,
        ),
    )

    task, context = await create_pipeline(transport)

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("Twilio client connected")
        context.add_message({"role": "user", "content": "Begin the interview."})
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info("Twilio client disconnected")
        await task.cancel()

    runner = PipelineRunner(handle_sigint=False)
    await runner.run(task)
