# Mermaid-диаграммы для курсовой MediQueue

Ориентир: плановая архитектура из `docs/architecture.md` и `docs/12factor.md`, а не фактические временные упрощения MVP из `docs/BRANCH_POINT.md`.

## Рисунок 3.1 — Компонентная схема системы MediQueue

```mermaid
flowchart LR
    Client[Web client]
    EdgeEnvoy[Envoy edge]
    Frontend[Nginx static frontend]
    APIGW[api-gateway REST]
    InternalEnvoy[Envoy internal gRPC]

    Auth[auth-service]
    Users[user-service]
    Schedule[schedule-service]
    Appointments[appointment-service]
    Notifications[notification-service]
    Admin[admin-service]
    Worker[worker]

    Postgres[(PostgreSQL)]
    Redis[(Redis)]

    Client --> EdgeEnvoy
    EdgeEnvoy --> Frontend
    EdgeEnvoy --> APIGW
    EdgeEnvoy --> Notifications

    APIGW --> InternalEnvoy
    InternalEnvoy --> Auth
    InternalEnvoy --> Users
    InternalEnvoy --> Schedule
    InternalEnvoy --> Appointments
    InternalEnvoy --> Notifications
    InternalEnvoy --> Admin
    Worker --> InternalEnvoy

    Auth --> Postgres
    Users --> Postgres
    Schedule --> Postgres
    Appointments --> Postgres
    Notifications --> Postgres
    Admin --> Postgres
    Worker --> Postgres

    Auth --> Redis
    Appointments --> Redis
    Notifications --> Redis
    Worker --> Redis
```

## Рисунок 3.2 — Схема взаимодействия компонентов при записи на приём

```mermaid
sequenceDiagram
    autonumber
    actor Patient as Пациент
    participant Edge as Envoy edge
    participant APIGW as api-gateway
    participant Internal as Envoy internal
    participant Auth as auth-service
    participant Schedule as schedule-service
    participant Appointment as appointment-service
    participant PG as PostgreSQL
    participant Redis as Redis
    participant Notify as notification-service

    Patient->>Edge: POST /api/appointments
    Edge->>APIGW: REST request with JWT
    APIGW->>Internal: ValidateToken gRPC
    Internal->>Auth: ValidateToken
    Auth-->>Internal: user id and role
    Internal-->>APIGW: token valid
    APIGW->>Internal: BookAppointment gRPC
    Internal->>Appointment: create appointment
    Appointment->>PG: SELECT time slot FOR UPDATE
    PG-->>Appointment: locked slot
    Appointment->>PG: INSERT appointment and outbox event
    Appointment->>PG: COMMIT
    Appointment-->>Internal: appointment created
    Internal-->>APIGW: booking result
    APIGW-->>Edge: HTTP 201
    Edge-->>Patient: appointment data

    loop Background polling
        Appointment-->>PG: business data committed
        Worker->>PG: read unprocessed outbox events
        Worker->>Redis: publish AppointmentCreated
        Redis-->>Notify: event fan-out
        Notify-->>Patient: WebSocket notification
    end
```

## Рисунок 3.3 — ER-диаграмма основных сущностей

```mermaid
erDiagram
    AUTH_USERS ||--o{ REFRESH_SESSIONS : owns
    AUTH_USERS ||--o| PATIENTS : patient_profile
    AUTH_USERS ||--o| DOCTORS : doctor_profile
    SPECIALTIES ||--o{ DOCTORS : classifies
    DOCTORS ||--o{ SCHEDULES : has
    CABINETS ||--o{ SCHEDULES : assigned
    SCHEDULES ||--o{ TIME_SLOTS : contains
    PATIENTS ||--o{ APPOINTMENTS : books
    DOCTORS ||--o{ APPOINTMENTS : receives
    TIME_SLOTS ||--o| APPOINTMENTS : reserved_by
    MEDICAL_SERVICES ||--o{ APPOINTMENTS : selected_for
    AUTH_USERS ||--o{ NOTIFICATIONS : receives
    AUTH_USERS ||--o{ AUDIT_LOGS : performs

    AUTH_USERS {
        uuid id PK
        string email UK
        string password_hash
        string role
        string full_name
        boolean is_active
        timestamptz created_at
    }

    REFRESH_SESSIONS {
        uuid id PK
        uuid user_id FK
        string token_hash
        timestamptz issued_at
        timestamptz expires_at
        timestamptz revoked_at
    }

    SPECIALTIES {
        uuid id PK
        string name UK
        text description
    }

    PATIENTS {
        uuid id PK
        uuid user_id FK
        string phone
        date birth_date
    }

    DOCTORS {
        uuid id PK
        uuid user_id FK
        uuid specialty_id FK
        text bio
    }

    CABINETS {
        uuid id PK
        string number UK
        integer floor
    }

    MEDICAL_SERVICES {
        uuid id PK
        string name UK
        integer duration_minutes
        integer price_cents
    }

    SCHEDULES {
        uuid id PK
        uuid doctor_id FK
        date work_date
        timestamptz starts_at
        timestamptz ends_at
        uuid cabinet_id FK
    }

    TIME_SLOTS {
        uuid id PK
        uuid schedule_id FK
        timestamptz starts_at
        timestamptz ends_at
        boolean is_reserved
    }

    APPOINTMENTS {
        uuid id PK
        uuid patient_id FK
        uuid doctor_id FK
        uuid slot_id FK
        uuid service_id FK
        string status
        string idempotency_key
        timestamptz starts_at
        timestamptz ends_at
    }

    NOTIFICATIONS {
        uuid id PK
        uuid user_id
        string notification_type
        string title
        boolean is_read
        timestamptz created_at
    }

    AUDIT_LOGS {
        uuid id PK
        uuid user_id
        string action
        string resource_type
        json details
        timestamptz created_at
    }
```

## Рисунок 3.4 — Физическая инфраструктура Docker Compose

```mermaid
flowchart TB
    subgraph Host[Docker Compose host]
        subgraph Public[Public network]
            Edge[envoy-edge port 80]
            Frontend[frontend nginx]
        end

        subgraph Backend[Backend runtime roles one image]
            APIGW[backend-api-gateway]
            Auth[backend-auth-service]
            User[backend-user-service]
            Schedule[backend-schedule-service]
            Appointment[backend-appointment-service]
            Notification[backend-notification-service]
            Admin[backend-admin-service]
            Worker[backend-worker]
            Migrator[migrator one-off]
            Seed[seed one-off]
            CreateAdmin[create-admin one-off]
        end

        Internal[envoy-internal]

        subgraph Resources[Attached resources]
            PG[(postgres volume)]
            Redis[(redis volume)]
        end
    end

    Browser[Browser] --> Edge
    Edge --> Frontend
    Edge --> APIGW
    Edge --> Notification

    APIGW --> Internal
    Internal --> Auth
    Internal --> User
    Internal --> Schedule
    Internal --> Appointment
    Internal --> Notification
    Internal --> Admin
    Worker --> Internal

    Auth --> PG
    User --> PG
    Schedule --> PG
    Appointment --> PG
    Notification --> PG
    Admin --> PG
    Worker --> PG
    Migrator --> PG
    Seed --> PG
    CreateAdmin --> PG

    Auth --> Redis
    Appointment --> Redis
    Notification --> Redis
    Worker --> Redis
```

## Рисунок 4.1 — Clean Architecture внутри bounded context

```mermaid
flowchart TB
    Presentation[Presentation layer REST gRPC WebSocket]
    Application[Application layer use cases ports DTO]
    Domain[Domain layer entities value objects events]
    Infrastructure[Infrastructure layer SQLAlchemy Redis gRPC clients]
    External[External systems PostgreSQL Redis Envoy]

    Presentation --> Application
    Application --> Domain
    Infrastructure --> Application
    Infrastructure --> Domain
    Presentation --> Infrastructure
    Infrastructure --> External

    Domain -. no framework dependencies .- Application
```

## Рисунок 4.2 — Bounded contexts и межконтекстное взаимодействие

```mermaid
flowchart LR
    subgraph AuthContext[Auth context]
        AuthUser[AuthUser]
        RefreshSession[RefreshSession]
    end

    subgraph UsersContext[Users context]
        Patient[Patient]
        Doctor[Doctor]
        Specialty[Specialty]
    end

    subgraph ScheduleContext[Schedule context]
        Schedule[Schedule]
        TimeSlot[TimeSlot]
        Cabinet[Cabinet]
        MedicalService[MedicalService]
    end

    subgraph AppointmentContext[Appointments context]
        Appointment[Appointment aggregate]
        BookingPolicy[Booking policy]
    end

    subgraph NotificationContext[Notifications context]
        Notification[Notification]
        WebSocketFanout[WebSocket fan-out]
    end

    AuthContext -->|gRPC user identity| UsersContext
    AppointmentContext -->|gRPC check slot| ScheduleContext
    AppointmentContext -->|domain event AppointmentCreated| NotificationContext
    AuthContext -->|JWT validation| AppointmentContext
    AuthContext -->|JWT validation| ScheduleContext
    UsersContext -->|doctor profile| ScheduleContext
```

## Рисунок 4.3 — Transactional Outbox Pattern

```mermaid
sequenceDiagram
    autonumber
    participant Appointment as appointment-service
    participant PG as PostgreSQL
    participant Worker as worker
    participant Redis as Redis PubSub
    participant Notify as notification-service
    participant Client as Web client

    Appointment->>PG: BEGIN
    Appointment->>PG: INSERT appointment
    Appointment->>PG: INSERT events.outbox
    Appointment->>PG: COMMIT

    loop Polling interval
        Worker->>PG: SELECT unprocessed FOR UPDATE SKIP LOCKED
        PG-->>Worker: outbox event
        Worker->>Redis: publish event
        Worker->>PG: mark processed
    end

    Redis-->>Notify: AppointmentCreated
    Notify->>PG: INSERT notification
    Notify-->>Client: WebSocket message
```

## Рисунок 6.1 — Защита от двойного бронирования

```mermaid
sequenceDiagram
    autonumber
    participant P1 as Patient A
    participant P2 as Patient B
    participant App as appointment-service
    participant PG as PostgreSQL

    P1->>App: Book slot X
    App->>PG: SELECT slot X FOR UPDATE
    PG-->>App: lock granted

    P2->>App: Book slot X
    App->>PG: SELECT slot X FOR UPDATE
    PG-->>App: waits for lock

    App->>PG: check is_reserved false
    App->>PG: UPDATE slot X reserved true
    App->>PG: INSERT appointment for slot X
    App->>PG: COMMIT
    App-->>P1: 201 Created

    PG-->>App: lock released for second transaction
    App->>PG: check is_reserved true
    App-->>P2: 409 Conflict

    Note over PG: Unique partial index also forbids second active appointment for one slot
```

## Рисунок 6.2 — Поток request_id и наблюдаемость

```mermaid
sequenceDiagram
    autonumber
    participant Client as Client
    participant Edge as Envoy edge
    participant APIGW as api-gateway
    participant Internal as Envoy internal
    participant Appointment as appointment-service
    participant Schedule as schedule-service
    participant Logs as JSON logs

    Client->>Edge: HTTP request
    Edge->>Edge: create or keep X-Request-ID
    Edge->>APIGW: forward X-Request-ID
    APIGW->>Logs: log request_id
    APIGW->>Internal: gRPC metadata request_id
    Internal->>Appointment: forward metadata
    Appointment->>Logs: log request_id
    Appointment->>Internal: call schedule-service
    Internal->>Schedule: forward metadata
    Schedule->>Logs: log request_id
    Schedule-->>Appointment: response
    Appointment-->>APIGW: response
    APIGW-->>Client: HTTP response
```

## Рисунок 6.3 — 12-factor build release run

```mermaid
flowchart LR
    Repo[Single codebase monorepo]
    CI[GitHub Actions build]
    Image[Backend image sha tag]
    Env[Environment config]
    Release[Release image plus env]
    Run[Run runtime roles]

    Repo --> CI
    CI --> Image
    Image --> Release
    Env --> Release
    Release --> Run

    Run --> APIGW[api-gateway]
    Run --> Auth[auth-service]
    Run --> Schedule[schedule-service]
    Run --> Appointment[appointment-service]
    Run --> Worker[worker]
    Run --> Migrator[migrator one-off]
```
