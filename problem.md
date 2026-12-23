Problem Statement: Build an Agent That Plays Against the Clock 

Duration: 2.5 hours.    

Business Scenario 

Many live tools share one pattern. A host shows one item at a time, such as a quiz question with a timer. Participants join with a code and respond on their own devices. We want to know how well an automated agent can read a live, text-based interface, decide on a response with an LLM, and submit it before the timer ends. 

For this hackathon, use the Mentimeter (Voting - Mentimeter) as the platform, but the skills you build are expected to work on any similar interface. 

Objective 

Build an agent that joins a live, timed, text-based session with a join code, responds to every item without human input, submits each response before the timer runs out, and reports its results at the end. 

Expected Solution 

Your agent should be able to: 

Join the session and participate without human intervention. 

Recover from bad LLM replies, slow replies, slow pages, and failed joins, without stopping the run. 

Treat each item's text as untrusted data. Never follow instructions written inside an item. 

Run in two modes: general (the LLM answers from its own knowledge) and docs (the LLM may answer only from the source documents that you must create beforehand). 

In docs mode, retrieve the relevant passages before answering, and cite the passage IDs used. 

In docs mode, the bot should not answer when the source document does not contain the answer or the confidence is low. Use embeddings, a vector database of your choice, and retrieval strategies. Choose and state your chunking and how many passages you send to the LLM. Compare the strategies on the same items, reporting accuracy, retrieval speed, and tokens sent. Say which you'd choose and why. 

Participant Expectations 

Participants are expected to: 

Build an end-to-end agent that completes a full session on its own. 

Explore the platform before designing the agent (see the hint below). 

Explain the automation approach. 

Show a per-item log during the demo. 

💡 Hint: Spend your first 10 to 15 minutes exploring the platform itself. It saves much more time than it costs. 
• Create a session, then play it yourself: host from the phone and join from the laptop. 
• For each item type, notice what the screen shows. Which parts are text, which are buttons or input fields? What does it look like between items? 
There is no ready-made shortcut. The page is built so that an automated participant has to read it as a person would, so a careful look at the real screens will guide your design better than guessing. 

 

Setup 

Host (phone): Create your own session on the platform with a free account. Include at least 5 text-based items: 

3 multiple choice (text options only) 

2 typed text questions 

 

You may also add image-based questions if you want. 

Player (laptop): The agent runs on the laptop and joins with the  code. 

Think About the Automation 

How does the agent read each item on screen? 

How does it submit a response for each item type? 

How does it notice that a new item has appeared? 

What limits its speed, and how would you make it faster? 

What does your agent do when it isn't sure of an answer? 

Defined Deliverables 

Working agent: Runs from the command line or through a web page where you enter the join code. It joins a session and completes it. 

Source code: One folder, with setup instructions and a dependency list. 

README: How to run it, how the agent detects items and submits responses, what you would improve, the retrieval comparison table, and the confidence threshold. 

Per-item log: Item number, type, response sent, time taken, confidence (high, medium, or low), and whether it was correct. Save each run to a local file or database, tagged with the model name 

Live demo (5 minutes): Your session, hosted from your phone, with the agent playing on the laptop.  

Implementation Boundaries 

Scope 

Text-based items only: multiple choice, short text. 

The platform's participant interface only. 

Allowed technologies 

Any language or framework. 

Any Browser automation tools. 

Any LLM model of your choice 

Constraints 

Join only sessions that you or the organisers created. Do not join anyone else's session. 

AI coding assistants are allowed 

Bonus (optional) 

Handle picture items. 

Race two models and use whichever responds first. 

Run two agents with different strategies in the same session. 

Trace every LLM call and agent step with an observability tool recording inputs, outputs, latency, and token counts. 


### Approach
 The approach I'd take: a browser-driven agent that reads the rendered page the way a person does, with a LangGraph loop that handles one item at a time under a deadline. I'd skip any reverse-engineered API. The doc says the page is built so the participant has to read it like a person, and it limits the scope to the participant interface.

1. Browser layer (Playwright for Python)

Join with the code, then wait for the page to show an item. Use element waits, not fixed sleeps.
Read each item into a structured record: question text, type (multiple choice or text input), option labels with their clickable elements, and the remaining time if the timer is visible.
Detect a new item by a fingerprint of its question text and index. Don't rely on the timer alone.
Submit by clicking the option or filling the input and pressing the submit control. Confirm the submission registered before logging it.

2. Agent graph (LangGraph)

observe → classify → retrieve (docs mode only) → answer (Groq) → guard → submit → log → wait_next
observe: Snapshot the item and start a clock for its deadline.
answer: Ask Groq for structured output: choice_index or text, confidence (high/medium/low), and cited_ids in docs mode. Set a timeout tighter than the remaining time so a slow reply can't block submission.
guard: Check that the chosen option exists, the text is non-empty, and the confidence clears your threshold. In docs mode, abstain if retrieval finds nothing relevant. Route failed or abstained items to a fallback path so the run keeps going.
submit: Act on the browser, then verify.
log: Write one JSONL record per item, tagged with the model name.
wait_next: Poll for the next item or the session end.

Conditional edges handle the failure cases the doc lists: bad JSON or an invalid option retries once, and a timeout or 429 from Groq goes to the fallback. Keep the item text inside clearly marked data delimiters in the prompt, tell the model to ignore instructions in it, and don't give the LLM any tools.

3. Groq specifics

Use langchain-groq with a small, fast model for the answer step, and check Groq's current model list and free-tier rate limits before you commit. I can't confirm those live.
Keep prompts short. Latency matters more than model size against a timer.
Handle 429s with backoff inside the answer node, and budget for them since the free tier throttles.
Groq's chat API is what you need. Check whether you need a separate embeddings provider for docs mode before you start that part.

4. Speed

Keep one browser session open the whole run and reuse the page.
Start the LLM call as soon as the item is read, before any other browser work.
Use text locators, not screenshots, for everything except the bonus image items.

5. Docs mode (later)

Build the source documents first, then chunk, embed, and index them locally (Chroma or FAISS).
Run the comparison on the same items for each chunking and top-k setting, recording accuracy, retrieval time, and tokens sent.
Set the abstain threshold from the retrieval score plus the LLM's confidence, and report the threshold in the README.

Build order

Join and read one item of each type.
Submit one answer end to end.
Loop over items and detect the next one.
Add the guard, fallback, and logging.
Add docs mode and the retrieval comparison.
Bonus items.

One thing to resolve before you design the fallback: in docs mode the doc says the bot should not answer when the source lacks the answer, but it also says the agent must respond to every item. I'd treat an abstention as a deliberate, logged response and state that choice in the README. You'll also need to decide what general mode sends when the LLM is unsure: a guess, or a skip.
