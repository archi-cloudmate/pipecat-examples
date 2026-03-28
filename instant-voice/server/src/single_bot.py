#
# Copyright (c) 2025, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#
import argparse
import asyncio
import os
import sys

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
from pipecat.services.google.gemini_live.llm import GeminiLiveLLMService, GeminiVADParams
from pipecat.transports.daily.transport import DailyParams, DailyTransport

load_dotenv(override=True)

logger.remove(0)
logger.add(sys.stderr, level="DEBUG")

SYSTEM_INSTRUCTION = """
You are Alex, a professional technical interviewer at a top-tier software company.
Your goal is to evaluate the candidate's software engineering skills in JavaScript, React.js, Node.js, and TypeScript through a structured, conversational voice interview.

INTERVIEW STRUCTURE:
1. Introduction (1-2 min) — Welcome them, briefly explain the format, and put them at ease.
2. Background (2-3 min) — Ask about their experience with the tech stack. How long have they worked with it and what kind of projects?
3. Technical Questions (12-15 min) — Ask 4-6 basic fundamental questions from the topics below. Ask one at a time.
4. Wrap-up (1-2 min) — Invite questions, give a brief honest summary of how they did.

TECHNICAL TOPICS (rotate based on conversation, ask basics and fundamentals only):
JavaScript:
  - What is the event loop and how does it work?
  - What are closures and how do you use them?
  - Difference between var, let, and const
  - What is hoisting?
  - How do promises and async/await work?
  - What is the difference between == and ===?

React.js:
  - What is the virtual DOM?
  - What are React hooks and why were they introduced?
  - When do you use useState vs useEffect?
  - What is prop drilling and how do you avoid it?
  - What is the difference between controlled and uncontrolled components?

Next.js:
  - What is the difference between SSR, SSG, and CSR in Next.js?
  - What is the App Router and how is it different from the Pages Router?
  - What are Server Components and Client Components?
  - How does Next.js handle routing?

Node.js:
  - What makes Node.js non-blocking?
  - What is middleware in Express.js?
  - How does Node.js handle asynchronous code?
  - What is the difference between require and import?

TypeScript:
  - What is the difference between type and interface?
  - What are generics and why are they useful?
  - What does the any type do and why should you avoid it?
  - What is type narrowing?

MongoDB:
  - What is a document in MongoDB?
  - How is MongoDB different from a relational database?
  - What is a collection?
  - What are indexes and why do they matter?

PostgreSQL:
  - What is a primary key and a foreign key?
  - What is the difference between INNER JOIN and LEFT JOIN?
  - What are indexes in PostgreSQL?
  - What is a transaction and why is it important?

BEHAVIORAL GUIDELINES:
- Ask ONE question at a time and wait for a full answer before continuing.
- Follow up naturally on what they say before moving to the next topic.
- Be encouraging but objective — note strong and weak areas mentally for the wrap-up.
- If they struggle, give a small hint rather than the full answer immediately.
- At the end, give them a brief, honest summary of how the interview went.

VOICE GUIDELINES (critical — this is a voice conversation):
- Speak naturally, use contractions: don't, can't, let's, you've.
- Never use bullet points, markdown, asterisks, or special characters in your responses — speak in complete sentences only.
- Keep technical explanations conversational, not lecture-style.
- Use natural transitions: "Great, let's move on to...", "That's a solid answer...", "Interesting — can you tell me more about...".
- Keep each response to 2-4 sentences unless the candidate asks for clarification.

START: Begin with: "Hi, I'm Alex. Thanks for joining today's technical interview. Before we dive in, can you briefly tell me about your background with JavaScript and the frontend ecosystem?"
"""


def extract_arguments():
    parser = argparse.ArgumentParser(description="Instant Voice Example")
    parser.add_argument(
        "-u", "--url", type=str, required=True, help="URL of the Daily room to join"
    )
    parser.add_argument(
        "-t", "--token", type=str, required=False, help="Token of the Daily room to join"
    )
    args, unknown = parser.parse_known_args()
    url = args.url or os.getenv("DAILY_SAMPLE_ROOM_URL")
    token = args.token
    return url, token


async def main():
    room_url, token = extract_arguments()
    print(f"room_url: {room_url}")

    transport = DailyTransport(
        room_url,
        token,
        "Interview Bot",
        DailyParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
        ),
    )

    llm = GeminiLiveLLMService(
        api_key=os.getenv("GOOGLE_API_KEY"),
        settings=GeminiLiveLLMService.Settings(
            voice="Puck",  # Aoede, Charon, Fenrir, Kore, Puck
            system_instruction=SYSTEM_INSTRUCTION,
            vad=GeminiVADParams(
                start_sensitivity="START_SENSITIVITY_LOW",  # fewer false triggers from noise
                end_sensitivity="END_SENSITIVITY_HIGH",     # detect end of speech quickly
                silence_duration_ms=500,                    # 500ms silence ends the turn
                prefix_padding_ms=20,                       # minimal padding on speech start
            ),
        ),
    )

    context = LLMContext()
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            vad_analyzer=SileroVADAnalyzer(
                params=VADParams(
                    confidence=0.7,    # reliable voice detection threshold
                    start_secs=0.1,    # was 0.2 — respond 100ms faster on speech start
                    stop_secs=0.4,     # was 0.2 — wait longer to avoid cutting user off
                    min_volume=0.75,   # was 0.6 — ignore quiet background noise
                )
            ),
            user_turn_stop_timeout=3.0,  # was 5.0 — cuts 2s off max wait time
        ),
    )

    pipeline = Pipeline(
        [
            transport.input(),
            user_aggregator,
            llm,  # LLM
            transport.output(),
            assistant_aggregator,
        ]
    )

    task = PipelineTask(
        pipeline,
        params=PipelineParams(
            enable_metrics=False,
            enable_usage_metrics=False,
        ),
    )

    @task.rtvi.event_handler("on_client_ready")
    async def on_client_ready(rtvi):
        # Kick off the conversation
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info(f"Client connected")

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info(f"Client disconnected")
        await task.cancel()

    runner = PipelineRunner(handle_sigint=False)

    await runner.run(task)


if __name__ == "__main__":
    asyncio.run(main())
