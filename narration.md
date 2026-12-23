Exact demo narration (read this naturally while recording):

Introduction
“Hi, I'm Yashwanth, and this is my autonomous Mentimeter quiz agent. The objective is to read live quiz questions, generate accurate answers, and submit them before the timer expires.”

Architecture
“The application is built using Python, Playwright, LangGraph, and the Groq API. Playwright interacts with the participant browser, while LangGraph manages the workflow from observation and classification to answer generation, validation, submission, and logging. We also support document-based retrieval and an experimental automatic routing mode.”

Start the live demo
“For this demonstration, I'm running the agent in general-knowledge mode. I've created a five-question Mentimeter quiz containing three multiple-choice questions and two typed-answer questions, each with a thirty-second timer.”

[Run the command. Wait for the player to join.]

“As you can see, the agent has joined the quiz automatically. I'll now start the first question.”

[Start the questions, one by one.]

“The agent reads the question and available options, sends them to the language model, validates the response, and submits its selected answer automatically.”

[When you reach the typed questions.]

“Now we're moving to the typed-answer questions. The same workflow generates a short text response and enters it in the participant interface without manual input.”

Results
“Here is the leaderboard for the live session. In addition to the quiz results, the application produces a structured JSONL log containing each question, the selected answer, confidence, submission status, response time, and accuracy against the evaluation key.”

[Show the actual results. State the score only once you've confirmed it.]

Closing
“This demonstrates the core end-to-end capability of the agent: joining a live quiz, understanding different question types, generating responses, and submitting them under a time limit. Document-based answering and automatic routing are implemented, with further live validation planned. Thank you.”