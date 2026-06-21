# Workflow

## Learning Flow

```mermaid
flowchart TD
    A[Load repo] --> B[Index repo]
    B --> C[Plan learning route]
    C --> D[Start session]
    D --> E[Present current step]
    E --> F{User feedback}
    F -->|done| G[Evaluate step]
    G --> H{Step guard}
    H -->|passed| I[Advance step]
    H -->|not passed| E
    I --> J{More steps?}
    J -->|yes| E
    J -->|no| K[Interview mode]
    F -->|error| L[DebugCoach]
    L --> E
    F -->|stuck| M[CodeCoach hint]
    M --> E
    F -->|confused| N[TheoryTutor]
    N --> E
    F -->|skip request| H
```

## Step State Machine

Step status comes from the planned route and the active session pointer.

```text
LOCKED -> READY -> ACTIVE turn -> DONE
```

Current MVP behavior:

- The first step starts as `READY`.
- Later steps are initially `LOCKED`.
- The session points at exactly one current step.
- A step advances only when feedback is classified as `done`, evaluation passes, and `step_guard_node` sets `can_advance=True`.
- Skip requests do not advance the step. They reduce related skill confidence in the user profile.
- When the final step is completed, the session status becomes `COMPLETED` and the response points the user to interview mode.

## User Feedback Classification

`classify_feedback_node` uses deterministic MVP rules:

| Feedback markers | Type | Route |
| --- | --- | --- |
| `完成`, `做完`, `通过` | `done` | `evaluate_step_node` |
| `报错`, `error`, `traceback`, `exception` | `error` | `debug_node` |
| `卡住`, `不会`, `不知道` | `stuck` | `hint_node` |
| `不理解`, `没懂`, `为什么` | `confused` | `theory_node` |
| `跳过`, `skip` | `skip_request` | `step_guard_node` |
| everything else | `unknown` | `present_step_node` |

## Debug Flow

```mermaid
flowchart TD
    A[User feedback includes error log] --> B[classify_feedback_node: error]
    B --> C[debug_node]
    C --> D[DebugCoach.troubleshoot]
    D --> E[Structured TutorResponse]
    E --> F[step_events: debug_tutor_output]
    C --> G[LongTermMemory.record_debug_case]
    G --> H[SQLite debug_cases]
    G --> I[Chroma user_memory]
```

Debug output includes:

- summary
- troubleshooting steps
- hints
- current step id and title
- detected error name when possible

Resolved debug cases can be recorded through `LongTermMemory.record_debug_case(..., resolved=True)`, which increases `debugging` by `0.04`.

## Interview Flow

```mermaid
flowchart TD
    A[User enters interview mode] --> B[InterviewAgent.next_question]
    B --> C[Load weak_topics from profile]
    C --> D[Select one interview question]
    D --> E[Ask user]
    E --> F[User answer]
    F --> G[AnswerEvaluator]
    G --> H[Score dimensions]
    H --> I[Reference answer, missing points, improved answer, follow-ups]
    I --> J[LongTermMemory.record_interview_score]
    J --> K[Update user_skill_profiles]
    J --> L[Update weak_topics when score < 60]
```

Selection priority:

1. Questions matching `weak_topics`.
2. Questions matching learned topics.
3. Default high-signal topics: ReAct, Agent, RAG, Memory.
4. First available question.

Scoring dimensions:

- Concept accuracy: 25
- Mechanism understanding: 25
- Project connection: 20
- Engineering detail: 15
- Expression structure: 15
