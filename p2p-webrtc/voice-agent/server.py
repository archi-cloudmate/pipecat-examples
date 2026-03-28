#
# Copyright (c) 2024–2025, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#

import argparse
import os
import sys
from contextlib import asynccontextmanager

import uvicorn
from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, Request, WebSocket
from fastapi.responses import FileResponse, Response
from loguru import logger
from pipecat.transports.smallwebrtc.request_handler import (
    SmallWebRTCPatchRequest,
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)

from bot import run_bot, run_twilio_bot

# Load environment variables
load_dotenv(override=True)

app = FastAPI()

# Initialize the SmallWebRTC request handler
small_webrtc_handler: SmallWebRTCRequestHandler = SmallWebRTCRequestHandler()


# ─────────────────────────────────────────────────────────────
# SmallWebRTC routes (browser)
# ─────────────────────────────────────────────────────────────

@app.post("/api/offer")
async def offer(request: SmallWebRTCRequest, background_tasks: BackgroundTasks):
    """Handle WebRTC offer requests via SmallWebRTCRequestHandler."""

    async def webrtc_connection_callback(connection):
        background_tasks.add_task(run_bot, connection)

    answer = await small_webrtc_handler.handle_web_request(
        request=request,
        webrtc_connection_callback=webrtc_connection_callback,
    )
    return answer


@app.patch("/api/offer")
async def ice_candidate(request: SmallWebRTCPatchRequest):
    logger.debug(f"Received patch request: {request}")
    await small_webrtc_handler.handle_patch_request(request)
    return {"status": "success"}


@app.get("/")
async def serve_index():
    return FileResponse("index.html")


# ─────────────────────────────────────────────────────────────
# Twilio routes (phone)
# ─────────────────────────────────────────────────────────────

def _twiml_connect_response() -> str:
    """Build a TwiML <Connect><Stream> response pointing at our WebSocket."""
    server_url = os.getenv("SERVER_URL", "http://localhost:7860")
    ws_url = server_url.replace("https://", "wss://").replace("http://", "ws://")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        "<Connect>"
        f'<Stream url="{ws_url}/twilio/ws"/>'
        "</Connect>"
        "</Response>"
    )


@app.post("/twilio/incoming")
async def twilio_incoming(request: Request):
    """TwiML webhook — Twilio calls this when an inbound call arrives."""
    body = await request.body()
    logger.info(f"[Twilio] /incoming hit | body={body.decode()}")
    twiml = _twiml_connect_response()
    logger.info(f"[Twilio] Responding with TwiML: {twiml}")
    return Response(content=twiml, media_type="application/xml")


@app.post("/twilio/twiml")
async def twilio_twiml(request: Request):
    """TwiML webhook — Twilio fetches this after dialling an outbound call."""
    body = await request.body()
    logger.info(f"[Twilio] /twiml hit | body={body.decode()}")
    twiml = _twiml_connect_response()
    logger.info(f"[Twilio] Responding with TwiML: {twiml}")
    return Response(content=twiml, media_type="application/xml")


@app.post("/twilio/outbound")
async def twilio_outbound(request: Request):
    """REST endpoint — call this to initiate an outbound call to a phone number.

    Body (JSON): { "to_number": "+91xxxxxxxxxx" }
    """
    from twilio.rest import Client as TwilioClient

    body = await request.json()
    to_number = body.get("to_number")
    if not to_number:
        return {"error": "to_number is required"}

    from_number = os.getenv("TWILIO_PHONE_NUMBER")
    server_url = os.getenv("SERVER_URL", "http://localhost:7860")

    client = TwilioClient(
        os.getenv("TWILIO_ACCOUNT_SID"),
        os.getenv("TWILIO_AUTH_TOKEN"),
    )
    call = client.calls.create(
        to=to_number,
        from_=from_number,
        url=f"{server_url}/twilio/twiml",
        method="POST",
    )
    logger.info(f"Outbound call initiated: {call.sid} → {to_number}")
    return {"call_sid": call.sid, "status": call.status}


@app.websocket("/twilio/ws")
async def twilio_websocket(websocket: WebSocket):
    """WebSocket endpoint — shared by inbound and outbound Twilio calls."""
    logger.info(f"[Twilio] WebSocket connection attempt from {websocket.client}")
    await websocket.accept()
    logger.info("[Twilio] WebSocket accepted — starting bot")
    await run_twilio_bot(websocket)


# ─────────────────────────────────────────────────────────────
# App lifecycle
# ─────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await small_webrtc_handler.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Voice agent server (WebRTC + Twilio)")
    parser.add_argument("--host", default="localhost", help="Host (default: localhost)")
    parser.add_argument("--port", type=int, default=7860, help="Port (default: 7860)")
    parser.add_argument("--verbose", "-v", action="count")
    args = parser.parse_args()

    logger.remove(0)
    if args.verbose:
        logger.add(sys.stderr, level="TRACE")
    else:
        logger.add(sys.stderr, level="DEBUG")

    uvicorn.run(app, host=args.host, port=args.port)
