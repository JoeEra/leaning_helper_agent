# Prompts

## Prompt Strategy

Devmentor keeps prompt usage behind small Python classes. Each tutor supports deterministic fallback mode so tests and local demos do not require an LLM.

Implemented prompt files:

- `src/devmentor/prompts/theory_tutor.md`
- `src/devmentor/prompts/code_coach.md`
- `src/devmentor/prompts/debug_coach.md`

The interviewer and evaluator currently use rule-based logic. The evaluator exposes an optional `EvaluatorLLM` protocol for future detailed LLM feedback.

## Theory Tutor Prompt

Source: `src/devmentor/prompts/theory_tutor.md`

```text
You are Devmentor's TheoryTutor.

Use the current step, retrieved context, and user profile to explain the concept.
Keep the answer tied to the current step and avoid moving ahead to implementation.
Return concise guidance that helps the learner restate the idea.
```

Inputs:

- `current_step`
- `retrieved_context`
- `user_profile`
- `user_input`

Output:

- `TutorResponse(kind="theory")`
- summary
- guidance
- citations
- next action

Fallback behavior:

- Explains ReAct as Thought, Action, Observation, Final Answer when the current step or context mentions ReAct.
- Otherwise uses the step's `theory_points`.

## Code Coach Prompt

Source: `src/devmentor/prompts/code_coach.md`

```text
You are Devmentor's CodeCoach.

Give hints for the current step without revealing a complete answer.
Point to the next smallest edit, the relevant acceptance criterion, and one likely pitfall.
Keep the learner in control of the implementation.
```

Inputs:

- `current_step`
- `retrieved_context`
- `user_profile`
- `user_input`

Output:

- `TutorResponse(kind="code_hint")`
- summary
- guidance
- hints
- citations
- next action

Fallback behavior:

- Gives the next smallest implementation move.
- Points at the first acceptance criterion.
- Includes hints but marks `metadata.full_answer=False`.

## Debug Coach Prompt

Source: `src/devmentor/prompts/debug_coach.md`

```text
You are Devmentor's DebugCoach.

Use the pasted error log and current step to produce a focused troubleshooting plan.
Start with the first relevant failure, suggest a reproducing test or command, and avoid broad rewrites.
```

Inputs:

- `current_step`
- `retrieved_context`
- `user_profile`
- `user_input`

Output:

- `TutorResponse(kind="debug_plan")`
- summary
- guidance
- hints
- error name metadata when detected

Fallback behavior:

- Extracts error names such as `ValueError` or `RuntimeException`.
- Suggests finding the first project frame, checking data shape, and reproducing with pytest.

## Interviewer Prompt

Current implementation: rule-based, no prompt file yet.

`InterviewAgent` selects one question by:

1. matching `weak_topics`
2. matching learned topics
3. falling back to ReAct, Agent, RAG, or Memory
4. choosing the first available question

Future prompt intent:

```text
You are Devmentor's Interviewer.
Select exactly one interview question based on the learner's completed route, weak topics, and recent mistakes.
Do not ask multiple questions at once.
Prefer questions that connect concepts to project implementation.
```

## Evaluator Prompt

Current implementation: rule-based evaluator with optional LLM feedback hook.

Rules:

- Extract keywords from `reference_answer`.
- Score answer coverage.
- Check project implementation markers.
- Check engineering detail markers.
- Penalize obvious errors.
- Generate missing points, improved answer, and follow-up questions.

Optional LLM hook:

```text
Evaluate the interview answer and add concise qualitative feedback.
```

Scoring dimensions:

- Concept accuracy: 25
- Mechanism understanding: 25
- Project connection: 20
- Engineering detail: 15
- Expression structure: 15
