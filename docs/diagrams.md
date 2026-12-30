# Diagrams

Mermaid diagrams for the whole system. Render in GitHub, VS Code (Mermaid preview) or <https://mermaid.live>.

## 1. System context

```mermaid
flowchart LR
    User([Founder]) --> FE[Frontend<br/>React + Vite :5173]
    FE -- JWT --> API[Backend API<br/>FastAPI :47000]
    FE -- sign in --> SBA[Supabase Auth]
    API -- verify JWKS --> SBA
    API --> DB[(Supabase Postgres<br/>RLS + pgvector)]
    API --> PIPE[AI pipeline<br/>ai/pipeline.py]
    PIPE --> GW[LLM gateway]
    GW -- SSH tunnel --> HEAVY[vLLM heavy<br/>Qwen3-32B :47001]
    GW -- SSH tunnel --> FAST[vLLM fast<br/>Qwen3-8B :47002]
    PIPE --> WEB[Web search + scrape<br/>Zyte / Tavily / Exa / DDGS]
    PIPE --> SIG[GitHub + Hacker News]
    API --> RZP[Razorpay]
    API --> OUT[GitHub / Slack /<br/>Notion / webhook]
```

## 2. Dev and DGX topology

```mermaid
flowchart LR
    subgraph PC[Dev PC]
        DEV[dev.cmd]
        TUN[SSH tunnel<br/>47001, 47002]
        BE[Backend :47000]
        FE[Frontend :5173]
        BR[Browser<br/>localhost:5173]
    end
    subgraph DGX[DGX aicentre.sece.ac.in]
        V1[vLLM heavy :47001]
        V2[vLLM fast :47002]
        UP[vllm_up.sh / vllm_down.sh]
    end
    DEV --> TUN
    DEV --> BE
    DEV --> FE
    DEV -. curl /health .-> V1
    DEV -. curl /health .-> V2
    BR --> FE
    BR --> BE
    BE --> TUN
    TUN --> V1
    TUN --> V2
    UP --> V1
    UP --> V2
```

## 3. Pipeline: 13 crews

```mermaid
flowchart TD
    IN([Idea text]) --> C1[1 Idea Validation]
    C1 --> POOL[[Build shared source pool]]
    C1 --> C2[2 Market Research]
    C2 --> C3[3 Research and Patent]
    C3 --> C4[4 Technical Feasibility]
    C4 --> C5[5 Business Planning]
    C5 --> C6[6 Product Development]
    C6 --> C7[7 Legal and Compliance]
    C7 --> C8[8 Branding and Marketing]
    C8 --> C9[9 Funding Readiness]
    C9 --> C10[10 Growth and Scaling]
    C10 --> C11[11 Community]
    C11 --> SK[12 Skeptic]
    SK --> C12[13 Executive Reporting]
    POOL -. sources visible to later crews .-> C2
    C12 --> LED[[Evidence ledger]]
    LED --> FIN[finalize: score, range,<br/>confidence, verdict]
    FIN --> OUT([Report JSON])
    C1 -. failure aborts run .-> X1((abort))
    C2 -. failure aborts run .-> X1
    C3 -. failure aborts run .-> X1
    C4 -. failure: marked unavailable .-> C5
```

## 4. Crew execution types

```mermaid
flowchart LR
    subgraph A[Crews 1-3]
        S[Service] --> AG1[Agent 1 call] --> AG2[Agent 2 call] --> AGN[... agent N call] --> SUM[Summary call]
    end
    subgraph B[Crews 4-12 and Skeptic]
        SR[spec_runner.run_spec_crew] --> SP[System prompt =<br/>phase doc + agent docs]
        SR --> UPR[User prompt =<br/>idea + prior digests + sources]
        SP --> ONE[One structured call<br/>heavy tier, 12000 tokens]
        UPR --> ONE
        ONE --> VAL[Validate against<br/>Pydantic schema]
    end
```

## 5. Analysis run (sequence)

```mermaid
sequenceDiagram
    actor U as User
    participant FE as Frontend
    participant API as API
    participant R as Runner (asyncio task)
    participant P as run_pipeline
    participant DB as Postgres
    U->>FE: Submit idea, press Analyze
    FE->>API: POST /ideas/{id}/analyses
    API->>API: Check plan, hourly limit, free quota
    API->>DB: Insert analysis (running)
    API-->>FE: 202 + analysis id
    API->>R: start (max 2 concurrent)
    FE->>API: GET /analyses/{id}/events (NDJSON)
    R->>P: run_pipeline(emit, should_stop)
    loop each crew
        P-->>R: crew_start / crew_complete / crew_failed
        R-->>FE: buffered events
    end
    P-->>R: final report
    R->>DB: Save result, score, verdict (complete)
    R-->>FE: done
    U-->>FE: Close tab, reconnect later
    FE->>API: GET /analyses/{id}/events (replays buffer)
    U->>FE: Cancel
    FE->>API: POST /analyses/{id}/cancel
    API->>R: stop between crews
```

## 6. Analysis status

```mermaid
stateDiagram-v2
    [*] --> running
    running --> complete: pipeline returns
    running --> failed: core crew fails
    running --> cancelled: user cancels
    complete --> [*]
    failed --> [*]
    cancelled --> [*]
```

## 7. Evidence ledger

```mermaid
flowchart TD
    R[Crew results] --> EX[Extract up to 5 claims per crew<br/>skip skeptic, reporting, community]
    EX --> K{Claim kind}
    K -- external_fact --> M[Match best passages<br/>token overlap, numbers weigh double]
    K -- estimate / plan /<br/>own_feature / score --> SKIP[Not checked]
    M --> V[Model verifies and returns a quote]
    V --> Q{Quote appears<br/>verbatim in passage?}
    Q -- yes --> SUP[supported]
    Q -- no source --> UNS[unsupported]
    Q -- source disagrees --> CON[contradicted]
    UNS --> RS[Targeted web search retry<br/>up to 12]
    RS --> M
    SUP --> G[Grounding score =<br/>supported / total]
    UNS --> G
    CON --> G
```

## 8. Scoring and verdict

```mermaid
flowchart TD
    V[Validation 35%] --> B1[Base score]
    M[Market 35%] --> B1
    N[Novelty 30%] --> B1
    B1 --> BL1["x 0.8 + mean(feasibility, funding) x 0.2"]
    BL1 --> BL2["x 0.85 + skeptic survival score x 0.15"]
    BL2 --> OV[Overall readiness 0-100]
    AC[Mean crew confidence] --> CF["confidence = 0.6 x crew + 0.4 x grounding"]
    GR[Grounding score] --> CF
    SKV[Skeptic verdict] --> RULE{Consistency check}
    OV --> RULE
    RULE -- no-go and score >= 70 --> PV[pivot]
    RULE -- go and score < 35 --> PV
    RULE -- otherwise --> KEEP[keep skeptic label]
```

## 9. Auth

```mermaid
sequenceDiagram
    actor U as User
    participant FE as Frontend
    participant SB as Supabase Auth
    participant API as API
    U->>FE: Email + password
    FE->>SB: Sign up / sign in
    SB-->>U: Confirmation email (first time)
    SB-->>FE: JWT (ES256)
    FE->>API: Request + Bearer JWT
    API->>SB: Fetch JWKS (cached)
    API->>API: Verify signature and claims
    alt invalid or missing
        API-->>FE: 401 (no fallback)
    else valid
        API-->>FE: Data (owner checked per row)
    end
```

## 10. Plans and entitlements

```mermaid
flowchart TD
    REQ[Request] --> F{Feature}
    F -- start analysis --> LIM{Under 6 runs/hour?}
    LIM -- no --> E429[429]
    LIM -- yes --> PRO1{Pro?}
    PRO1 -- yes --> RUN[Run, unlocked]
    PRO1 -- no --> FREE{Free runs left?<br/>3 total}
    FREE -- yes --> RUNF[Run, redacted preview]
    FREE -- no --> P402[402 upgrade_required]
    F -- view / export report --> UNL{Analysis unlocked<br/>or Pro?}
    UNL -- yes --> OK[Full report]
    UNL -- no --> RED[Redacted preview<br/>or 402 for export]
    F -- chat / integrations /<br/>experiments --> PRO2{Pro?}
    PRO2 -- yes --> OK2[Allowed]
    PRO2 -- no --> P402
```

## 11. Billing (Razorpay)

```mermaid
sequenceDiagram
    actor U as User
    participant FE as Frontend
    participant API as API
    participant RZ as Razorpay
    participant DB as Postgres
    U->>FE: Buy report (Rs 299) or Pro (Rs 999/mo)
    FE->>API: POST /billing/report-order or /subscribe
    API->>RZ: Create order / subscription
    API->>DB: Payment or subscription (created)
    API-->>FE: order id + key id
    FE->>RZ: Checkout
    RZ-->>FE: payment id + signature
    FE->>API: POST /billing/verify
    API->>API: Verify signature
    API->>DB: Mark paid, unlock analysis or activate Pro
    RZ->>API: POST /billing/webhook
    API->>DB: Insert webhook_events id
    Note over API,DB: Duplicate event id is ignored (idempotent)
    API->>DB: Apply state change once
```

## 12. Co-founder chat (Pro)

```mermaid
sequenceDiagram
    actor U as User
    participant FE as Frontend
    participant API as API
    participant LLM as Gateway
    participant DB as Postgres
    U->>FE: Ask a question
    FE->>API: POST /ideas/{id}/chat
    API->>API: Require Pro
    API->>DB: Load idea + latest report
    API->>LLM: Chat with report as context
    LLM-->>API: Answer, optional idea-edit proposal
    API->>DB: Save messages (proposal: pending)
    API-->>FE: Reply
    U->>FE: Accept or dismiss edit
    FE->>API: POST /chat/messages/{id}/proposal
    API->>DB: Update idea text, proposal accepted or dismissed
```

## 13. Export and integrations

```mermaid
flowchart LR
    A[Analysis result] --> G{Unlocked or Pro?}
    G -- no --> P[402 upgrade]
    G -- yes --> X[GET /analyses/id/export]
    X -- format=md --> MD[Markdown]
    X -- format=pdf --> W{WeasyPrint<br/>libs available?}
    W -- yes --> PDF1[Styled PDF]
    W -- no, e.g. Windows --> PDF2[Plain PDF via fpdf2]
    A --> PRO{Pro?}
    PRO -- yes --> PUSH[POST /analyses/id/push/provider]
    PUSH --> NS[netsafe: block internal URLs]
    NS --> GH[GitHub issues]
    NS --> SL[Slack message]
    NS --> NO[Notion page]
    NS --> WH[Custom webhook]
    INT[(integrations<br/>stored secret)] --> PUSH
```

## 14. Data model (product tables)

`owner_id` is the Supabase user id (no foreign key to a users table).

```mermaid
erDiagram
    IDEAS ||--o{ ANALYSES : has
    IDEAS ||--o{ CHAT_MESSAGES : has
    IDEAS ||--o{ EXPERIMENTS : has
    ANALYSES ||--o| PAYMENTS : "unlocked by (analysis_id)"
    IDEAS {
        uuid id PK
        uuid owner_id
        string title
        text idea_text
        bool archived
        string github_repo
    }
    ANALYSES {
        uuid id PK
        uuid idea_id FK
        int version
        string status "running complete failed cancelled"
        string mode "live mock"
        json result
        float overall_score
        string verdict "go pivot no-go"
        float grounding_score
        bool unlocked
    }
    CHAT_MESSAGES {
        uuid id PK
        uuid idea_id FK
        string role
        text content
        json proposal
        string proposal_status "pending accepted dismissed"
    }
    EXPERIMENTS {
        uuid id PK
        uuid idea_id FK
        text hypothesis
        text metric
        string status "open running validated invalidated"
    }
    PAYMENTS {
        uuid id PK
        uuid owner_id
        string kind "report pro"
        uuid analysis_id
        int amount_paise
        string status "created paid failed"
    }
    SUBSCRIPTIONS {
        uuid owner_id PK
        string plan
        string status "created active cancelled halted"
        datetime current_period_end
    }
    INTEGRATIONS {
        uuid id PK
        uuid owner_id
        string provider "github slack notion webhook"
        text secret
    }
    WEBHOOK_EVENTS {
        string id PK
    }
```

## 15. LLM gateway

```mermaid
flowchart TD
    CALL[invoke_structured<br/>prompt + schema + tier] --> T{Tier}
    T -- heavy --> H[Qwen3-32B :47001]
    T -- fast --> F[Qwen3-8B :47002]
    H --> OK{Valid JSON<br/>for schema?}
    F --> OK
    OK -- yes --> RES[Typed result]
    OK -- no --> REP[Bounded repair loop]
    REP --> OK
    H -. unreachable .-> FB[Fallback provider]
    FB -. unreachable .-> MK{LLM_ALLOW_MOCK?}
    MK -- true, not production --> MOCK[Labelled mock result<br/>mode = mock]
    MK -- false --> ERR[Raise error]
    CUR[CURRENCY_RULE:<br/>answer in rupees] -.-> CALL
```

## 16. Frontend routes

```mermaid
flowchart TD
    L[Landing] --> AU[Auth page]
    AU --> D[Dashboard: ideas list]
    D --> ID[Idea page]
    ID --> T1[Report + score + verdict]
    ID --> T2[Skeptic tab]
    ID --> T3[Evidence tab]
    ID --> T4[Experiments]
    ID --> T5[Co-founder chat]
    D --> PR[Pricing]
    D --> BI[Billing]
    D --> IN[Integrations]
```

## 17. Demo flow (two presenters)

```mermaid
sequenceDiagram
    participant B as B (explains)
    participant A as A (works the laptop)
    participant L as Listener
    B->>L: Ask about their ideas, set up the problem
    B->>L: What is your idea?
    A->>A: Paste idea, press Analyze (tab 1)
    B->>L: 13 specialists are reading it
    A->>A: Switch to pre-run report (tab 2)
    A->>A: Show score range, verdict
    B->>L: Explain range and verdict
    A->>A: Open skeptic tab
    A->>A: Open supported and unsupported claims
    B->>L: Every fact is checked against a page
    A->>A: Back to live run (tab 1)
    L->>A: Ask the co-founder chat anything
    B->>L: Plans and price, ask what is missing
```

## 18. Documentation set

```mermaid
flowchart TD
    R[docs/README.md] --> PH[phases/ 12 phase docs]
    R --> AG[agents/ 67 agent docs<br/>generated]
    R --> SC[schemas/ JSON Schema<br/>generated]
    R --> AD[architecture/ ADRs 0001-0006]
    R --> OP[ops/ local-dev, dgx-runbook,<br/>serving, training, eval, rollback]
    R --> PD[product.md]
    R --> DG[diagrams.md]
    R --> DS[demo-script.md]
    GEN[generate_docs.py] --> AG
    GEN --> SC
    PH -. system prompt for crews 4-12 .-> SPEC[ai/crews/spec_runner.py]
    AG -. system prompt for crews 4-12 .-> SPEC
```
